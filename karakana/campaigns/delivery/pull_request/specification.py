"""Derive the roster publication snapshot from paired Preview observations."""

from ...manifest import digest
from ..preview.controller import JOURNEYS
from ..readiness import evaluate
from .controller import inspect


def prepare(destination, head, base, trial, now, *, valid_until=None):
    """Only the roster verifier supplies observations. The publication grant still needs CLI opt-in."""
    project = "karakana"
    evidence = "preview/" + trial["run"]
    plan = {
        "version": 1, "owner": "roster-controller", "strategy": trial["strategy"],
        "target": dict(project=project, outcome="roster-" + trial["run"], head=head, base=base,
                       environment="disposable", policy=digest(destination), scope="capability", mode="pull-request"),
        "now": now, "valid_until": now + 3600 if valid_until is None else min(now + 3600, valid_until), "state": "active",
        "grants": ["preview", "publish"], "ready": ["inputs", "monitor", "recovery", "ci", "review"],
        "review": "automated" if "workers" in destination else "human", "checks": ["skill-eval", "pr-review"],
        "tasks": [dict(id="roster", repo=project, resources=[], depends_on=[], cost=1,
                       isolated=True, location="local")],
        "capacity": dict(slots=1, risk_limit=1, budget=2, shared_budget=2, busy=[]),
        "context": dict(required=["policy"], keywords=[], limit=100, sections=[
            dict(id="policy", project=project, revision=trial["candidate"], active=True, allowed=True,
                 tags=[], chars=64)]),
        "journeys": JOURNEYS, "events": [],
    }
    seal = evaluate(plan)["binding"]
    if not trial["ready_to_finish"] or not trial["notice"] or trial["trials"]["full"] != trial["trials"]["targeted"]:
        raise ValueError("Incomplete or divergent Preview")
    results = {"task.roster": True} | trial["trials"]["targeted"]
    for seq, (key, value) in enumerate(results.items(), 1):
        plan["events"].append(dict(seq=seq, key="journey." + key if key in JOURNEYS else key,
                                   kind="observed", status="pass", binding=seal, value=value,
                                   until=plan["valid_until"], source=evidence))
    spec = dict(destination=destination, snapshot=plan)
    inspect(spec, now)
    return spec
