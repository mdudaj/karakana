"""Transactional campaign state and decision inbox for the local simulator."""

from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import stat
from uuid import uuid4

from .manifest import digest, packed
from .preflight import preflight

MAX_WORKERS = 2
SCHEMA = """
CREATE TABLE IF NOT EXISTS campaigns (
    id TEXT PRIMARY KEY, manifest TEXT NOT NULL, digest TEXT NOT NULL,
    approved_digest TEXT, approved_at TEXT, approved_uid INTEGER
);
CREATE TABLE IF NOT EXISTS tasks (
    campaign_id TEXT NOT NULL REFERENCES campaigns(id), id TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending',
    attempt TEXT, result TEXT,
    PRIMARY KEY (campaign_id, id)
);
CREATE TABLE IF NOT EXISTS claims (
    resource TEXT PRIMARY KEY, attempt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inbox (
    campaign_id TEXT NOT NULL REFERENCES campaigns(id), kind TEXT NOT NULL,
    subject TEXT NOT NULL, detail TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY (campaign_id, kind, subject)
);
"""


@dataclass(frozen=True)
class Claim:
    campaign_id: str
    attempt: str
    task: dict


class NotReady(ValueError):
    def __init__(self, report: list[dict]):
        super().__init__("Resolve the preflight issues before approving this campaign.")
        self.report = report


