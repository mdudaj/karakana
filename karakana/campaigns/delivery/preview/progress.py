"""Durable evidence for managed local trials. The journal owns every transition."""

import json
import sys

from ...manifest import digest, packed
from ..journal import expire, log, operation_id
from ..recovery import Journal
from ..selection import _locks
from .catalog import CAPABILITIES, ROSTER
from .runner import require

_MODULE_CODE = sys._getframe().f_code


def valid_result(spec, result):
    expected = spec.journeys | dict.fromkeys(
        ("clean-start", "launch", "recovery", "persistence", "handoff", "denial"), True)
    return isinstance(result, dict) and packed(result) == packed(expected)


def _authorized_plan(db, run, state, binding, history):
    """Rebuild the admitted fixed plan, applying only recorded authority changes and spend."""
    from .controller import _plan

    saved, plan = state["preview"], state["plan"]
    target = plan["target"]
    if type(saved.get("admitted_at")) is not int or not history:
        return False
    expected = _plan(CAPABILITIES[target["project"]], plan["strategy"], target["head"], target["base"],
                     outcome=target["outcome"], admitted_at=saved["admitted_at"])
    seed = digest([expected, None, saved["learning"]])
    stored, = db.execute("SELECT seed FROM runs WHERE id=?", (run,)).fetchone()
    start = dict(seed=seed, target=expected["target"], owner=expected["owner"], reviewer=None,
                 binding=binding, prior_spend=state["prior_spend"])
    if seed != stored or history[0] != ("start", start):
        return False
    generation, width = 1, 0
    tasks = {task["id"]: task for task in expected["tasks"]}
    spent = set()
    for action, entry in history[1:]:
        if action == "start":
            return False
        if action == "dispatch":
            width = max(width, entry["width"])
        if action == "intent":
            if entry["operation"] in spent or expected["state"] != "active" or not expected["grants"]:
                return False
            spent.add(entry["operation"])
            expected["capacity"]["budget"] -= 1
        if action != "control":
            continue
        generation += 1
        change = entry["change"]
        if (entry["generation"] != generation or expected["state"] in ("revoked", "cancelled")
                or not set(change.get("grants", ())) <= set(expected["grants"])):
            return False
        for key in ("state", "grants", "ready"):
            if key in change:
                expected[key] = change[key]
        for name, reason in change.get("blocked", {}).items():
            if reason is None:
                tasks[name].pop("blocked", None)
            else:
                tasks[name]["blocked"] = reason
    # The journal supplies the clock. Events are independently matched below.
    expected.update(now=plan["now"], events=plan["events"])
    return (generation == state["generation"] and width == saved["width"] and not state["exhausted"]
            and state["bindings"] == [binding] and packed(expected) == packed(plan))


def _observations_match(db, run, plan, observations):
    rows = dict(db.execute("SELECT id, fingerprint FROM observations WHERE run=?", (run,)))
    events = [event for event in plan["events"] if not event["key"].startswith("task.")]
    if len(rows) != len(events) or len(events) != len(observations):
        return False
    for event, entry in zip(events, observations):
        key = event["key"]
        observation = {field: event[field] for field in ("key", "binding", "source", "until", "status", "value")}
        observation.update(id=key, actor=plan["target"]["project"] + "-observer", role="check")
        stamp = digest(observation)
        del observation["value"]
        if rows.get(key) != stamp or entry != dict(observation, seq=event["seq"], fingerprint=stamp):
            return False
    return True


def _intact_history(db, run, binding, state):
    """Refuse to reclaim any reservation if durable intent and live rows disagree."""
    plan, saved = state["plan"], state["preview"]
    history = [(action, json.loads(raw)) for action, raw in
               db.execute("SELECT action,detail FROM history WHERE run=? ORDER BY seq", (run,))]
    if not _authorized_plan(db, run, state, binding, history):
        return False
    tasks = {"task." + t["id"]: t for t in plan["tasks"]}
    phases, verified, completions, observations = {}, {}, [], []
    task_events = []
    attempts = {row["attempt"]: row for row in db.execute("SELECT * FROM attempts WHERE run=?", (run,))}
    for action, detail in history:
        if action == "observe":
            observations.append(detail)
        if action == "complete":
            completions.append(detail)
        if action not in ("claim", "expired", "intent", "unknown", "verified", "finish", "lookup", "failed"):
            continue
        attempt = detail.get("attempt")
        row = attempts.get(attempt)
        if not row:
            return False
        phase = phases.get(attempt)
        if action == "verified":
            if phase != "started" or attempt in verified:
                return False
            verified[attempt] = detail.get("result")
            continue
        if row["operation"] != detail.get("operation") or row["operation"] != operation_id(run, binding, row["name"]):
            return False
        if action == "claim" and phase is None and detail.get("key") == row["name"]:
            task = tasks[row["name"]]
            if (row["expires"] != detail["expires"] or row["worker"] != detail["worker"]
                    or row["cost"] != task["cost"] or row["locks"] != packed(sorted(_locks(task)))):
                return False
            phases[attempt] = "claimed"
        elif action == "expired" and phase == "claimed":
            phases[attempt] = "expired"
        elif action == "intent" and phase == "claimed" and detail.get("binding") == binding:
            phases[attempt] = "started"
        elif action == "unknown" and phase == "started":
            phases[attempt] = "unknown"
        elif action == "failed" and phase in ("started", "unknown"):
            if row["receipt"] != detail.get("reason"):
                return False
            phases[attempt] = "failed"
        elif (action, phase) in (("finish", "started"), ("lookup", "unknown")):
            if detail.get("resolution") != "confirmed" or detail.get("source") != row["receipt"]:
                return False
            phases[attempt] = "confirmed"
        else:
            return False
        if phases[attempt] in ("confirmed", "failed"):
            passed = phases[attempt] == "confirmed"
            task_events.append(dict(seq=len(task_events) + 1, key=row["name"], binding=binding,
                                    source=row["receipt"], until=plan["valid_until"], kind="observed",
                                    status="pass" if passed else "fail", value=passed))
    # Both trials settle before any verification. A lost failure must never
    # turn a terminal task into new work, even with no checkpoint to compare.
    actual = [event for event in plan["events"] if event["key"].startswith("task.")]
    if packed(task_events) != packed(actual):
        return False
    if not _observations_match(db, run, plan, observations):
        return False
    if phases != {key: row["phase"] for key, row in attempts.items()}:
        return False
    if verified != {item["attempt"]: digest(item["result"]) for item in saved["trials"].values()}:
        return False
    notice, = db.execute("SELECT notice FROM runs WHERE id=?", (run,)).fetchone()
    if notice is None:
        return not completions
    return notice == operation_id(run, binding, "complete") and completions == [dict(notice=notice, binding=binding)]


