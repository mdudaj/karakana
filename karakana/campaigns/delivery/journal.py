"""Private single-host journal. All decisions and reservations share one transaction."""

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import stat
import time

from ..manifest import digest, packed


_SCHEMA = (
    """CREATE TABLE runs (
        id TEXT PRIMARY KEY, seed TEXT NOT NULL, state TEXT NOT NULL,
        last_tick INTEGER NOT NULL, notice TEXT)""",
    """CREATE TABLE attempts (
        attempt TEXT PRIMARY KEY, run TEXT NOT NULL REFERENCES runs(id),
        operation TEXT NOT NULL, name TEXT NOT NULL, worker TEXT NOT NULL,
        phase TEXT NOT NULL, expires INTEGER NOT NULL, locks TEXT NOT NULL,
        cost INTEGER NOT NULL, receipt TEXT)""",
    """CREATE UNIQUE INDEX unfinished ON attempts(operation)
       WHERE phase IN ('claimed', 'started', 'unknown', 'confirmed')""",
    """CREATE TABLE history (
        seq INTEGER PRIMARY KEY, run TEXT NOT NULL REFERENCES runs(id),
        tick INTEGER NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL)""",
    """CREATE TABLE observations (
        run TEXT NOT NULL REFERENCES runs(id), id TEXT NOT NULL,
        fingerprint TEXT NOT NULL, PRIMARY KEY (run, id))""",
)


def _private(path, *, directory):
    info = path.lstat()
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    if not valid or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Delivery journal must be private and owned by this user")


def log(db, run, now, action, **detail):
    db.execute("INSERT INTO history(run,tick,action,detail) VALUES(?,?,?,?)",
               (run, now, action, packed(detail)))


class _Connection(sqlite3.Connection):
    """Remember which protected runs were checked before their first change."""


def _fingerprint(db, run):
    records = []
    for source in ("runs WHERE id=?", "attempts WHERE run=? ORDER BY attempt",
                   "observations WHERE run=? ORDER BY id", "history WHERE run=? ORDER BY seq"):
        records.append([tuple(row) for row in db.execute("SELECT * FROM " + source, (run,))])
    return digest(records)


def protect(db, run):
    """Register a new publication in the same transaction as admission."""
    db.execute("CREATE TABLE IF NOT EXISTS publications (run TEXT PRIMARY KEY, stamp TEXT NOT NULL)")
    db.execute("INSERT INTO publications VALUES(?, '')", (run,))
    db.checked[run] = None
    db.protected = True


def check_publication(db, run, state):
    if run in db.checked:
        return
    row = db.execute("SELECT stamp FROM publications WHERE run=?", (run,)).fetchone() if db.protected else None
    if not row and not state.get("publication"):
        return
    if not row or state.get("publication") is not True or row[0] != _fingerprint(db, run):
        raise ValueError("Publication journal changed. Inspect trusted history before continuing.")
    db.checked[run] = row[0]


def check_publications(db, now):
    """Integration depends on other groups' unresolved operations as well."""
    if db.protected:
        for row in db.execute("SELECT run FROM publications"):
            load(db, row[0], now)
    for row in db.execute("SELECT id FROM runs WHERE json_extract(state,'$.publication')=1"):
        load(db, row[0], now)


class Storage:
    def __init__(self, root: Path, *, clock=time.time):
        self.path = root.resolve() / ".karakana" / "delivery" / "state.sqlite3"
        self.clock = clock

    @contextmanager
    def transaction(self, *, create=False):
        path = self.path
        if path.resolve() != path:
            raise ValueError("Delivery journal cannot use a symbolic link")
        if create:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            _private(path.parent, directory=True)
            os.close(os.open(path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600))
        if not path.exists():
            raise ValueError("No delivery journal. Start a run first.")
        _private(path.parent, directory=True)
        _private(path, directory=False)
        with closing(sqlite3.connect(path, timeout=10, factory=_Connection)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0 and create:
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute("PRAGMA user_version=1")
            elif version != 1:
                raise ValueError("Unsupported delivery journal version")
            now = int(self.clock())
            latest = db.execute("SELECT MAX(last_tick) FROM runs").fetchone()[0]
            if latest is not None and now < latest:
                raise ValueError("Journal clock moved backwards")
            db.checked = {}
            db.protected = bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='publications'").fetchone())
            before = db.total_changes
            yield db, now
            if db.total_changes != before:
                for run, previous in db.checked.items():
                    current = _fingerprint(db, run)
                    if current != previous:
                        db.execute("UPDATE publications SET stamp=? WHERE run=?", (current, run))

    def history(self, run):
        with self.transaction() as (db, _):
            rows = db.execute("SELECT seq,tick,action,detail FROM history WHERE run=? ORDER BY seq", (run,))
            history = [dict(row) | {"detail": json.loads(row["detail"])} for row in rows]
            if not history:
                raise ValueError("Unknown run")
            return history


def load(db, run, now):
    row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
    if not row:
        raise ValueError("Unknown run")
    state = json.loads(row["state"])
    check_publication(db, run, state)
    state["plan"]["now"] = now
    return state


def save(db, run, now, state):
    db.execute("UPDATE runs SET state=?, last_tick=? WHERE id=?", (packed(state), now, run))


def expire(db, now):
    # Started attempts keep their locks until a conclusive lookup. Claims with
    # no intent are safe to reclaim because begin() fences every old attempt.
    for row in db.execute("SELECT * FROM attempts WHERE phase IN ('started','claimed') AND expires<=?",
                          (now,)).fetchall():
        load(db, row["run"], now)
        phase = "unknown" if row["phase"] == "started" else "expired"
        db.execute("UPDATE attempts SET phase=? WHERE attempt=?", (phase, row["attempt"]))
        log(db, row["run"], now, phase, attempt=row["attempt"], operation=row["operation"])
        db.execute("UPDATE runs SET last_tick=? WHERE id=?", (now, row["run"]))


def operation_id(run, binding, key):
    return digest([run, binding, key])
