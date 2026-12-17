"""Integrate an ordered prefix of M4 publications. Never publish or retry a mutation here."""

import json
import re
import time

from ...manifest import digest
from ...supervisor import _lock
from ..contract import _fields, _name, _names, _number, _require
from ..journal import Storage, check_publications, load, log, operation_id
from ..pull_request import github
from ..pull_request.controller import deliver, inspect
from ..readiness import evaluate
from . import remote, roster


def validate(plan):
    _fields(plan, "mode group repo base start branches checks review grant valid_until candidates")
    _name(plan["group"])
    _number(plan["valid_until"], "expiry")
    _require(plan["mode"] == "integrate" and plan["grant"] == "squash", "Explicit integration grant required")
    _require(plan["review"] in ("independent", "human"), "Specify the review policy")
    _names(plan["checks"])
    _require({"skill-eval", "pr-review"} <= set(plan["checks"]), "Require both Karakana Actions jobs")
    _names(plan["branches"], re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,159}"))
    candidates = plan["candidates"]
    _require(isinstance(candidates, list) and 1 <= len(candidates) <= len(plan["branches"]) <= 20,
             "Supply the ordered prefix of up to 20 branches")
    _require(plan["base"] not in plan["branches"], "Do not include the target in the task branches")
    numbers = set()
    for branch, entry in zip(plan["branches"], candidates):
        _fields(entry, "number spec")
        _number(entry["number"], "PR number")
        _require(entry["number"] and entry["number"] not in numbers, "Expected distinct PR numbers")
        numbers.add(entry["number"])
        spec = entry["spec"]
        snapshot = spec["snapshot"]
        info = inspect(spec, snapshot["now"])
        target, dest = info["target"], info["destination"]
        expected = "human" if plan["review"] == "human" else "automated"
        _require(target["project"] == "karakana" and target["scope"] == "capability"
                 and dest["repo"] == plan["repo"] and dest["base"] == plan["base"]
                 and dest["branch"] == branch and snapshot["review"] == expected
                 and set(info["checks"]) == set(plan["checks"]), "M4 scope, order or policy mismatch")
    _require(plan["start"] == candidates[0]["spec"]["snapshot"]["target"]["base"], "Wrong initial base")
    return digest(plan)


def _scope(plan):
    return digest({k: v for k, v in plan.items() if k != "candidates"})


def _record(db, run, now, group, event, **fields):
    load(db, run, now)
    log(db, run, now, "integration", group=group, event=event, **fields)
    db.execute("UPDATE runs SET last_tick=? WHERE id=?", (now, run))


def _progress(store, plan):
    merged, pending, outcome = [], None, None
    unresolved = set()
    with store.transaction() as (db, now):
        check_publications(db, now)
        rows = db.execute("SELECT run,detail FROM history WHERE action='integration' ORDER BY seq")
        for row in rows:
            item = json.loads(row["detail"])
            if item["group"] != plan["group"]:
                if item["event"] == "intent" and item["destination"] == [plan["repo"].lower(), plan["base"]]:
                    unresolved.add(item["operation"])
                elif item["event"] == "verified":
                    unresolved.discard(item["operation"])
                continue
            _require(load(db, row["run"], now).get("publication"),
                     "Unsealed integration history. Inspect the original journal.")
            if item["event"] == "intent":
                index = len(merged)
                _require(not pending and not outcome and index < len(plan["candidates"]) and item["scope"] == _scope(plan)
                         and item["candidate"] == digest(plan["candidates"][index]),
                         "Existing integration group has different scope or candidate history")
                pending = item
            elif item["event"] == "verified":
                _require(pending and item["operation"] == pending["operation"], "Unmatched squash receipt")
                merged.append(pending | {"sha": item["sha"]})
                pending = None
            else:
                _require(not outcome and item["event"] == "complete" and len(merged) == len(plan["branches"])
                         and item["notice"] == digest([_scope(plan), [m["sha"] for m in merged], item["journey"]]),
                         "Unmatched integration completion")
                outcome = item
    _require(not unresolved, "Reconcile another pending integration on this target first")
    return merged, pending, outcome


def _authorized(db, now, merged):
    for item in merged:
        state = load(db, item["publication"], now)
        publication = state["plan"]
        _require(not evaluate(publication)["holds"]
                 and {"monitor", "recovery"} <= set(publication["ready"])
                 and {"preview", "publish"} <= set(publication["grants"])
                 and state.get("publication"), "Grant changed during verification")


def _admit(store, plan, index, root, guard, merged):
    entry = plan["candidates"][index]
    spec = entry["spec"]
    report = deliver(root, spec, monitor=True, clock=store.clock, recover=True, include_poll=True)
    if report.get("independent") and report["independent"]["action"] in ("delegate", "repair", "escalate"):
        return None, dict(status=report["independent"]["action"], run=report["run"], independent=report["independent"])
    if report["status"] != "complete":
        return None, dict(status=report["status"], run=report["run"], independent=report["independent"])
    decision = report["independent"]
    if plan["review"] == "independent" and (not decision or decision["action"] != "passed"):
        return None, dict(status=decision["action"] if decision else "hold", run=report["run"], independent=decision)
    target = report["target"]
    tree = roster.tree(root, target["base"], target["head"])
    roster.verify(root, tree)
    branch = digest([spec["destination"]["repo"].casefold(), spec["destination"]["branch"]])
    # Use the publisher's fence from the last provider read through dispatch.
    # A monitor cannot supersede the passing observation after intent commits.
    with _lock(store.path.with_name("publisher-" + branch + ".lock")) as lock:
        _require(lock is not None, "Publication refresh in progress. Resume integration.")
        return _dispatch(store, plan, index, guard, merged, report, tree)