def consistent(db, run, state, status):
    try:
        return _consistent(db, run, state, status)
    except (KeyError, TypeError, ValueError, AttributeError):
        # Malformed history cannot authorize recovery.
        return False


def _consistent(db, run, state, status):
    """Check receipts in both directions, including when a generic reader asks for readiness."""
    plan, target = state["plan"], status["target"]
    spec = CAPABILITIES[target["project"]]
    saved = state.get("preview")
    if (not isinstance(saved, dict) or saved.get("version") != 1 or type(saved.get("learning")) is not bool
            or state.get("managed_preview") is not True or state["reviewer"] is not None
            or (saved["learning"] and spec is not ROSTER) or not isinstance(saved.get("trials"), dict)
            or saved.get("width") not in (0, 1, 2) or status["binding"] != state["bindings"][0]
            or run != digest([spec.name, target["outcome"]])[:24]
            or target["mode"] != "preview" or target["environment"] != "capability-preview"
            or plan["journeys"] != spec.journeys):
        return False
    trials = {}
    confirmed = set()
    for name, item in saved["trials"].items():
        if name not in ("full", "targeted") or not isinstance(item, dict) or not valid_result(spec, item.get("result")):
            return False
        key = "task." + name
        operation = operation_id(run, status["binding"], key)
        row = db.execute("SELECT * FROM attempts WHERE run=? AND attempt=? AND operation=? AND name=?",
                         (run, item.get("attempt"), operation, key)).fetchone()
        if not row or row["phase"] not in ("started", "unknown", "confirmed"):
            return False
        if row["phase"] == "confirmed":
            source = "trial/" + digest(item["result"])
            if row["receipt"] != source or status["proof"][key].get("source") != source:
                return False
            confirmed.add(name)
        trials[name] = item["result"]
    if not _intact_history(db, run, status["binding"], state):
        return False
    if not status["holds"] and confirmed != set(status["completed"]):
        return False
    source = "verification/" + digest(trials)
    return all(key.startswith("task.") or proof["status"] != "pass" or
               (len(confirmed) == 2 and proof["source"] == source) for key, proof in status["proof"].items())


def eligible(status):
    require(not status["holds"] and not status["checkpoints"],
            f"Preview stopped for {status['run']}. Inspect recovery resume for holds and authority.")


class PreviewJournal(Journal):
    managed_preview = True

    def _worker_state(self, db, run, now):
        # Check within the transaction that will claim, dispatch, settle or observe.
        state = self._owned_state(db, run, now)
        eligible(self._record(db, run, state))
        return state

    def progress(self, run, *, reclaim=False, width=0):
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._owned_state(db, run, now)
            status = self._record(db, run, state)
            eligible(status)
            saved = state["preview"]
            if reclaim:
                # Only the exclusive controller may conclude that no worker owns a claim.
                for row in status["outstanding"]:
                    if row["phase"] == "claimed":
                        db.execute("UPDATE attempts SET phase='expired' WHERE attempt=?", (row["attempt"],))
                        log(db, run, now, "expired", attempt=row["attempt"], operation=row["operation"],
                            reason="controller-replaced")
                status = self._record(db, run, state)
            if width > saved["width"]:
                saved["width"] = width
                log(db, run, now, "dispatch", width=width)
                self._record(db, run, state)
            return status, state["plan"], saved

    def checkpoint(self, run, attempt, result):
        """Commit only after the independent observer returned and its fixture stopped."""
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._owned_state(db, run, now)
            status = self._record(db, run, state)
            eligible(status)
            row = next((item for item in status["outstanding"] if item["attempt"] == attempt), None)
            require(row and row["phase"] == "started", "Preview worker lost its lease")
            name = row["name"].removeprefix("task.")
            saved = state["preview"]["trials"]
            require(name not in saved, "Duplicate Preview checkpoint")
            saved[name] = dict(attempt=attempt, result=result)
            log(db, run, now, "verified", attempt=attempt, result=digest(result))
            eligible(self._record(db, run, state))

    def recover(self, run):
        status, plan, saved = self.progress(run, reclaim=True)
        for row in status["outstanding"]:
            item = saved["trials"].get(row["name"].removeprefix("task."))
            require(item, f"Uncertain trial for {run}. Inspect recovery resume. No work was replayed.")
            source = "trial/" + digest(item["result"])
            if row["phase"] == "unknown":
                self.reconcile(run, row["attempt"], "confirmed", source)
            else:
                self.finish(run, row["attempt"], source)
        return self.progress(run)
