"""Event-driven M2 controller for trusted local snapshots. No dispatch adapters."""

from copy import deepcopy
import json
from time import monotonic, sleep
from uuid import uuid4

from karakana.traces.schemas import redact_value

from ..manifest import digest, packed
from .contract import SOURCE, _fields, _name, _number, _require
from .journal import Storage, expire, load, log, operation_id, protect, save
from .readiness import evaluate
from .selection import _locks


_EFFECTS = {"publish": "pr", "merge": "merge", "release": "deployed"}


def _task(plan, key):
    return next((t for t in plan["tasks"] if key == "task." + t["id"]), None)


def _resources(plan, key):
    task = _task(plan, key)
    if task:
        return _locks(task), task["cost"]
    locks = {lock for item in plan["tasks"] for lock in _locks(item)}
    if key == "merge":
        locks.add("shared:integration")
    return locks, 1


def _spent(db):
    # Admission supplies a current balance. Every later committed intent spends
    # against all groups sharing the host, even after its reservation is released.
    return db.execute("SELECT COALESCE(SUM(cost),0) FROM attempts "
                      "WHERE phase NOT IN ('claimed','expired')").fetchone()[0]


def _project(db, run, state, *, exclude=None):
    """Overlay reservations on the M1 inputs without changing the evidence binding."""
    plan = deepcopy(state["plan"])
    cap = plan["capacity"]
    cap["shared_budget"] = max(0, cap["shared_budget"] - (_spent(db) - state["prior_spend"]))
    local, other_locks = [], set()
    for row in db.execute("SELECT * FROM attempts WHERE phase IN ('claimed','started','unknown')"):
        if row["attempt"] == exclude:
            continue
        if row["run"] == run:
            local.append(row)
            task = _task(plan, row["name"])
            if task:
                task["active"] = True
            if row["phase"] == "claimed":
                cap["budget"] = max(0, cap["budget"] - row["cost"])
        else:
            other_locks.update(json.loads(row["locks"]))
            cap["slots"] = max(0, cap["slots"] - 1)
        if row["phase"] == "claimed":
            cap["shared_budget"] = max(0, cap["shared_budget"] - row["cost"])
    for task in plan["tasks"]:
        if "task." + task["id"] in state["exhausted"]:
            task["blocked"] = "retry-limit"
        elif _locks(task) & other_locks:
            task["blocked"] = "reserved"

    report = evaluate(plan)
    queue = []
    if report["next"] == "work":
        queue = ["task." + name for name in report["selected"]]
    elif report["next"] in _EFFECTS:
        key = _EFFECTS[report["next"]]
        if key in state["exhausted"] or _resources(plan, key)[0] & other_locks:
            report.update(next="hold", ready_to_start=False, ready_unattended=False,
                          wake_on=["retry-limit" if key in state["exhausted"] else "reserved"])
        else:
            queue = [key]

    unknown = sorted(row["operation"] for row in local if row["phase"] == "unknown")
    if local and not queue and "all" not in report["holds"] and report["next"] != "stop-rollout":
        report.update(next="reconcile" if unknown else "wait", ready_to_start=False,
                      ready_to_finish=False, wake_on=unknown or sorted(r["name"] for r in local))
    if unknown:
        report["ready_unattended"] = False
    if any(not _task(plan, row["name"]) for row in local):
        # A target operation owns this run until it is settled.
        queue = []
        if "all" not in report["holds"] and report["next"] != "stop-rollout":
            report.update(next="reconcile" if unknown else "wait", ready_to_start=False,
                          ready_to_finish=False, selected=[], wake_on=unknown or [local[0]["name"]])
    report.update(run=run, queue=queue, reconcile=unknown, state=plan["state"],
                  generation=state["generation"], reviewer=state["reviewer"],
                  outstanding=[{k: row[k] for k in ("name", "operation", "attempt", "phase", "expires")}
                               for row in sorted(local, key=lambda item: item["name"])])
    return report