def _dispatch(store, plan, index, guard, merged, report, tree):
    entry = plan["candidates"][index]
    spec = entry["spec"]
    run, target, decision = report["run"], report["target"], report["independent"]
    operation = operation_id(run, report["binding"], "pr")
    pr = github.lookup(spec["destination"], target, operation)
    _require(pr, "Missing PR before integration")
    remote.ready(pr, plan, entry, tree)
    intent = dict(publication=run, id=pr["id"], number=entry["number"], branch=plan["branches"][index],
                  head=target["head"], base=target["base"], tree=tree,
                  destination=[plan["repo"].lower(), plan["base"]],
                  scope=_scope(plan), candidate=digest(entry), operation=digest([_scope(plan), entry]))
    with store.transaction() as (db, now):
        state = load(db, run, now)
        _authorized(db, now, merged)
        current = evaluate(state["plan"])
        _require(state["remote_pr"] == github.identity(pr), "PR identity changed before integration")
        _require(current["ready_to_finish"] and current["binding"] == report["binding"]
                 and {"monitor", "recovery"} <= set(state["plan"]["ready"])
                 and state.get("pr_confirmed") and state["poll"] == report["poll"]
                 and now < plan["valid_until"] and guard(),
                 "Authority or evidence changed before merge")
        if decision:
            _require(state["independent"]["result"] == decision["result"]
                     and decision["request"] == digest([run, report["binding"], pr["number"], pr["author"]["login"]]),
                     "Independent review no longer matches")
        # Only the latest authoritative observation for each key can expire a gate.
        until = min(plan["valid_until"], state["plan"]["valid_until"],
                    *(row["until"] for row in current["proof"].values() if row["status"] == "pass"))
        _record(db, run, now, plan["group"], "intent", **intent)
    _require(guard(), "Integration input changed or launcher stopped after intent")
    _require(store.clock() < until, "Integration evidence expired after intent")
    try:
        remote.squash(intent)
    except github.Unavailable:
        pass  # Always reconcile. A lost reply is not proof of absence.
    return intent, None


def _advance(store, root, plan, guard):
    merged, pending, outcome = _progress(store, plan)
    if merged and not pending:
        _require(remote.receipt(plan, merged[-1]) == merged[-1]["sha"], "Target receipt changed")
    while len(merged) < len(plan["candidates"]):
        index = len(merged)
        target = plan["candidates"][index]["spec"]["snapshot"]["target"]
        previous = merged[-1]["sha"] if merged else plan["start"]
        _require(target["base"] == previous, "Reverify the successor against the preceding squash")
        if pending is None:
            _require(store.clock() < plan["valid_until"] and guard(), "Integration grant expired or withdrawn")
            if merged:
                with store.transaction() as (db, now):
                    _authorized(db, now, merged)
            pending, reason = _admit(store, plan, index, root, guard, merged)
            if not pending:
                return reason | dict(branch=plan["branches"][index], merged=[r["sha"] for r in merged])
        sha = remote.receipt(plan, pending)
        with store.transaction() as (db, now):
            _record(db, pending["publication"], now, plan["group"], "verified", sha=sha, operation=pending["operation"])
        merged.append(pending | {"sha": sha})
        pending = None
    with store.transaction() as (db, now):
        _require(now < plan["valid_until"] and guard(), "Integration grant expired or withdrawn")
        _authorized(db, now, merged)
    shas = [r["sha"] for r in merged]
    if len(merged) < len(plan["branches"]):
        return dict(status="partial", merged=shas, branch=plan["branches"][len(merged)])
    if not outcome:
        last = merged[-1]
        _require(store.clock() < plan["valid_until"] and guard(), "Grant expired before combined verification")
        journey = roster.verify(root, last["tree"])
        _require(remote.receipt(plan, last) == last["sha"], "Target changed during combined verification")
        outcome = dict(notice=digest([_scope(plan), shas, journey]), journey=journey)
        with store.transaction() as (db, now):
            _authorized(db, now, merged)
            _require(now < plan["valid_until"] and guard(),
                     "Grant changed during verification")
            _record(db, last["publication"], now, plan["group"], "complete", **outcome)
    return dict(status="complete", merged=shas, notice=outcome["notice"], journey=outcome["journey"])


def integrate(root, plan, *, apply=None, watch=0, guard=lambda: True, clock=time.time):
    approval = validate(plan)
    if apply is None:
        _require(not watch, "Use --watch only on an authorized integration")
        return dict(status="local", approval=approval, branches=plan["branches"],
                    repo=plan["repo"], base=plan["base"], review=plan["review"], checks=plan["checks"],
                    valid_until=plan["valid_until"], numbers=[c["number"] for c in plan["candidates"]],
                    heads=[c["spec"]["snapshot"]["target"]["head"] for c in plan["candidates"]])
    _require(apply == approval, "Use the exact integration plan digest")
    store = Storage(root, clock=clock)
    with store.transaction():
        pass  # Verify private journal ownership before using its directory.
    deadline = time.monotonic() + watch
    while True:
        with _lock(store.path.parent / "integration.lock") as lock:
            _require(lock is not None, "Another integration writer is active")
            try:
                result = _advance(store, root, plan, guard)
            except github.Unavailable:
                if time.monotonic() >= deadline:
                    raise
                # The next pass reloads committed intent before any admission.
                result = dict(status="waiting", reason="Provider unavailable")
        remaining = deadline - time.monotonic()
        if result["status"] not in ("waiting", "reviewing") or remaining <= 0:
            return result
        time.sleep(min(15, remaining))
