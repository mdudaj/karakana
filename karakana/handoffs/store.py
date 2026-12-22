"""Durable storage and project-aware selection for handoffs."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from karakana.handoffs.schemas import HandoffArtifact
from karakana.handoffs.summary import render_handoff


class HandoffStore:
    def __init__(self, repo_root: Path):
        self.root = repo_root / ".karakana" / "handoffs"
        self.repo_root = repo_root

    def save(self, handoff: HandoffArtifact) -> tuple[Path, Path]:
        # Two workers may construct a checkpoint from the same parent.
        # Check the parent again under the writer lock before publishing.
        import fcntl

        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / ".write-lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            latest = self.list(project=handoff.project, skillpack=handoff.skillpack, limit=1)
            previous = latest[0] if latest else None
            if "outcome_groups" in handoff.continuation or (previous and "outcome_groups" in previous.continuation):
                if (handoff.previous_handoff_id != (previous.handoff_id if previous else None)
                        or (previous and handoff.updated_at <= previous.updated_at)):
                    raise ValueError("Tracked checkpoint moved. Reload and reconcile before saving.")
            return self._publish(handoff)

    def _publish(self, handoff: HandoffArtifact) -> tuple[Path, Path]:
        self.include_current_notices(handoff)
        run_dir = self.run_dir(handoff.handoff_id, project=handoff.project)
        run_dir.mkdir(parents=True, exist_ok=False)
        json_path = run_dir / "handoff.json"
        markdown_path = run_dir / "handoff.md"
        markdown_path.write_text(render_handoff(handoff), encoding="utf-8")
        pending = run_dir / "pending.json"
        pending.write_text(json.dumps(handoff.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(pending, json_path)
        return markdown_path, json_path

    def load(self, handoff_id: str) -> HandoffArtifact:
        path = self.run_dir(handoff_id) / "handoff.json"
        if not path.exists():
            raise FileNotFoundError(f"Handoff not found: {handoff_id}")
        return HandoffArtifact.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def list(self, project: str | None = None, limit: int = 20, *, skillpack: str | None = None) -> list[HandoffArtifact]:
        if not self.root.exists():
            return []
        handoffs: list[HandoffArtifact] = []
        for path in self._handoff_json_paths():
            try:
                handoff = HandoffArtifact.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError, TypeError):
                continue
            if (project is None or handoff.project == project) and (skillpack is None or handoff.skillpack == skillpack):
                handoffs.append(handoff)
        handoffs.sort(key=_handoff_sort_key, reverse=True)
        return handoffs[:limit]

    def latest(self, project: str, skillpack: str | None = None) -> HandoffArtifact | None:
        items = self.list(project=project, skillpack=skillpack, limit=1)
        if not items:
            return None
        handoff = items[0]
        project_items = self.list(project=project, limit=1) if skillpack else []
        inherited = project_items[0].completion_notices if project_items else []
        # A complete newer project snapshot supersedes open attention across
        # skillpacks, even when the portable copy has no local resolution ledger.
        if project_items and "completion_notices" in project_items[0].continuation:
            handoff.completion_notices = [
                notice for notice in handoff.completion_notices if notice["state"] == "completed"
            ]
        self.include_current_notices(handoff, inherited)
        return handoff

    def include_current_notices(self, handoff: HandoffArtifact, inherited=()) -> None:
        handoff.completion_notices, warning = self.completion_snapshot(
            handoff.project, (*inherited, *handoff.completion_notices),
        )
        if warning and warning not in handoff.warnings:
            handoff.warnings.append(warning)

    def completion_snapshot(self, project: str, inherited=None) -> tuple[list[dict], str]:
        from karakana.campaigns.completions import WorkGroupStore, notice_snapshot

        if inherited is None:
            saved = self.list(project=project, limit=1)
            inherited = saved[0].completion_notices if saved else ()
        warning = ""
        try:
            notices = WorkGroupStore(self.repo_root).list(project, attention=True)
        except (OSError, ValueError, sqlite3.Error):
            notices = []
            warning = "The current work group ledger is unavailable. Review the saved work group notices."
        merged = {}
        for item in inherited:
            if snapshot := notice_snapshot(item, project):
                previous = merged.get(snapshot["id"])
                if previous is None or previous["state"] != "completed" or snapshot["state"] == "completed":
                    merged[snapshot["id"]] = snapshot
        for group in notices:
            group_id = group["id"]
            previous = merged.get(group_id)
            snapshot = notice_snapshot(group, project)
            if snapshot and (snapshot["state"] == "completed" or not previous or previous["state"] != "completed"):
                merged[group_id] = snapshot
            elif group.get("attention_history") and previous and previous["state"] == "needs_attention":
                del merged[group_id]
        return sorted(
            merged.values(), key=lambda item: item.get("completed_at") or item["opened_at"], reverse=True,
        ), warning

    def run_dir(self, handoff_id: str, project: str | None = None) -> Path:
        if not handoff_id or Path(handoff_id).name != handoff_id:
            raise ValueError(f"Invalid handoff ID: {handoff_id}")
        if project:
            if Path(project).name != project:
                raise ValueError(f"Invalid project ID: {project}")
            return self.root / project / handoff_id

        project_scoped_matches = sorted(self.root.glob(f"*/{handoff_id}/handoff.json"))
        if project_scoped_matches:
            return project_scoped_matches[-1].parent

        return self.root / handoff_id

    def _handoff_json_paths(self) -> list[Path]:
        legacy = list(self.root.glob("*/handoff.json"))
        project_scoped = list(self.root.glob("*/*/handoff.json"))
        return sorted({*legacy, *project_scoped})


def generate_handoff_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + f"-handoff-{secrets.token_hex(3)}"


def _handoff_sort_key(handoff: HandoffArtifact) -> tuple[str, str, str]:
    return (handoff.updated_at, handoff.created_at, handoff.handoff_id)
