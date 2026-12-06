"""Durable locally reviewed group work, independent of the simulator."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

from karakana.handoffs.redaction import contains_unredacted_secret, redact_handoff_text

GROUP_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}\Z")


class WorkGroupStore:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.path = self.root / ".karakana" / "work-groups" / "completions.sqlite3"

    @contextmanager
    def _db(self, *, write=False):
        if self.path.resolve() != self.path:
            raise ValueError("Work group storage must not use a symbolic link.")
        if write:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
            os.close(fd)
        if not self.path.is_file() or (os.name == "posix" and self.path.stat().st_mode & 0o077):
            raise ValueError("Work group storage must be a private file.")
        mode = "rw" if write else "ro"
        with closing(sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            if write:
                db.execute("""CREATE TABLE IF NOT EXISTS work_groups (
                    project TEXT NOT NULL, id TEXT NOT NULL, manifest TEXT NOT NULL,
                    completed_at TEXT, evidence TEXT,
                    PRIMARY KEY (project, id)
                )""")
                db.execute("BEGIN IMMEDIATE")
            yield db

    def issue(self, groups: list[dict]) -> None:
        if not isinstance(groups, list) or not groups:
            raise ValueError("The work group manifest must contain a nonempty list.")
        with self._db(write=True) as db:
            for group in groups:
                _validate_group(group)
                key = (group["project"], group["id"])
                manifest = json.dumps(group, sort_keys=True)
                existing = db.execute(
                    "SELECT manifest FROM work_groups WHERE project=? AND id=?", key,
                ).fetchone()
                if existing and existing["manifest"] != manifest:
                    raise ValueError("That group was issued with a different checklist. Use a new group ID.")
                db.execute("INSERT OR IGNORE INTO work_groups (project,id,manifest) VALUES (?,?,?)", (*key, manifest))

    def complete(self, project: str, group_id: str, evidence: dict, *, reviewed: bool) -> dict:
        if not reviewed:
            raise ValueError("The lead must review every issued check before recording completion.")
        key = (_identifier(project), _identifier(group_id))
        with self._db(write=True) as db:
            record = db.execute("SELECT * FROM work_groups WHERE project=? AND id=?", key).fetchone()
            if record is None:
                raise ValueError("Issue this project work group before recording completion.")
            group = json.loads(record["manifest"])
            if not isinstance(evidence, dict) or set(evidence) != set(group["checklist"]):
                raise ValueError("Provide evidence for exactly the issued checklist keys.")
            proven = {check: self._evidence(path) for check, path in evidence.items()}
            encoded = json.dumps(proven, sort_keys=True)
            if record["completed_at"]:
                if record["evidence"] != encoded:
                    raise ValueError("The recorded completion has different evidence. Use a new group ID for a new review.")
                completed_at = record["completed_at"]
            else:
                completed_at = datetime.now(timezone.utc).isoformat()
                db.execute(
                    "UPDATE work_groups SET completed_at=?,evidence=? WHERE project=? AND id=?",
                    (completed_at, encoded, *key),
                )
        return {**group, "completed_at": completed_at, "evidence": proven}

    def list(self, project: str | None = None, *, completed_only=False) -> list[dict]:
        if project is not None:
            _identifier(project)
        if not self.path.exists():
            return []
        with self._db() as db:
            rows = db.execute(
                """SELECT manifest,completed_at,evidence FROM work_groups
                   WHERE (? IS NULL OR project=?) AND (?=0 OR completed_at IS NOT NULL)
                   ORDER BY completed_at DESC, project, id""",
                (project, project, completed_only),
            )
            return [
                {
                    **json.loads(row["manifest"]), "completed_at": row["completed_at"],
                    "evidence": json.loads(row["evidence"]) if row["evidence"] else {},
                }
                for row in rows
            ]

    def _evidence(self, value: str) -> dict:
        if not isinstance(value, str) or not value.strip() or contains_unredacted_secret(value):
            raise ValueError("Each checklist item needs a safe local evidence path.")
        supplied = Path(value)
        path = (self.root / supplied).resolve()
        if contains_unredacted_secret(str(path)) or redact_handoff_text(str(path)) != str(path):
            raise ValueError("Use a verification artifact that contains no secrets.")
        for part in (*supplied.parts, *path.parts):
            name = part.lower()
            if name in {"secrets", ".env", "id_rsa", "id_ed25519"} or name.startswith(".env."):
                raise ValueError("Use a verification artifact that contains no secrets.")
        if path.suffix.lower() in {".pem", ".key", ".p12"}:
            raise ValueError("Use a verification artifact that contains no secrets.")
        error = "Each checklist item needs an existing, nonempty evidence file under 10 MB."
        try:
            fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        except OSError as exc:
            raise ValueError(error) from exc
        with os.fdopen(fd, "rb") as handle:
            opened = os.fstat(handle.fileno())
            if not stat.S_ISREG(opened.st_mode) or not 0 < opened.st_size <= 10_000_000:
                raise ValueError(error)
            return {"path": str(path), "sha256": file_digest(handle, "sha256").hexdigest()}


def _identifier(value):
    if (not isinstance(value, str) or not GROUP_ID.fullmatch(value)
            or contains_unredacted_secret(value) or redact_handoff_text(value) != value):
        raise ValueError("Invalid work group, project or checklist ID.")
    return value


def _label(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 300
            or not value.isprintable() or contains_unredacted_secret(value) or redact_handoff_text(value) != value):
        raise ValueError("Work group labels must be short, printable text without secrets.")


def _validate_group(group):
    if not isinstance(group, dict) or set(group) != {"project", "id", "mode", "title", "checklist"}:
        raise ValueError("A work group requires project, id, mode, title and checklist.")
    _identifier(group["project"])
    _identifier(group["id"])
    _label(group["title"])
    checks = group["checklist"]
    if group["mode"] not in ("research", "implementation") or not isinstance(checks, dict) or not checks:
        raise ValueError("Choose research or implementation and supply a checklist.")
    for key, label in checks.items():
        _identifier(key)
        _label(label)


def notice_snapshot(item, project):
    """Keep portable human-readable fields and leave evidence paths in the local ledger."""
    if not isinstance(item, dict) or item.get("project") != project:
        return None
    try:
        group = {key: item[key] for key in ("project", "id", "mode", "title")}
        _identifier(group["id"])
        _label(group["title"])
        work = item.get("completed_work")
        if work is None and isinstance(item.get("checklist"), dict):
            work = list(item["checklist"].values())
        if group["mode"] not in ("research", "implementation") or not isinstance(work, list) or not work:
            return None
        for label in work:
            _label(label)
        when = item["completed_at"]
        if not isinstance(when, str) or datetime.fromisoformat(when).tzinfo is None:
            return None
        return {**group, "completed_at": when, "completed_work": work}
    except (KeyError, ValueError):
        return None
