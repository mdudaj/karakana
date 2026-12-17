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
        with closing(sqlite3.connect(path, timeout=10)) as db, db:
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
            yield db, now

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
    state["plan"]["now"] = now
    return state


def save(db, run, now, state):
    db.execute("UPDATE runs SET state=?, last_tick=? WHERE id=?", (packed(state), now, run))


def expire(db, now):
    # Started attempts keep their locks until a conclusive lookup. Claims with
    # no intent are safe to reclaim because begin() fences every old attempt.
    for row in db.execute("SELECT * FROM attempts WHERE phase IN ('started','claimed') AND expires<=?",
                          (now,)).fetchall():
        phase = "unknown" if row["phase"] == "started" else "expired"
        db.execute("UPDATE attempts SET phase=? WHERE attempt=?", (phase, row["attempt"]))
        log(db, row["run"], now, phase, attempt=row["attempt"], operation=row["operation"])
        db.execute("UPDATE runs SET last_tick=? WHERE id=?", (now, row["run"]))


def operation_id(run, binding, key):
    return digest([run, binding, key])
