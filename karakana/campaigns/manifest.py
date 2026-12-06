"""Validate and seal the operator's proposed campaign."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

from karakana.safety.codex import detect_secret_like_content

from .preflight import file_proof, git_identity, project_root

SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
RESOURCE = re.compile(r"[a-z0-9][a-z0-9_.:/-]{0,79}")
MODE_ACTIONS = {
    "research": frozenset({"assess"}),
    "implementation": frozenset({"assess", "edit", "test"}),
}
TASK_FIELDS = {"id", "project", "title", "backlog", "backlog_id", "checklist", "actions",
               "depends_on", "required_tools", "resources", "evidence"}


def packed(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(value) -> str:
    return hashlib.sha256(packed(value).encode()).hexdigest()


def build_manifest(root: Path, proposed: dict) -> dict:
    required = {"workspace", "title", "tasks"}
    if not isinstance(proposed, dict) or not required <= proposed.keys() <= required | {"mode"}:
        raise ValueError("Provide workspace, title and tasks, with an optional campaign mode.")
    mode = _mode(proposed.get("mode", "implementation"))
    workspace = _slug(proposed["workspace"], "workspace")
    title = _text(proposed["title"], "campaign title")
    candidates = proposed["tasks"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 50:
        raise ValueError("A campaign must contain between one and 50 tasks.")
    tasks = [_task(candidate, mode) for candidate in candidates]
    _validate_dependencies(tasks)
    issues = []
    for task in tasks:
        try:
            repository = project_root(root, workspace, task["project"])
            base, common_dir = git_identity(repository)
            task.update(repository=str(repository), common_dir=common_dir, base=base)
            task["backlog_digest"] = file_proof(repository, task["backlog"], task["backlog_id"])
            task["evidence"] = {path: file_proof(repository, path) for path in task["evidence"]}
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            issues.append(f"{task['id']}: {error}" if isinstance(error, ValueError)
                          else f"{task['id']}: Could not safely read the registered checkout or proof files.")
    if issues:
        raise ValueError("Cannot seal the campaign:\n" + "\n".join(issues))
    return {"version": 2, "mode": mode, "workspace": workspace, "title": title, "tasks": tasks}


def campaign_mode(manifest: dict) -> str:
    """Read a sealed mode without rewriting previously approved v1 manifests."""
    if manifest["version"] == 1 and "mode" not in manifest:
        return "implementation"
    if manifest["version"] != 2:
        raise ValueError("Unsupported campaign manifest version.")
    return _mode(manifest.get("mode"))


def _mode(value) -> str:
    if not isinstance(value, str) or value not in MODE_ACTIONS:
        raise ValueError("Campaign mode must be research or implementation.")
    return value


def _task(candidate: dict, mode: str) -> dict:
    required = {"id", "project", "title", "backlog", "checklist", "actions"}
    if not isinstance(candidate, dict) or not required <= candidate.keys() <= TASK_FIELDS:
        raise ValueError("Each task needs id, project, title, backlog, checklist and allowed actions.")
    task_id = _slug(candidate["id"], "task id")
    actions = _items(candidate["actions"], "actions", _slug)
    if not actions or set(actions) - MODE_ACTIONS[mode]:
        allowed = ", ".join(sorted(MODE_ACTIONS[mode]))
        raise ValueError(f"{task_id}: approved actions for {mode} mode are {allowed}.")
    checks = candidate["checklist"]
    if not isinstance(checks, dict) or not checks:
        raise ValueError(f"{task_id}: provide checklist IDs with observable acceptance criteria.")
    checklist = {_slug(key, "checklist id"): _text(value, "checklist criterion") for key, value in checks.items()}
    return {
        "id": task_id,
        "project": _slug(candidate["project"], "project id"),
        "title": _text(candidate["title"], "task title"),
        "backlog": _text(candidate["backlog"], "backlog path"),
        "backlog_id": _slug(candidate.get("backlog_id", task_id), "backlog item id"),
        "checklist": checklist,
        "actions": sorted(actions),
        "depends_on": _items(candidate.get("depends_on", []), "dependency IDs", _slug),
        "required_tools": _items(candidate.get("required_tools", []), "tool names", _slug),
        "resources": _items(candidate.get("resources", []), "resource names", _resource),
        "evidence": _items(candidate.get("evidence", []), "evidence paths", _text),
    }


def _validate_dependencies(tasks: list[dict]) -> None:
    graph = {task["id"]: set(task["depends_on"]) for task in tasks}
    if len(graph) != len(tasks):
        raise ValueError("Task IDs must be unique within a campaign.")
    if any(dependencies - graph.keys() for dependencies in graph.values()):
        raise ValueError("Every dependency must be a task in the same campaign.")
    remaining = graph
    while remaining:
        ready = {task_id for task_id, dependencies in remaining.items() if not dependencies}
        if not ready:
            raise ValueError("Campaign dependencies contain a cycle.")
        remaining = {task_id: dependencies - ready for task_id, dependencies in remaining.items()
                     if task_id not in ready}


def _slug(value, field: str) -> str:
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError(f"Invalid {field}.")
    return value


def _resource(value, field: str) -> str:
    if not isinstance(value, str) or not RESOURCE.fullmatch(value):
        raise ValueError(f"Invalid {field}.")
    return value


def _text(value, field: str) -> str:
    if (not isinstance(value, str) or not 0 < len(value.strip()) <= 500
            or any(ord(character) < 32 for character in value)
            or detect_secret_like_content(value)):
        raise ValueError(f"Provide non-sensitive text for {field}.")
    return value.strip()


def _items(values, field: str, validator) -> list[str]:
    if not isinstance(values, list):
        raise ValueError(f"Provide a list for {field}.")
    items = [validator(value, field) for value in values]
    if len(set(items)) != len(items):
        raise ValueError(f"Duplicate entries in {field}.")
    return items
