"""Commit only the reviewed candidate, preserving the caller's index on refusal."""

from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from karakana.codex.patch import DIFF_ARGS, head_commit
from karakana.patch.gates import run_patch_gate
from karakana.patch.schemas import PatchCommitResult
from karakana.safety.patch import validate_patch_commit
from karakana.tools.code_search import _git_branch


def _git(root, *args, env=None):
    return subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, check=True).stdout


@contextmanager
def _candidate_index(root, write):
    """Use Git's index lock convention and publish only after a successful commit."""
    index = Path(_git(root, "rev-parse", "--path-format=absolute", "--git-path", "index").decode().strip())
    with tempfile.TemporaryDirectory(dir=index.parent) as directory:
        candidate = Path(directory) / "index"
        lock = index.with_name(index.name + ".lock")
        if write:
            lock.touch(exist_ok=False)
        try:
            shutil.copyfile(index, candidate)
            yield candidate, index
        finally:
            if write:
                lock.unlink(missing_ok=True)


def commit_patch_run(repo_root: Path, patch_run_id: str, message: str, write: bool = False,
                     stage: bool = False, allow_high_risk: bool = False, allow_main: bool = False) -> PatchCommitResult:
    gate, _ = run_patch_gate(repo_root, patch_run_id)
    branch = _git_branch(repo_root)
    warnings = list(gate.warnings)

    def refused(errors):
        return PatchCommitResult(patch_run_id, "blocked", committed=False, message=message,
                                 warnings=warnings, errors=errors)

    if not message or not message.strip():
        return refused(["commit message is required"])
    if not write:
        warnings.append("Dry run only. Pass --write to create a local commit.")
    if gate.blocked:
        if write:
            return refused(["patch gate is blocked", *gate.checks_failed])
        warnings.append("Patch gate is blocked; commit would be refused in write mode.")
        return PatchCommitResult(patch_run_id, "dry_run", committed=False, message=message, warnings=warnings)
    try:
        with _candidate_index(repo_root, write) as (candidate, index):
            env = {**os.environ, "GIT_INDEX_FILE": str(candidate), "GIT_LITERAL_PATHSPECS": "1"}

            def staged_diff():
                return _git(repo_root, *DIFF_ARGS, "--cached", "HEAD", env=env)

            staged = staged_diff()
            expected = gate.metadata["diff_sha256"]
            if stage:
                if staged and sha256(staged).hexdigest() not in (expected, gate.metadata["staged_sha256"]):
                    return refused(["Existing staged changes differ from the reviewed patch."])
                _git(repo_root, "add", "-u", "--", *gate.metadata["diff_paths"], env=env)
                staged = staged_diff()
            failures = validate_patch_commit(False, gate.risk_level, branch, message, bool(staged),
                                             allow_high_risk=allow_high_risk, allow_main=allow_main)
            if sha256(staged).hexdigest() != expected or head_commit(repo_root) != gate.metadata["base_commit"]:
                failures.append("Staged changes or HEAD differ from the reviewed patch.")
            if failures:
                return refused(failures)
            if not write:
                return PatchCommitResult(patch_run_id, "dry_run", committed=False, message=message, warnings=warnings)
            _git(repo_root, "commit", "-m", message, env=env)
            try:
                candidate.replace(index)
            except OSError:
                warnings.append("Commit created but the index could not be updated. Inspect git status before continuing.")
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = exc.stderr.decode(errors="replace").strip() if isinstance(exc, subprocess.CalledProcessError) else str(exc)
        return PatchCommitResult(patch_run_id, "error", committed=False, message=message, errors=[detail])
    return PatchCommitResult(patch_run_id, "committed", committed=True, commit_sha=head_commit(repo_root), message=message, warnings=warnings)