def _advance(db, run, state, *, root=None):
    now = state["plan"]["now"]
    report = _project(db, run, state)
    if state.get("managed_preview") or report["target"]["environment"] == "capability-preview":
        from .preview.catalog import current
        from .preview.progress import consistent
        if root is None or not current(report["target"], root):
            report["holds"]["all"] = "preview-inputs-changed"
        elif not consistent(db, run, state, report):
            report["holds"]["all"] = "preview-evidence-changed"
        if report["holds"].get("all") in ("preview-inputs-changed", "preview-evidence-changed"):
            report.update(next="hold", queue=[], selected=[], ready_to_start=False,
                          ready_unattended=False, ready_to_finish=False, wake_on=["repeat-preview"])
        # Only the built-in local executor supplies attendance for these tasks.
        report["checkpoints"] = [v for v in report["checkpoints"] if v != "attended"]
        if not report["holds"] and report["checkpoints"]:
            report["holds"]["all"] = "preview-checkpoints"
            report.update(next="hold", queue=[], selected=[], ready_to_start=False,
                          ready_to_finish=False, wake_on=report["checkpoints"])
        report["ready_unattended"] = bool(not report["holds"] and not report["reconcile"]
                                           and report["next"] in ("work", "verify"))
    if state.get("publication") and not report["holds"] and not {"monitor", "recovery"} <= set(state["plan"]["ready"]):
        report["holds"]["all"] = "publication-checkpoints"
        report.update(next="hold", queue=[], selected=[], ready_to_start=False, ready_unattended=False,
                      ready_to_finish=False, wake_on=report["checkpoints"])
    notice = db.execute("SELECT notice FROM runs WHERE id=?", (run,)).fetchone()[0]
    if report["ready_to_finish"] and not notice:
        notice = operation_id(run, report["binding"], "complete")
        db.execute("UPDATE runs SET notice=? WHERE id=?", (notice, run))
        log(db, run, now, "complete", notice=notice, binding=report["binding"])
    report["notice"] = notice if report["ready_to_finish"] else None
    transition = {k: report[k] for k in ("binding", "next", "queue", "wake_on", "reconcile")}
    if state.get("transition") != transition:
        state["transition"] = transition
        log(db, run, now, "decision", **transition)
    save(db, run, now, state)
    return report


def _append(plan, key, source, *, value=True, status="pass", until=None):
    seq = 1 + max((e["seq"] for e in plan["events"]), default=0)
    event = {"seq": seq, "key": key, "binding": evaluate(plan)["binding"], "source": source,
             "until": plan["valid_until"] if until is None else until,
             "kind": "observed", "status": status, "value": value}
    plan["events"].append(event)
    evaluate(plan)  # Validate the new observation before committing it.
    return event


def _require_nonworker(db, run, actor):
    _require(not db.execute("SELECT 1 FROM attempts WHERE run=? AND worker=? COLLATE NOCASE",
                            (run, actor)).fetchone(), "Workers cannot review their own run")


def _require_nonreviewer(state, worker):
    reviewers = [state["reviewer"], *state.get("review_actors", []),
                 *state.get("independent", {}).get("attempts", [])]
    _require(worker.casefold() not in {r.casefold() for r in reviewers if r}, "Reviewer cannot be a worker")


def _attempt(db, run, attempt):
    row = db.execute("SELECT * FROM attempts WHERE run=? AND attempt=?", (run, attempt)).fetchone()
    _require(row is not None, "Unknown attempt")
    return row


