"""Read-only readiness checks for the campaign workspace."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

import yaml

from karakana.workspaces.boundaries import resolve_project_root
from karakana.workspaces.loader import WorkspaceLoader

HEAD = re.compile(r"[a-f0-9]{40}|[a-f0-9]{64}")


def project_root(root: Path, workspace: str, project: str) -> Path:
    try:
        registry = WorkspaceLoader(root).load(workspace)
        if sum(item.id == project for item in registry.projects) != 1:
            raise KeyError(project)
        return resolve_project_root(registry, project, repo_root=root)
    except (OSError, KeyError, TypeError, AttributeError, yaml.YAMLError) as error:
        raise ValueError("The project must be registered in a valid workspace.") from error


def git_identity(repository: Path) -> tuple[str, str]:
    try:
        root = Path(_git(repository, "rev-parse", "--show-toplevel")).resolve()
        base = _git(repository, "rev-parse", "--verify", "HEAD^{commit}")
        common_dir = _git(repository, "rev-parse", "--path-format=absolute", "--git-common-dir")
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("The registered project needs a readable Git checkout and commit.") from error
    if root != repository or not HEAD.fullmatch(base):
        raise ValueError("The registered project must be the root of its own Git checkout.")
    return base, str(Path(common_dir).resolve())


def file_proof(repository: Path, relative: str, item: str | None = None) -> str:
    path = Path(relative)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError("Use project-relative paths for evidence and backlog files.")
    leaf = repository / path
    if leaf.resolve() != leaf or any(
        part.lower().startswith(".env") or part.lower() in {".git", ".karakana", "secret", "secrets"}
        or Path(part.lower()).suffix in {".pem", ".key", ".p12", ".pfx", ".crt"}
        for part in path.parts
    ):
        raise ValueError("Evidence must use a regular, non-sensitive path inside the checkout.")
    if not leaf.is_file():
        raise ValueError(f"Required input is missing: {relative}.")
    stages = _git(repository, "ls-files", "--stage", "--", relative).splitlines()
    if len(stages) != 1 or not re.match(r"^100(?:644|755) [0-9a-f]+ 0\t", stages[0]):
        raise ValueError(f"Required input must be a tracked regular file: {relative}.")
    directory = os.open(repository, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for parent in path.parts[:-1]:
            next_directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_directory
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError(f"Required input must be a regular file: {relative}.")
            content = stream.read(1_048_577)
    finally:
        os.close(directory)
    if not content or len(content) > 1_048_576:
        raise ValueError(f"Required input must be a nonempty file up to 1 MiB: {relative}.")
    if item is not None:
        try:
            content = _backlog_entry(content.decode("utf-8"), item).encode()
        except UnicodeError as error:
            raise ValueError("The backlog must be a UTF-8 text file.") from error
    return hashlib.sha256(content).hexdigest()


def preflight(root: Path, manifest: dict, tasks: list[dict] | None = None) -> list[dict]:
    workspace = manifest["workspace"]
    return [
        {"task_id": task["id"], "project": task["project"],
         "issues": _issues(root, workspace, task)}
        for task in (manifest["tasks"] if tasks is None else tasks)
    ]


def _issues(root: Path, workspace: str, task: dict) -> list[str]:
    issues = [f"Required tool is unavailable: {name}." for name in task["required_tools"]
              if shutil.which(name) is None]
    try:
        repository = project_root(root, workspace, task["project"])
        if str(repository) != task["repository"]:
            return ["The registered repository path changed.", *issues]
        base, common_dir = git_identity(repository)
        if common_dir != task["common_dir"]:
            return ["The registered repository identity changed.", *issues]
        if base != task["base"]:
            issues.append("The approved base commit changed.")
        if _git(repository, "status", "--porcelain", "--untracked-files=normal"):
            issues.append("The registered checkout has uncommitted changes.")
    except (OSError, KeyError, ValueError, subprocess.SubprocessError):
        return ["The registered project checkout or workspace is unavailable.", *issues]

    inputs = [(task["backlog"], task["backlog_digest"], task["backlog_id"])]
    inputs += [(path, proof, None) for path, proof in task["evidence"].items()]
    for path, expected, item in inputs:
        try:
            if file_proof(repository, path, item) != expected:
                issues.append(f"Approved input changed: {path}.")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            issues.append(str(error) if isinstance(error, ValueError) else f"Cannot read approved input: {path}.")
    return issues


def _git(repository: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-c", "core.fsmonitor=false", *args],
        cwd=repository, env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, check=True, timeout=5,
    ).stdout.strip()


def _backlog_entry(content: str, item: str) -> str:
    # An item ID leads a Markdown list item, section title, or the first cell of a table row.
    lead = re.compile(
        rf"^(?P<indent> *)(?P<lead>[-*+]\s+(?:\[[ xX]\]\s+)?|#{{1,6}}\s+|\|\s*)"
        rf"\*{{0,2}}`?{re.escape(item)}(?![\w.-])"
    )
    lines = content.splitlines()
    matches = [(index, match) for index, line in enumerate(lines) if (match := lead.match(line))]
    if len(matches) != 1:
        raise ValueError(f"The backlog must contain exactly one entry for {item}.")
    start, match = matches[0]
    marker = match["lead"].strip()
    if marker == "|":
        return lines[start].strip()
    end = start + 1
    if marker.startswith("#"):
        while end < len(lines):
            heading = re.match(r"^\s*(#{1,6})\s", lines[end])
            if heading and len(heading[1]) <= len(marker):
                break
            end += 1
    else:
        indent = len(match["indent"])
        while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) > indent):
            end += 1
    return "\n".join(lines[start:end]).strip()
