"""Bind a local release exercise to completed M5 evidence and one immutable plan."""

import hashlib
import json
import re
import time

from ...manifest import digest
from ...supervisor import _lock
from ..contract import _fields, _name, _number, _require
from ..integration.roster import _git
from ..journal import Storage, load, log
from ..preview import runner
from . import stage

# Only the reviewed M5 recovery image may be reconstructed from Git.
_ROLLBACK = {
    "roster.py": "434f0d7a43fdbf7eb0c34373820ff854cb9019720a59385c95a9e4e783185686",
    "page.html": "4caf9d8a47e60ec759f2658ffd29b7ef0b49f28b2b53e69a925737851ed73c45",
}


def _validate(plan):
    _fields(plan, "mode environment grant owner run group notice candidate rollback valid_until window")
    _require(plan["mode"] == "release" and plan["environment"] == "roster-disposable"
             and plan["grant"] == "qualify-and-restore", "Authorize the disposable roster exercise only")
    for key in ("owner", "run", "group"):
        _name(plan[key])
    _name(plan["notice"], re.compile("[a-f0-9]{64}"))
    for key in ("candidate", "rollback"):
        _name(plan[key], re.compile("[a-f0-9]{40}"))
    _require(plan["candidate"] != plan["rollback"], "Choose distinct verified revisions")
    for key in ("valid_until", "window"):
        _number(plan[key], key)
    _require(2 <= plan["window"] <= 60, "Observe health for 2 to 60 seconds")


def _evidence(db, plan):
    verified = []
    pending = complete = publication = None
    for row in db.execute("SELECT run,detail FROM history WHERE action='integration' ORDER BY seq"):
        item = json.loads(row["detail"])
        if item["group"] != plan["group"]:
            continue
        _require(not complete, "Integration history changed after completion")
        if item["event"] == "intent":
            _require(not pending, "Ambiguous integration history")
            pending = item
        elif item["event"] == "verified":
            _require(pending and pending["operation"] == item["operation"], "Missing integration intent")
            verified.append(pending | {"sha": item["sha"]})
            pending = None
        elif item["event"] == "complete":
            complete = item
            publication = row["run"]
    shas = [item["sha"] for item in verified]
    _require(complete and not pending and shas[-2:] == [plan["rollback"], plan["candidate"]]
             and verified[-1]["base"] == plan["rollback"] and verified[-1]["publication"] == publication
             and plan["notice"] == complete["notice"] == digest([verified[-1]["scope"], shas, complete["journey"]]),
             "Match the completed integration notice and its final two verified squashes")
    return publication, dict(rollback=verified[-2]["tree"], candidate=verified[-1]["tree"])


def _build(root, plan, key, tree):
    sha = plan[key]
    actual = _git(root, "show", "-s", "--format=%T %P", sha).decode().split()
    _require(actual[0] == tree and (key != "candidate" or actual[1:] == [plan["rollback"]]),
             "The Git revision differs from the verified integration")
    files = runner.assets()
    for name, checksum in _ROLLBACK.items():
        content = _git(root, "show", f"{tree}:karakana/campaigns/delivery/preview/{name}")
        trusted = hashlib.sha256(content).hexdigest() == checksum if key == "rollback" else content == files[name]
        _require(trusted, "Use reviewed rollback assets and the matching installed candidate")
        files[name] = content
    return files


def _record(db, publication, now, plan, approval, event, **fields):
    load(db, publication, now)
    log(db, publication, now, "release", operation=plan["run"], approval=approval, event=event, **fields)
    db.execute("UPDATE runs SET last_tick=? WHERE id=?", (now, publication))


def release(root, plan, *, apply=None, guard=lambda: True, clock=time.time):
    _validate(plan)
    store = Storage(root, clock=clock)
    with store.transaction() as (db, now):
        publication, trees = _evidence(db, plan)
        load(db, publication, now)
    builds = {key: _build(root, plan, key, tree) for key, tree in trees.items()}
    info = dict(plan=plan, builds={k: runner.fingerprint(v) for k, v in builds.items()})
    approval = digest(info)
    if apply is None:
        _require(now + plan["window"] < plan["valid_until"], "Allow time for the full observation window")
        return dict(status="local", approval=approval, **info)
    _require(apply == approval, "Use the inspected release digest")

    def check():
        if not guard() or clock() >= plan["valid_until"]:
            raise stage.Withdrawn

    with _lock(store.path.parent / "release.lock") as lock:
        _require(lock is not None, "Another release exercise is active")
        with store.transaction() as (db, now):
            intent = False
            for row in db.execute("SELECT detail FROM history WHERE action='release' ORDER BY seq"):
                item = json.loads(row["detail"])
                if item["operation"] != plan["run"]:
                    continue
                _require(item["approval"] == approval, "This run name already identifies a different exercise")
                if item["event"] == "receipt":
                    return item["result"]
                intent = True
            _require(guard() and now + plan["window"] < plan["valid_until"],
                     "The release grant changed or has too little time remaining")
            if not intent:
                _record(db, publication, now, plan, approval, "intent")
        # The lock survives until teardown. Parent death closes the child pipe.
        # After a crash only fresh isolated work is possible, never a partial pass.
        try:
            outcome = stage.qualify(builds, plan["window"], check)
        except stage.Withdrawn:
            outcome = dict(status="stopped", stage="authority", recovery="withheld")
        with store.transaction() as (db, now):
            if not guard() or clock() >= plan["valid_until"]:
                if outcome["status"] == "qualified":
                    outcome = dict(status="stopped", stage="authority", recovery=outcome["recovery"])
                outcome["authority"] = "withdrawn-or-expired"
            result = dict(**outcome, operation=plan["run"], environment=plan["environment"],
                          candidate=plan["candidate"], rollback=plan["rollback"], builds=info["builds"],
                          approval=approval, finished=now)
            _record(db, publication, now, plan, approval, "receipt", result=result)
            return result