class Journal(Storage):
    managed_preview = False
    publication = False

    def _record(self, db, run, state):
        return _advance(db, run, state, root=self.path.parents[2])

    def _worker_state(self, db, run, now):
        return self._owned_state(db, run, now)

    def _owned_state(self, db, run, now):
        state = load(db, run, now)
        _require(bool(state.get("publication")) == self.publication, "Use the original publication controller")
        _require(state.get("managed_preview", False) == self.managed_preview
                 and (state["plan"]["target"]["environment"] == "capability-preview") == self.managed_preview,
                 "Only the built-in Preview controller may supply these receipts")
        return state

    def start(self, snapshot, *, reviewer=None, learning=False):
        plan = deepcopy(snapshot)
        seal = evaluate(plan)["binding"]
        if reviewer is not None:
            _name(reviewer)
            _require(plan["review"] == "automated", "Human review cannot be delegated")
        _require(not any(task.get("active") for task in plan["tasks"]), "Cannot import live claims")
        target = plan["target"]
        _require((target["environment"] == "capability-preview") == self.managed_preview,
                 "Use delivery preview for a managed capability")
        run = digest([target["project"], target["outcome"]])[:24]
        plan["context"]["sections"] = [s for s in plan["context"]["sections"]
                                        if s["allowed"] and s["project"] == target["project"]]
        _require(all(e["binding"] == seal for e in plan["events"]), "Import only current observations")
        _require(not any(e["key"] == "review" for e in plan["events"]),
                 "Supply the review through observe with independent reviewer provenance")
        _require(redact_value(plan) == plan, "Remove secret-like fields before journaling")
        _require(not learning or self.managed_preview, "Learning requires managed Preview")
        seed = digest([plan, reviewer, learning] if self.managed_preview else [plan, reviewer])
        with self.transaction(create=True) as (db, now):
            expire(db, now)
            existing = db.execute("SELECT seed FROM runs WHERE id=?", (run,)).fetchone()
            if existing:
                _require(existing["seed"] == seed, "Already started with different inputs. Resume this outcome.")
                state = load(db, run, now)
                _require(bool(state.get("publication")) == self.publication,
                         "Use the original journal controller. Inspect earlier PRs before migrating.")
            else:
                admitted_at = plan["now"]
                plan["now"] = now
                state = {"plan": plan, "reviewer": reviewer, "generation": 1, "managed_preview": self.managed_preview,
                         "prior_spend": _spent(db), "bindings": [seal], "exhausted": []}
                if self.publication:
                    protect(db, run)
                    state["publication"] = True
                metadata = {}
                if self.managed_preview:
                    state["preview"] = dict(version=1, learning=learning, trials={}, width=0,
                                            admitted_at=admitted_at)
                    metadata = dict(prior_spend=state["prior_spend"])
                db.execute("INSERT INTO runs(id,seed,state,last_tick) VALUES(?,?,?,?)",
                           (run, seed, packed(state), now))
                log(db, run, now, "start", target=target, seed=seed, owner=plan["owner"],
                    binding=evaluate(plan)["binding"], reviewer=reviewer, **metadata)
            return self._record(db, run, state)

    def resume(self, run):
        with self.transaction() as (db, now):
            expire(db, now)
            return self._record(db, run, load(db, run, now))

    def wait(self, run, seconds=30):
        """Sleep outside the write transaction. Re-evaluate on expiry or external input."""
        _require(type(seconds) is int and 1 <= seconds <= 3600, "Wait must be 1 to 3600 seconds")
        deadline = monotonic() + seconds
        report = self.resume(run)
        initial = {key: value for key, value in report.items() if key != "now"}
        while (report["next"] in ("wait", "hold") and not report["reconcile"]
               and report["state"] not in ("revoked", "cancelled")):
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            sleep(min(remaining, 0.5))
            report = self.resume(run)
            if any(report[key] != value for key, value in initial.items()):
                break
        return report

    def observe(self, run, observation):
        """Trusted intake for external checks. Worker receipts use finish or reconcile."""
        _fields(observation, "id binding key status source until value actor role", "note_ref reason")
        _require(redact_value(observation) == observation, "Remove secret-like values before journaling")
        for key in ("id", "actor", "note_ref", "reason"):
            if key in observation:
                _name(observation[key])
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._worker_state(db, run, now)
            plan = state["plan"]
            fingerprint = digest(observation)
            previous = db.execute("SELECT fingerprint FROM observations WHERE run=? AND id=?",
                                  (run, observation["id"])).fetchone()
            if previous:
                _require(previous["fingerprint"] == fingerprint, "Conflicting observation ID")
                return self._record(db, run, state)
            key = observation["key"]
            _require(isinstance(key, str) and not key.startswith("task.") and key not in _EFFECTS.values(),
                     "Use an owned attempt for task and remote receipts")
            _require(observation["binding"] == evaluate(plan)["binding"], "Stale observation binding")
            actor = observation["actor"]
            role = "check"
            if key == "review":
                role = "human" if plan["review"] == "human" else "check"
                if state["reviewer"]:
                    role = "technical"
                    _require(actor == state["reviewer"], "Wrong delegated reviewer")
                _require_nonworker(db, run, actor)
                actors = state.setdefault("review_actors", [])
                if actor not in actors:
                    actors.append(actor)
            _require(observation["role"] == role, "Wrong observation role")
            _number(observation["until"], "expiry")
            _require(observation["until"] > now, "Expired observation")
            event = _append(plan, key, observation["source"], status=observation["status"],
                            until=observation["until"], value=observation["value"])
            db.execute("INSERT INTO observations VALUES(?,?,?)", (run, observation["id"], fingerprint))
            log(db, run, now, "observe", seq=event["seq"], fingerprint=fingerprint,
                **{k: v for k, v in observation.items() if k != "value"})
            return self._record(db, run, state)

    def claim(self, run, worker, *, lease=60):
        _name(worker)
        _require(type(lease) is int and 1 <= lease <= 3600, "Lease must be 1 to 3600 seconds")
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._worker_state(db, run, now)
            plan = state["plan"]
            _require_nonreviewer(state, worker)
            report = _project(db, run, state)
            _require(report["queue"], "No eligible operation. Resume to inspect current holds.")
            key = report["queue"][0]
            locks, cost = _resources(plan, key)
            operation = operation_id(run, report["binding"], key)
            expires = min(now + lease, plan["valid_until"])
            attempt = uuid4().hex
            db.execute("INSERT INTO attempts VALUES(?,?,?,?,?,'claimed',?,?,?,NULL)",
                       (attempt, run, operation, key, worker, expires, packed(sorted(locks)), cost))
            ticket = dict(operation=operation, attempt=attempt, key=key, worker=worker, expires=expires)
            log(db, run, now, "claim", **ticket)
            self._record(db, run, state)
            return ticket

    def begin(self, run, attempt):
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._worker_state(db, run, now)
            plan = state["plan"]
            row = _attempt(db, run, attempt)
            _require(row["phase"] == "claimed", "Stale or already started attempt")
            _require_nonreviewer(state, row["worker"])
            report = _project(db, run, state, exclude=attempt)
            _require(row["name"] in report["queue"] and
                     operation_id(run, report["binding"], row["name"]) == row["operation"],
                     "No longer eligible. Recheck authority, evidence and resources.")
            plan["capacity"]["budget"] -= row["cost"]
            db.execute("UPDATE attempts SET phase='started' WHERE attempt=?", (attempt,))
            log(db, run, now, "intent", attempt=attempt, operation=row["operation"],
                binding=report["binding"], worker=row["worker"])
            return self._record(db, run, state)


    def fail_local_preview(self, run, attempt, reason):
        """Close a failed, fully stopped local test. Never release an uncertain remote effect."""
        _name(reason)
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._owned_state(db, run, now)
            plan = state["plan"]
            row = _attempt(db, run, attempt)
            task = _task(plan, row["name"])
            stopped = row["phase"] == "started" or (self.managed_preview and row["phase"] == "unknown")
            _require(stopped and plan["target"]["mode"] == "preview"
                     and task and task["location"] == "local", "Expected a current local preview attempt")
            _append(plan, row["name"], reason, status="fail", value=False)
            db.execute("UPDATE attempts SET phase='failed',receipt=? WHERE attempt=?", (reason, attempt))
            log(db, run, now, "failed", attempt=attempt, operation=row["operation"], reason=reason)
            return self._record(db, run, state)

    def finish(self, run, attempt, source):
        return self._settle(run, attempt, "confirmed", source, lookup=False)

    def reconcile(self, run, attempt, resolution, source):
        return self._settle(run, attempt, resolution, source, lookup=True)

    def _settle(self, run, attempt, resolution, source, *, lookup):
        _require(resolution in ("confirmed", "absent", "unknown"), "Invalid lookup result")
        _name(source, SOURCE)
        _require(redact_value(source) == source, "Use a sanitized receipt reference")
        with self.transaction() as (db, now):
            expire(db, now)
            state = self._worker_state(db, run, now)
            plan = state["plan"]
            row = _attempt(db, run, attempt)
            if row["phase"] == resolution and row["receipt"] == source:
                return self._record(db, run, state)
            if lookup:
                _require(row["phase"] == "unknown", "Only an uncertain attempt needs a lookup")
            else:
                _require(row["phase"] == "started", "Attempt expired or already settled")
                _require(plan["state"] == "active" and now < plan["valid_until"],
                         "Authority changed. Reconcile instead.")
            if resolution == "confirmed":
                _append(plan, row["name"], source)
            elif resolution == "absent":
                if plan.get("repairs_left", 0):
                    plan["repairs_left"] -= 1
                else:
                    state["exhausted"].append(row["name"])
            db.execute("UPDATE attempts SET phase=?,receipt=? WHERE attempt=?",
                       (resolution, source, attempt))
            log(db, run, now, "lookup" if lookup else "finish", attempt=attempt,
                operation=row["operation"], resolution=resolution, source=source)
            return self._record(db, run, state)

    def control(self, run, generation, change):
        """Only the local controller may update gates. No expansion of granted actions."""
        _number(generation, "generation")
        _fields(change, "reason", "state blocked grants ready head base policy")
        _name(change["reason"])
        with self.transaction() as (db, now):
            expire(db, now)
            state = load(db, run, now)
            plan = state["plan"]
            _require(state["generation"] == generation, "Stale control generation")
            _require(plan["state"] not in ("cancelled", "revoked"), "Terminal stop")
            if "grants" in change:
                _require(isinstance(change["grants"], list)
                         and all(g in plan["grants"] for g in change["grants"]), "Cannot widen grants")
            blocked = change.get("blocked", {})
            _require(isinstance(blocked, dict), "Expected task blockers")
            for name, reason in blocked.items():
                task = _task(plan, "task." + name)
                _require(task is not None, "Unknown task")
                if reason is None:
                    task.pop("blocked", None)
                else:
                    _name(reason)
                    task["blocked"] = reason
            for key in ("state", "grants", "ready"):
                if key in change:
                    plan[key] = change[key]
            revisions = {k: change[k] for k in ("head", "base", "policy") if k in change}
            if revisions:
                _require(not state.get("managed_preview"), "Repeat Preview to change its inputs")
                _require(not db.execute("SELECT 1 FROM attempts WHERE run=? AND phase IN ('started','unknown')",
                                        (run,)).fetchone(), "Reconcile outstanding effects before rebinding")
                _require(not any(e["key"] in _EFFECTS.values() for e in plan["events"]),
                         "A published candidate needs a new outcome and target reconciliation")
                plan["target"].update(revisions)
                seal = evaluate(plan)["binding"]
                _require(seal not in state["bindings"], "Use a fresh binding to prevent stale approval reuse")
                state["bindings"].append(seal)
            # A task-only change fences that path. Never interrupt independent work.
            affected = set(blocked)
            while True:
                children = {t["id"] for t in plan["tasks"] if affected.intersection(t["depends_on"])}
                if children <= affected:
                    break
                affected.update(children)
            global_change = bool(change.keys() - {"blocked", "reason"})
            active = db.execute("SELECT * FROM attempts WHERE run=? AND phase IN ('claimed','started')",
                                (run,)).fetchall()
            for row in active:
                task = _task(plan, row["name"])
                if not global_change and task and task["id"] not in affected:
                    continue
                phase = "expired" if row["phase"] == "claimed" else "unknown"
                db.execute("UPDATE attempts SET phase=? WHERE attempt=?", (phase, row["attempt"]))
                log(db, run, now, phase, attempt=row["attempt"], operation=row["operation"],
                    reason=change["reason"])
            state["generation"] += 1
            log(db, run, now, "control", generation=state["generation"], change=change)
            return self._record(db, run, state)