class CampaignStore:
    def __init__(self, root: Path):
        self.root = root.resolve()
        if not (self.root / "workspaces").is_dir():
            raise ValueError("Run campaign commands from the Karakana harness root.")
        self.path = self.root / ".karakana" / "campaigns" / "state.sqlite3"
        if self.path.resolve() != self.path:
            raise ValueError("Campaign runtime storage must not use a symbolic link.")

    def _initialize(self) -> None:
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        self._require_private(self.path.parent)
        fd = os.open(self.path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
        os.close(fd)
        with self._connection() as db:
            db.executescript(SCHEMA)

    @staticmethod
    def _require_private(path: Path, *, directory=True) -> None:
        info = path.lstat()
        expected = stat.S_ISDIR if directory else stat.S_ISREG
        if not expected(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Campaign runtime storage must be private and owned by this user.")

    @contextmanager
    def _connection(self, *, write=False):
        if not self.path.exists():
            raise ValueError("No campaign store exists. Plan a campaign first.")
        self._require_private(self.path.parent)
        self._require_private(self.path, directory=False)
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db

    @staticmethod
    def _campaign(db, campaign_id: str) -> tuple[sqlite3.Row, dict]:
        row = db.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        if row is None:
            raise ValueError(f"Campaign not found: {campaign_id}.")
        manifest = json.loads(row["manifest"])
        if row["digest"] != digest(manifest) or campaign_id != row["digest"][:16]:
            raise ValueError("The stored manifest does not match its campaign digest.")
        return row, manifest

    def plan(self, manifest: dict) -> str:
        self._initialize()
        fingerprint = digest(manifest)
        campaign_id = fingerprint[:16]
        with self._connection(write=True) as db:
            inserted = db.execute(
                "INSERT OR IGNORE INTO campaigns (id,manifest,digest) VALUES (?,?,?)",
                (campaign_id, packed(manifest), fingerprint),
            )
            if inserted.rowcount:
                db.executemany("INSERT INTO tasks (campaign_id,id) VALUES (?,?)",
                               [(campaign_id, task["id"]) for task in manifest["tasks"]])
            else:
                row, _ = self._campaign(db, campaign_id)
                if row["digest"] != fingerprint:
                    raise ValueError("Campaign identifier collision.")
        return campaign_id

    def manifest(self, campaign_id: str) -> dict:
        with self._connection() as db:
            return self._campaign(db, campaign_id)[1]

    def approve(self, campaign_id: str, expected_digest: str) -> None:
        with self._connection() as db:
            row, manifest = self._campaign(db, campaign_id)
            if row["digest"] != expected_digest:
                raise ValueError("Approval must match the exact manifest digest.")
        results = preflight(self.root, manifest)
        if any(item["issues"] for item in results):
            raise NotReady(results)
        with self._connection(write=True) as db:
            row, _ = self._campaign(db, campaign_id)
            if row["digest"] != expected_digest:
                raise ValueError("The manifest changed during approval.")
            db.execute(
                "UPDATE campaigns SET approved_digest=?, approved_at=?, approved_uid=? "
                "WHERE id=? AND approved_digest IS NULL",
                (expected_digest, _now(), os.getuid(), campaign_id),
            )

    def recheck_group(self, campaign_id: str) -> dict:
        with self._connection() as db:
            row, manifest = self._campaign(db, campaign_id)
            self._require_approval(row)
            states = self._states(db, campaign_id)
        pending = [task for task in manifest["tasks"] if states[task["id"]] == "pending"]
        report = preflight(self.root, manifest, pending)
        with self._connection(write=True) as db:
            row, _ = self._campaign(db, campaign_id)
            self._require_approval(row)
            blocked = {}
            for task in report:
                if not task["issues"]:
                    continue
                issue = "Readiness changed before dispatch. " + " ".join(task["issues"])
                updated = db.execute(
                    "UPDATE tasks SET state='needs_decision', result=? "
                    "WHERE campaign_id=? AND id=? AND state='pending'",
                    (packed({"issue": issue}), campaign_id, task["task_id"]),
                )
                if updated.rowcount:
                    blocked.setdefault((task["project"], issue), []).append(task["task_id"])
            for (project, issue), task_ids in blocked.items():
                subject = task_ids[0]
                detail = f"{project} ({', '.join(task_ids)}). {issue}"
                self._notify(db, campaign_id, "needs_decision", subject, detail)
        return manifest

    def claim(self, campaign_id: str) -> Claim | None:
        with self._connection(write=True) as db:
            row, manifest = self._campaign(db, campaign_id)
            self._require_approval(row)
            if db.execute("SELECT COUNT(*) FROM tasks WHERE state='running'").fetchone()[0] >= MAX_WORKERS:
                return None
            states = self._states(db, campaign_id)
            held = {entry[0] for entry in db.execute("SELECT resource FROM claims")}
            for task in manifest["tasks"]:
                resources = {f"repository:{task['common_dir']}", *(f"shared:{name}" for name in task["resources"])}
                if (states[task["id"]] != "pending" or held & resources
                        or any(states[parent] != "simulated_passed" for parent in task["depends_on"])):
                    continue
                attempt = uuid4().hex
                db.executemany("INSERT INTO claims VALUES (?,?)", [(resource, attempt) for resource in resources])
                db.execute(
                    "UPDATE tasks SET state='running', attempt=? WHERE campaign_id=? AND id=?",
                    (attempt, campaign_id, task["id"]),
                )
                return Claim(campaign_id, attempt, task)
            return None

    def finish(self, claim: Claim, *, checks: dict[str, bool] | None = None, issue: str | None = None) -> None:
        with self._connection(write=True) as db:
            _, manifest = self._campaign(db, claim.campaign_id)
            task = next((task for task in manifest["tasks"] if task["id"] == claim.task["id"]), None)
            if task is None:
                raise ValueError("Task is outside the approved campaign.")
            if not issue and (checks is None or checks.keys() != task["checklist"].keys()
                                  or any(value is not True for value in checks.values())):
                issue = "The simulated checklist has a missing or failed result."
            state = "needs_decision" if issue else "simulated_passed"
            result = {"issue": issue} if issue else {"simulated_checks": checks}
            updated = db.execute(
                "UPDATE tasks SET state=?, result=? WHERE campaign_id=? AND id=? AND attempt=? AND state='running'",
                (state, packed(result), claim.campaign_id, task["id"], claim.attempt),
            )
            if not updated.rowcount:
                raise ValueError("The attempt no longer owns this task.")
            db.execute("DELETE FROM claims WHERE attempt=?", (claim.attempt,))
            if issue:
                self._notify(db, claim.campaign_id, "needs_decision", task["id"], issue)
            if set(self._states(db, claim.campaign_id).values()) == {"simulated_passed"}:
                self._notify(db, claim.campaign_id, "simulation_complete", claim.campaign_id,
                             "Every approved checklist passed in simulation.")

    def status(self, campaign_id: str) -> dict:
        with self._connection() as db:
            row, manifest = self._campaign(db, campaign_id)
            tasks = {record["id"]: dict(record) for record in db.execute(
                "SELECT id,state,attempt,result FROM tasks WHERE campaign_id=?", (campaign_id,),
            )}
            inbox = [dict(event) for event in db.execute(
                "SELECT kind,subject,detail,recorded_at FROM inbox WHERE campaign_id=? ORDER BY rowid",
                (campaign_id,),
            )]
        waiting = {record["id"] for record in tasks.values() if record["state"] == "needs_decision"}
        while dependents := {
            task["id"] for task in manifest["tasks"]
            if tasks[task["id"]]["state"] == "pending" and waiting.intersection(task["depends_on"])
        } - waiting:
            waiting.update(dependents)
        for task in manifest["tasks"]:
            record = tasks[task["id"]]
            if record["state"] == "pending" and task["id"] in waiting:
                record["state"] = "blocked_by_dependency"
            record.update(project=task["project"], title=task["title"], base=task["base"],
                          depends_on=task["depends_on"], checklist=task["checklist"],
                          result=json.loads(record["result"]) if record["result"] else None)
        states = {record["state"] for record in tasks.values()}
        return {
            "id": campaign_id, "title": manifest["title"], "digest": row["digest"],
            "approved": row["approved_digest"] == row["digest"] and row["approved_uid"] == os.getuid(),
            "approved_at": row["approved_at"],
            "state": _status(states, row["approved_digest"]),
            "tasks": [tasks[task["id"]] for task in manifest["tasks"]],
            "inbox": inbox,
        }

    @staticmethod
    def _require_approval(row) -> None:
        if row["digest"] != row["approved_digest"] or row["approved_uid"] != os.getuid():
            raise ValueError("Approve this exact campaign before simulating work.")

    @staticmethod
    def _states(db, campaign_id: str) -> dict[str, str]:
        return dict(db.execute("SELECT id,state FROM tasks WHERE campaign_id=?", (campaign_id,)))

    @staticmethod
    def _notify(db, campaign_id: str, kind: str, subject: str, detail: str) -> None:
        db.execute("INSERT OR IGNORE INTO inbox VALUES (?,?,?,?,?)", (campaign_id, kind, subject, detail, _now()))


def _status(states: set[str], approved_digest: str | None) -> str:
    if not approved_digest:
        return "awaiting_approval"
    if states == {"simulated_passed"}:
        return "simulation_complete"
    if "running" in states:
        return "running"
    if "needs_decision" in states:
        return "needs_decision"
    return "queued"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
