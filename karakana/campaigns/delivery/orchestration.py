"""Compose existing delivery gates. The host supplies the plan and the independent reviewer."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import json
import re
import sqlite3
import time

from ..manifest import digest, packed
from ..supervisor import _lock
from .contract import STRATEGIES, _fields, _name, _names, _number, _require
from .integration import remote, roster
from .integration.controller import integrate
from .journal import Storage, _Connection, load, operation_id
from .preview import supervisor
from .preview.catalog import CAPABILITIES, ROSTER
from .preview.controller import _plan
from .preview.progress import PreviewJournal, consistent
from .pull_request import github
from .pull_request.controller import deliver, validate_destination
from .pull_request.specification import prepare
from .readiness import evaluate
from .release.controller import release

_GRANTS = {"preview": {"preview"}, "pull-request": {"preview", "publish"},
           "integrate": {"preview", "publish", "merge"}}


def _candidate(root, plan):
    dest = plan["destination"]
    validate_destination(dest)
    _require(plan["capabilities"] == ["roster"], "Only roster supports publication")
    _require(plan["review"] in ("human", "independent") and
             ("workers" in dest) == (plan["review"] == "independent"), "Specify the exact review policy")
    if "workers" in dest:
        _names(dest["workers"])
        _require(dest["workers"], "List all implementing workers")
    _require(plan["checks"] == ["skill-eval", "pr-review"], "Require both Karakana Actions jobs")
    _name(dest["branch"], re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,159}"))
    for key in ("base", "head"):
        _name(plan[key], re.compile("[0-9a-f]{40}"))
    _require(plan["base"] != plan["head"], "Use distinct revisions")
    tree = roster.tree(root, plan["base"], plan["head"])
    files = ROSTER.inputs(root)[0]
    for name in ROSTER.products:
        _require(roster._git(root, "show", f"{tree}:karakana/campaigns/delivery/preview/{name}") == files[name],
                 "Install the reviewed candidate before publication")
    _require(roster._git(root, "show", f"{tree}:{dest['evidence']}").strip(), "Missing acceptance evidence")
    return tree


def _research(plan):
    _fields(plan, "mode snapshot")
    snapshot = plan["snapshot"]
    now = int(time.time())
    evaluate(snapshot)
    _require(snapshot["target"]["mode"] == "explore" and snapshot["grants"] == ["explore"]
             and snapshot["now"] <= now, "Expected current Explore evidence and only an Explore grant")
    return evaluate(dict(snapshot, now=now))


def inspect(root, plan):
    _require(isinstance(plan, dict), "Expected a delivery plan")
    mode = plan["mode"]
    if mode == "release":
        return release(root, plan) | dict(mode=mode)
    if mode == "explore":
        report = _research(plan)
        return dict(status="local", mode=mode, approval=digest(plan), target=report["target"],
                    next=report["next"], wake_on=report["wake_on"])
    _require(mode in _GRANTS, "Unknown delivery mode")
    remote_fields = "" if mode == "preview" else " destination head base review checks"
    _fields(plan, "version outcome mode grants valid_until capabilities" + remote_fields, "strategy")
    _require(type(plan["version"]) is int and plan["version"] == 1, "Expected version 1")
    _name(plan["outcome"])
    _number(plan["valid_until"], "expiry")
    _names(plan["grants"])
    _require(set(plan["grants"]) == _GRANTS[mode], "Grant does not match mode")
    _names(plan["capabilities"])
    _require(plan["capabilities"] and set(plan["capabilities"]) <= CAPABILITIES.keys(),
             "Select reviewed capabilities")
    strategy = plan.get("strategy", "adaptive")
    _require(strategy in STRATEGIES, "Unknown strategy")
    inputs = {name: CAPABILITIES[name].inputs(root)[1:] for name in plan["capabilities"]}
    scope = dict(plan=plan, inputs=inputs, strategy=strategy)
    if remote_fields:
        scope["tree"] = _candidate(root, plan)
    return dict(status="local", mode=mode, approval=digest(scope), **scope)


def _read(db, name, approval, now):
    row = db.execute("SELECT state,stamp FROM outcomes WHERE name=?", (name,)).fetchone()
    if row:
        state = json.loads(row[0])
        _require(row[1] == digest([name, state]) and state["approval"] == approval
                 and state["admitted"] <= now, "Outcome changed. Inspect the original plan and journal.")
        return state


def _checkpoint(store, info, previous=None, **updates):
    """One immutable admission and monotonic phase records, under the outcome lock."""
    plan, approval = info["plan"], info["approval"]
    name = plan["outcome"]
    with store.transaction() as (db, now):
        db.execute("CREATE TABLE IF NOT EXISTS outcomes (name TEXT PRIMARY KEY, state TEXT, stamp TEXT)")
        state = _read(db, name, approval, now)
        if state:
            if previous is None:
                return state
            _require(state == previous and not state.keys() & updates.keys(), "Outcome progress changed")
            state.update(updates)
        else:
            _require(previous is None and now + 300 <= plan["valid_until"],
                     "Allow five minutes for Preview and preserve the outcome record")
            state = dict(approval=approval, admitted=now)
        db.execute("INSERT OR REPLACE INTO outcomes VALUES (?,?,?)", (name, packed(state), digest([name, state])))
        return state


def _preview(root, info, state, guard):
    names = info["plan"]["capabilities"]
    parallel = len(names) > 1 and info["strategy"] != "sequential"

    def run(name):
        _require(guard(), "Delivery stopped before Preview")
        strategy = "sequential" if parallel else info["strategy"]
        plan = _plan(CAPABILITIES[name], strategy, *info["inputs"][name],
                     outcome=digest([state["approval"], name])[:32], admitted_at=state["admitted"])
        run_id = PreviewJournal(root).start(plan)["run"]
        return supervisor.supervise(root, run_id)

    with ThreadPoolExecutor(max_workers=2 if parallel else 1) as pool:
        trials = dict(zip(names, pool.map(run, names)))
    for trial in trials.values():
        current = PreviewJournal(root).resume(trial["run"])
        _require(current["ready_to_finish"] and current["notice"] == trial["notice"],
                 "Preview evidence changed")
    return trials


def _verified_trial(db, run, at, notice=None):
    row = db.execute("SELECT state,notice FROM runs WHERE id=?", (run,)).fetchone()
    _require(row, "Missing Preview record")
    state = json.loads(row["state"])
    plan = state["plan"]
    plan["now"] = at
    status = evaluate(plan) | dict(run=run)
    _require(status["ready_to_finish"] and not status["checkpoints"]
             and consistent(db, run, state, status)
             and row["notice"] == operation_id(run, status["binding"], "complete")
             and (notice is None or notice == row["notice"]), "Preview authority or evidence changed")
    return plan["valid_until"]


def _published(db, spec, now):
    snapshot = spec["snapshot"]
    run = snapshot["target"]["outcome"].removeprefix("roster-")
    _verified_trial(db, run, snapshot["now"])
    publication = digest([snapshot["target"]["project"], snapshot["target"]["outcome"]])[:24]
    saved = load(db, publication, now)
    live = saved["plan"]
    _require(saved.get("publication") and live["target"] == snapshot["target"]
             and {"monitor", "recovery"} <= set(live["ready"]) and not evaluate(live)["holds"],
             "Publication authority changed")
    return saved


@contextmanager
def _evidence(store, spec):
    """Integration also checks this guard inside a write transaction."""
    with closing(sqlite3.connect(store.path.as_uri() + "?mode=ro", uri=True, factory=_Connection)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        # A rollback-journal reader prevents a concurrent control commit
        # through the final plan read. WAL readers do not provide this fence.
        _require(db.execute("PRAGMA journal_mode").fetchone()[0] != "wal",
                 "Use the delivery journal with its original rollback journal mode")
        db.checked, db.protected = {}, True
        _published(db, spec, int(time.time()))
        yield db


def _complete(store, info, result, current):
    """Serialize the last authority check and notice with journal controls, even on replay."""
    plan = info["plan"]
    name, until = plan["outcome"], plan["valid_until"]
    notice = digest([info["approval"], result.pop("receipt")])
    with store.transaction() as (db, now):
        state = _read(db, name, info["approval"], now)
        _require(state and state.get("notice", notice) == notice, "Completion receipt changed")
        if plan["mode"] == "preview":
            for trial in result["previews"].values():
                expires = _verified_trial(db, trial["run"], now, trial["notice"])
                until = min(until, expires)
        else:
            spec = state["spec"]
            saved = _published(db, spec, now)
            until = min(until, spec["snapshot"]["valid_until"])
            if plan["mode"] == "pull-request":
                report = evaluate(saved["plan"])
                _require(saved["pr_confirmed"] and saved["poll"] == result.pop("poll")
                         and report["ready_to_finish"], "PR refresh superseded completion")
                until = min(until, *(row["until"] for row in report["proof"].values() if row["status"] == "pass"))
        if "notice" not in state:
            state["notice"] = notice
            db.execute("UPDATE outcomes SET state=?, stamp=? WHERE name=?", (packed(state), digest([name, state]), name))
        _require(current() and time.time() < until, "Delivery expired or stopped before completion")
    result["notice"] = notice


def _publication(root, info, state, store, current):
    plan = info["plan"]
    dest = plan["destination"]
    if "spec" not in state:
        trial = _preview(root, info, state, current)["roster"]
        _require(current(), "Delivery stopped before publication")
        spec = prepare(dest, plan["head"], plan["base"], trial, int(time.time()), valid_until=plan["valid_until"])
        state = _checkpoint(store, info, state, spec=spec)
    spec = state["spec"]

    def guard():
        return current(spec)

    # Only the initial admission may precede the publication row. Both
    # controllers call guard after admission and before any external effect.
    _require(current(), "Delivery stopped before publication")
    if "integration" not in state:
        report = deliver(root, spec, publish=digest(spec), recover=True, guard=guard, include_poll=True)
        result = {k: report[k] for k in ("status", "url", "run", "checks", "reason", "independent") if k in report}
        review = report.get("independent") or {}
        if report["status"] == "repair" or report.get("review") == "changes-requested":
            return result | dict(status="repair", reason="Check failed or changes requested")
        if review and review["action"] != "passed":
            return result | dict(status=review["action"])
        if report["status"] != "complete":
            return result
        _require(review or plan["review"] == "human", "Missing independent review")
        operation = operation_id(report["run"], report["binding"], "pr")
        pr = github.lookup(dest, report["target"], operation)
        _require(pr, "Missing PR at review gate")
        with store.transaction() as (db, now):
            publication = load(db, report["run"], now)
            _require(publication["poll"] == report["poll"] and publication["pr_confirmed"]
                     and publication["remote_pr"] == github.identity(pr)
                     and {"monitor", "recovery"} <= set(publication["plan"]["ready"])
                     and evaluate(publication["plan"])["ready_to_finish"], "Publication changed at review gate")
        candidate = dict(number=pr["number"], spec=spec)
        remote.reviewed(pr, plan, candidate, info["tree"])
        if plan["mode"] == "pull-request":
            _require(guard(), "Delivery stopped at review gate")
            return result | dict(receipt=report["notice"], poll=report["poll"])
        integration = dict(mode="integrate", group=plan["outcome"], repo=dest["repo"], base=dest["base"],
                           start=plan["base"], branches=[dest["branch"]], review=plan["review"],
                           checks=plan["checks"], grant="squash", valid_until=spec["snapshot"]["valid_until"],
                           candidates=[candidate])
        state = _checkpoint(store, info, state, integration=integration)
    # A pending squash can already have closed the PR. Reconcile before any open-PR query.
    integration = state["integration"]
    result = integrate(root, integration, apply=digest(integration), guard=guard)
    _require(guard(), "Delivery stopped at integration gate")
    if "notice" in result:
        result["receipt"] = result.pop("notice")
    return result


def advance(root, plan, approval, current):
    if isinstance(plan, dict) and plan.get("mode") == "release":
        # The release controller validates builds and the exact digest. Only a
        # new exercise needs enough remaining time for the observation window.
        _number(plan["valid_until"], "expiry")
        _require(approval and current() and time.time() < plan["valid_until"], "Missing or expired release grant")
        result = release(root, plan, apply=approval, guard=current)
        _require(result["status"] != "qualified" or (current() and time.time() < plan["valid_until"]),
                 "Release grant changed before completion")
        return dict(mode="release", **result) | (dict(notice=digest(result)) if result["status"] == "qualified" else {})

    info = inspect(root, plan)
    _require(approval == info["approval"] and current(), "Use the exact approved outcome digest")
    mode = info["mode"]
    if mode == "explore":
        report = _research(plan)
        if not report["ready_to_finish"]:
            return dict(mode=mode, status="hold", next=report["next"], wake_on=report["wake_on"])
        return dict(mode=mode, status="complete", notice=digest([approval, report["binding"]]), proof=report["proof"])

    store = Storage(root)

    def guard(spec=None):
        # Git and journal reads may block. Recheck the launcher, plan and
        # applicable deadline last, including after committed remote intent.
        if not current() or inspect(root, plan)["approval"] != approval:
            return False
        until = plan["valid_until"]
        if spec is not None:
            with _evidence(store, spec) as db:
                saved = _read(db, plan["outcome"], approval, int(time.time()))
                _require(saved and saved.get("spec") == spec, "Missing or changed outcome evidence")
                return current() and time.time() < min(until, spec["snapshot"]["valid_until"])
        return current() and time.time() < until

    _require(guard(), "Delivery expired or inputs changed")
    with store.transaction(create=True):
        pass
    with _lock(store.path.parent / ("outcome-" + digest(plan["outcome"]) + ".lock")) as lock:
        _require(lock is not None, "Another controller owns this outcome")
        state = _checkpoint(store, info)
        if mode == "preview":
            trials = _preview(root, info, state, guard)
            result = dict(status="complete", previews=trials, receipt=digest([v["notice"] for v in trials.values()]))
        else:
            result = _publication(root, info, state, store, guard)
        _require(guard(), "Delivery stopped or inputs changed")
        if result["status"] == "complete":
            _complete(store, info, result, current)
        return dict(mode=mode, outcome=plan["outcome"], **result)
