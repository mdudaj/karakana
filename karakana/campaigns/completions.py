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
                db.execute("""CREATE TABLE IF NOT EXISTS legacy_review_assignments (
                    project TEXT NOT NULL, id TEXT NOT NULL, assignment TEXT NOT NULL,
                    PRIMARY KEY (project, id)
                )""")
                db.execute("""CREATE TABLE IF NOT EXISTS work_group_attention (
                    project TEXT NOT NULL, id TEXT NOT NULL, attention_id TEXT NOT NULL,
                    opened_at TEXT NOT NULL, closed_at TEXT, details TEXT NOT NULL,
                    PRIMARY KEY (project, id, attention_id)
                )""")
                db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS work_group_one_open_attention
                    ON work_group_attention (project, id) WHERE closed_at IS NULL""")
            else:
                db.execute("BEGIN")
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

    @staticmethod
    def _record(db, key):
        record = db.execute("SELECT * FROM work_groups WHERE project=? AND id=?", key).fetchone()
        if record is None:
            raise ValueError("Issue this project work group first.")
        return record

    def assign_reviewer(self, project: str, group_id: str, reviewer: str, workers: list[str]) -> None:
        """Assign roles once for an existing pending legacy group."""
        key = (_identifier(project), _identifier(group_id))
        _validate_roles(reviewer, workers)
        assignment = json.dumps({"reviewer": reviewer, "workers": sorted(workers)}, sort_keys=True)
        with self._db(write=True) as db:
            record = self._record(db, key)
            previous = db.execute(
                "SELECT assignment FROM legacy_review_assignments WHERE project=? AND id=?", key,
            ).fetchone()
            if previous and previous["assignment"] == assignment:
                return
            if previous or record["completed_at"] or "reviewer" in json.loads(record["manifest"]):
                raise ValueError("Only pending legacy groups without a reviewer can receive an assignment.")
            db.execute("INSERT INTO legacy_review_assignments VALUES (?,?,?)", (*key, assignment))

    def complete(self, project: str, group_id: str, evidence: dict, *, reviewer: str, reviewed: bool) -> dict:
        if not reviewed:
            raise ValueError("The assigned reviewer must attest to every issued check with --reviewed.")
        key = (_identifier(project), _identifier(group_id))
        reviewer = _identifier(reviewer)
        with self._db(write=True) as db:
            record = self._record(db, key)
            group = self._manifest(db, record)
            if "reviewer" not in group:
                if record["completed_at"]:
                    raise ValueError("This legacy completion is already recorded.")
                raise ValueError("Assign an independent reviewer to this legacy group first.")
            if reviewer != group["reviewer"]:
                raise ValueError("Only the assigned reviewer can record completion.")
            if not isinstance(evidence, dict) or set(evidence) != set(group["checklist"]):
                raise ValueError("Provide evidence for exactly the issued checklist keys.")
            proven = {check: self._reviewed_evidence(entry) for check, entry in evidence.items()}
            encoded = json.dumps(proven, sort_keys=True)
            completed_at = record["completed_at"]
            if completed_at:
                if record["evidence"] != encoded:
                    raise ValueError("The recorded completion has different evidence. Use a new group ID for a new review.")
            else:
                completed_at = _now()
                db.execute(
                    "UPDATE work_groups SET completed_at=?,evidence=? WHERE project=? AND id=?",
                    (completed_at, encoded, *key),
                )
                db.execute(
                    """UPDATE work_group_attention SET closed_at=?
                       WHERE project=? AND id=? AND closed_at IS NULL""",
                    (completed_at, *key),
                )
        return {**group, "completed_at": completed_at, "evidence": proven}

    def open_attention(self, project: str, group_id: str, attention_id: str, *,
                       reason: str, owner: str, next_action: str, reference: str) -> dict:
        key = (_identifier(project), _identifier(group_id))
        attention_id = _identifier(attention_id)
        _identifier(owner)
        for value in (reason, next_action, reference):
            _label(value)
        details = json.dumps({
            "reason": reason, "owner": owner, "next_action": next_action, "reference": reference,
        }, sort_keys=True)
        with self._db(write=True) as db:
            record = self._record(db, key)
            if record["completed_at"]:
                raise ValueError("This work group is already completed.")
            previous = db.execute(
                "SELECT * FROM work_group_attention WHERE project=? AND id=? AND attention_id=?",
                (*key, attention_id),
            ).fetchone()
            if previous:
                if previous["closed_at"] or previous["details"] != details:
                    raise ValueError("This attention ID was already used. Inspect private details before retrying.")
                opened_at = previous["opened_at"]
            else:
                if db.execute(
                    "SELECT 1 FROM work_group_attention WHERE project=? AND id=? AND closed_at IS NULL", key,
                ).fetchone():
                    raise ValueError("This group already has open attention. Resolve it before opening another item.")
                opened_at = _now()
                db.execute(
                    """INSERT INTO work_group_attention (project,id,attention_id,opened_at,details)
                       VALUES (?,?,?,?,?)""",
                    (*key, attention_id, opened_at, details),
                )
            group = json.loads(record["manifest"])
            return {"project": project, "id": group_id, "mode": group["mode"],
                    "state": "needs_attention", "opened_at": opened_at}

    def resolve_attention(self, project: str, group_id: str, attention_id: str) -> None:
        key = (_identifier(project), _identifier(group_id), _identifier(attention_id))
        with self._db(write=True) as db:
            result = db.execute(
                """UPDATE work_group_attention SET closed_at=COALESCE(closed_at, ?)
                   WHERE project=? AND id=? AND attention_id=?""",
                (_now(), *key),
            )
            if not result.rowcount:
                raise ValueError("No attention item matches this project, group and attention ID.")

    @staticmethod
    def _manifest(db, record, *, has_assignments=True):
        group = json.loads(record["manifest"])
        if has_assignments and "reviewer" not in group:
            assignment = db.execute(
                "SELECT assignment FROM legacy_review_assignments WHERE project=? AND id=?",
                (record["project"], record["id"]),
            ).fetchone()
            if assignment:
                group.update(json.loads(assignment["assignment"]))
        return group

    def list(self, project: str | None = None, *, completed_only=False, attention=False) -> list[dict]:
        if project is not None:
            _identifier(project)
        if not self.path.exists():
            return []
        with self._db() as db:
            tables = {row["name"] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            rows = db.execute(
                """SELECT * FROM work_groups
                   WHERE (? IS NULL OR project=?) AND (?=0 OR completed_at IS NOT NULL)
                   ORDER BY completed_at DESC, project, id""",
                (project, project, completed_only),
            )
            groups = []
            for row in rows:
                group = self._manifest(db, row, has_assignments="legacy_review_assignments" in tables)
                group.update(completed_at=row["completed_at"],
                             evidence=json.loads(row["evidence"]) if row["evidence"] else {})
                if attention and "work_group_attention" in tables:
                    history = db.execute(
                        """SELECT * FROM work_group_attention WHERE project=? AND id=?
                           ORDER BY opened_at DESC, attention_id""",
                        (row["project"], row["id"]),
                    )
                    group["attention_history"] = [
                        {**json.loads(item["details"]), "attention_id": item["attention_id"],
                         "opened_at": item["opened_at"], "closed_at": item["closed_at"]}
                        for item in history
                    ]
                groups.append(group)
            return groups

    def _reviewed_evidence(self, entry: dict) -> dict:
        if (not isinstance(entry, dict) or set(entry) != {"path", "sha256"}
                or not isinstance(entry["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", entry["sha256"])):
            raise ValueError("Each check needs the reviewed file path and its lowercase SHA-256.")
        fingerprint = self._evidence(entry["path"])
        if fingerprint["sha256"] != entry["sha256"]:
            raise ValueError("An evidence file differs from the reviewed SHA-256. Review it again before completing.")
        return fingerprint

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


def _now():
    return datetime.now(timezone.utc).isoformat()


def _identifier(value):
    if (not isinstance(value, str) or not GROUP_ID.fullmatch(value)
            or contains_unredacted_secret(value) or redact_handoff_text(value) != value):
        raise ValueError("Invalid work group, project, checklist or assignment ID.")
    return value


def _label(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 300
            or not value.isprintable() or contains_unredacted_secret(value) or redact_handoff_text(value) != value):
        raise ValueError("Work group labels must be short, printable text without secrets.")


def _validate_roles(reviewer, workers):
    reviewer = _identifier(reviewer).casefold()
    if not isinstance(workers, list) or not workers:
        raise ValueError("Assign at least one worker.")
    worker_ids = {_identifier(worker).casefold() for worker in workers}
    if reviewer in worker_ids or len(worker_ids) != len(workers):
        raise ValueError("Assign distinct workers and a reviewer who is independent of the workers.")


def _validate_group(group):
    fields = {"project", "id", "mode", "title", "checklist", "lead", "task_ref", "workers", "reviewer"}
    if not isinstance(group, dict) or set(group) != fields:
        raise ValueError("A work group requires project, id, mode, title, checklist, lead, task_ref, workers and reviewer.")
    _identifier(group["project"])
    _identifier(group["id"])
    _identifier(group["lead"])
    _label(group["task_ref"])
    _label(group["title"])
    _validate_roles(group["reviewer"], group["workers"])
    checks = group["checklist"]
    if group["mode"] not in ("research", "implementation") or not isinstance(checks, dict) or not checks:
        raise ValueError("Choose research or implementation and supply a checklist.")
    for key, label in checks.items():
        _identifier(key)
        _label(label)


def notice_snapshot(item, project):
    """Project-scoped portable projection, including older detailed snapshots."""
    if not isinstance(item, dict) or item.get("project") != project:
        return None
    try:
        _identifier(project)
        group_id = _identifier(item["id"])
        mode = item["mode"]
        if mode not in ("research", "implementation"):
            return None
        if item.get("completed_at"):
            state, field, when = "completed", "completed_at", item["completed_at"]
        else:
            state, field = "needs_attention", "opened_at"
            when = item.get(field) if item.get("state") == state else next(
                (entry[field] for entry in item.get("attention_history", []) if not entry["closed_at"]), None,
            )
        if not isinstance(when, str) or datetime.fromisoformat(when).tzinfo is None:
            return None
        return {"project": project, "id": group_id, "mode": mode, field: when, "state": state}
    except (KeyError, ValueError, TypeError):
        return None
