"""Pure, fixed-clock delivery projections. Reports are advisory, never grants."""

from ..manifest import packed
from .contract import binding, validate
from .selection import context_report, schedule, target_conflict


def _stages(plan):
    """Stage, action when evidence is absent, expected observations."""
    target = plan["target"]
    mode = target["mode"]
    journeys = {"journey." + name: value for name, value in plan["journeys"].items()}
    if mode == "explore":
        yield "research", "verify", dict.fromkeys(("sources", "decision", "alternatives", "limits"), True) | journeys
        return
    checks = ["clean-start", "launch", "recovery", "persistence"]
    if target["scope"] in ("capability", "system"):
        checks += ["handoff", "denial"]
    if target["scope"] == "system":
        checks += ["installation", "restore", "load"]
    yield "preview", "verify", dict.fromkeys(checks, True) | journeys
    if mode == "preview":
        return
    if "build" in target:
        yield "build", "verify", {"integrated-build": target["build"]}
    else:
        yield "publication", "publish", {"pr": True}
        yield "checks", "wait", {"ci." + check: True for check in plan["checks"]}
        if mode == "pull-request":
            return
        yield "review", "wait", {"review": True}
        yield "integration", "merge", {"merge": True}
        yield "combined", "verify", {"assembled": True}
    if mode == "release":
        yield "deployment", "release", {"deployed": True}
        yield "observation", "verify", {"health": True, "recovery-drill": True}


def _events(events):
    unique = {}
    for event in events:
        seq = event["seq"]
        if seq in unique and packed(unique[seq]) != packed(event):
            raise ValueError("Conflicting events with the same sequence")
        unique[seq] = event
    return [unique[n] for n in sorted(unique)]


def _proof(plan, expected, seal):
    evidence = {key: {"status": "missing", "expected": value} for key, value in expected.items()}
    for event in _events(plan["events"]):
        key = event["key"]
        if key not in expected:
            raise ValueError("Unexpected evidence key for this outcome")
        status = event["status"]
        if event["kind"] != "observed":
            # Hints may explain a gap but cannot replace an authoritative observation.
            if evidence[key]["status"] == "missing":
                evidence[key]["status"] = "unsupported"
            continue
        if event["binding"] != seal:
            if evidence[key]["status"] in ("missing", "unsupported"):
                evidence[key]["status"] = "stale"
            continue
        if status != "uncertain" and event["until"] <= plan["now"]:
            status = "expired"
        elif status == "pass":
            if type(event["value"]) != type(expected[key]) or event["value"] != expected[key]:
                status = "fail"
        evidence[key] = {"status": status, "seq": event["seq"], "source": event["source"],
                         "expected": expected[key], "observed": event["value"], "until": event["until"]}
    return evidence


def _inconsistent_receipts(proof):
    """Effect receipts must follow their prerequisites in the authoritative journal."""
    dependencies = {
        "merge": ["pr", "review", *(key for key in proof if key.startswith("ci."))],
        "assembled": ["merge"],
        "deployed": ["integrated-build"] if "integrated-build" in proof else ["assembled"],
        "health": ["deployed"],
    }
    for effect, required in dependencies.items():
        receipt = proof.get(effect)
        if not receipt or receipt["status"] != "pass":
            continue
        if any(proof[key]["status"] != "pass" or proof[key]["seq"] >= receipt["seq"]
               for key in required):
            return effect
    return None


def _holds(plan, context):
    """Separate common blockers from later publication, integration and rollout gates."""
    target = plan["target"]
    mode = target["mode"]
    ready = set(plan["ready"])
    grants = set(plan["grants"])
    holds = {}
    if plan["state"] != "active":
        holds["all"] = plan["state"]
    elif plan["now"] >= plan["valid_until"]:
        holds["all"] = "expired-grant"
    elif "inputs" not in ready or not context["ready"]:
        holds["all"] = "inputs" if "inputs" not in ready else "context"
    elif ("explore" if mode == "explore" else "preview") not in grants:
        holds["all"] = "local-grant"
    if mode in ("pull-request", "integrate", "release") and "build" not in target:
        if "publish" not in grants:
            holds["publication"] = "publish-grant"
        elif not plan["checks"] or "ci" not in ready or "review" not in ready:
            holds["publication"] = "check-or-review-configuration"
        if mode != "pull-request" and "merge" not in grants:
            holds["integration"] = "merge-grant"
    if mode == "release":
        if "release" not in grants:
            holds["deployment"] = "release-grant"
        elif "rollout" not in ready:
            holds["deployment"] = "rollout-plan"
    return holds


def _next(plan, result, stages):
    proof, holds = result["proof"], result["holds"]
    if "all" in holds:
        return "hold", [holds["all"]]
    if proof.get("health", {}).get("status") == "fail":
        return "stop-rollout", ["health"]
    inconsistent = _inconsistent_receipts(proof)
    if inconsistent:
        return "reconcile", [inconsistent]
    if result["selected"]:
        return "work", ["task." + name for name in result["selected"]]
    if result["deferred"]:
        reasons = result["deferred"].values()
        if "reconcile" in reasons:
            return "reconcile", ["task." + k for k, v in result["deferred"].items() if v == "reconcile"]
        return "wait" if any(v in ("running", "pending") for v in reasons) else "hold", [
            f"{k}:{v}" for k, v in sorted(result["deferred"].items())]
    uncertain = sorted(k for k, row in proof.items() if row["status"] == "uncertain")
    if uncertain:
        return "reconcile", uncertain
    for index, (stage, action, criteria) in enumerate(stages):
        if stage in holds:
            return "hold", [holds[stage]]
        gaps = sorted(k for k in criteria if proof[k]["status"] != "pass")
        if not gaps:
            continue
        states = {proof[k]["status"] for k in gaps}
        if stage == "observation" and "fail" in states:
            return "stop-rollout", gaps
        if stage in {"publication", "integration", "deployment"}:
            if any(proof[key]["status"] != "missing"
                   for _, _, later in stages[index + 1:]
                   for key in later):
                return "reconcile", gaps
            # A stale or ambiguous remote receipt is never a reason to repeat the write.
            if states != {"missing"}:
                return ("wait" if states == {"pending"} else "reconcile"), gaps
        if "fail" in states:
            return "repair", gaps
        if states == {"pending"}:
            return "wait", gaps
        return action, gaps
    return "complete", []


def evaluate(plan):
    """Evaluate a single outcome without consulting clock, disk, network or a model."""
    validate(plan)
    target = plan["target"]
    context = context_report(plan["context"], target["project"])
    mandatory = {name: context["selected"].get(name) for name in plan["context"]["required"]}
    seal = binding(plan, mandatory)
    stages = list(_stages(plan))
    expected = {"task." + task["id"]: True for task in plan["tasks"]}
    for _, _, criteria in stages:
        expected.update(criteria)
    if target["mode"] == "pull-request":
        expected["review"] = True
    proof = _proof(plan, expected, seal)
    # Only report the review verdict at the PR finish line. It gates integration.
    optional_review = proof.pop("review") if target["mode"] == "pull-request" else None
    holds = _holds(plan, context)
    stop = proof.get("health", {}).get("status") == "fail" or _inconsistent_receipts(proof)
    result = schedule(plan, proof, holds.get("all") or ("reconcile" if stop else None))
    if result["active_conflict"]:
        holds.setdefault("all", "active-conflict")
    result.update(version=1, target=dict(target), binding=seal, owner=plan["owner"],
                  now=plan["now"], valid_until=plan["valid_until"],
                  context=context, proof=proof, holds=holds, effects=[])
    action, wake = _next(plan, result, stages)
    if action == "repair" and not plan.get("repairs_left", 0):
        action, wake = "hold", ["repair-budget", *wake]
    if action in ("verify", "repair", "publish", "merge", "release"):
        conflict = target_conflict(plan, action)
        if not result["remaining_budget"]:
            action, wake = "hold", ["budget"]
        elif conflict:
            action, wake = "hold", [conflict]
    checkpoints = sorted({"monitor", "recovery", "cloud"} - set(plan["ready"]))
    if not any(t["location"] == "cloud" for t in plan["tasks"]) and "cloud" in checkpoints:
        checkpoints.remove("cloud")
    if any(t["location"] == "local" and t["id"] not in result["completed"] for t in plan["tasks"]):
        checkpoints.append("attended")
    if "merge" in proof and plan["review"] == "human" and proof["review"]["status"] != "pass":
        checkpoints.append("human-review")
    if any(v not in ("running", "pending", "capacity", "sequential")
           and not v.startswith(("dependency:", "conflict:")) for v in result["deferred"].values()):
        checkpoints.append("task-blocked")
    pending_cost = sum(t["cost"] for t in plan["tasks"]
                       if t["id"] not in result["completed"] and not t.get("active"))
    if pending_cost > min(plan["capacity"]["budget"], plan["capacity"]["shared_budget"]):
        checkpoints.append("insufficient-budget")
    if any(row["status"] == "uncertain" for row in proof.values()):
        checkpoints.append("reconciliation")
    result.update(next=action, wake_on=wake, checkpoints=checkpoints,
                  ready_to_start=action in ("work", "verify", "repair", "publish", "merge", "release"),
                  ready_unattended=not holds and not checkpoints and action not in
                  ("hold", "reconcile", "stop-rollout", "complete"),
                  ready_to_finish=action == "complete")
    if optional_review:
        result["proof"]["review"] = dict(optional_review, optional=True)
    return result


def replay(plan):
    """Reconstruct after redelivery in reverse transport order. Never dispatch an effect."""
    original = evaluate(plan)
    events = _events(plan["events"])
    restored = evaluate(dict(plan, events=list(reversed(events)) + events[:1]))
    if restored != original:
        raise ValueError("Replay diverged")
    return restored
