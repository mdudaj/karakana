"""Closed diagnostic vocabulary. No payloads, exception strings or caller labels."""

PHASES = ("baseline", "upgrade", "restore", "retry", "runner")
FAULTS = ("wrong-groups", "viewer-leak", "wrong-receipt", "changed-row")
ROLES = ("coordinator", "reviewer", "viewer")
REQUESTS = ("page", "roster", "import", "deny", "replay", "conflict")
STEPS = (*REQUESTS, "stage", "launch", "database", "snapshot", "finish", "process")
FINDINGS = (
    "runtime", "timeout", "incomplete", "inputs changed", "build", "mutation", "staged artifact",
    "seed", "page status", "page version", "roster status", "viewer privacy", "malformed response",
    "coordinator roster", "reviewer roster", "viewer write", "reviewer write",
    "retry receipt", "conflict", "stored people", "audit history", "snapshot",
)


def valid(condition):
    if not condition:
        raise ValueError("Invalid or incomplete diagnostic evidence")


def validate(events):
    valid(type(events) is list and 1 <= len(events) <= 100)
    for item in events:
        valid(type(item) is dict and set(item) == {"phase", "step", "role", "http", "ms", "finding"})
        valid(item["phase"] in PHASES and item["step"] in STEPS)
        valid(item["finding"] is None or item["finding"] in FINDINGS)
        valid(type(item["ms"]) in (int, float) and 0 <= item["ms"] <= 120_000)
        valid(type(item["http"]) is int)
        if item["step"] in REQUESTS:
            valid(item["role"] in ROLES and (100 <= item["http"] <= 599 or
                                             (item["http"] == 0 and item["finding"] is not None)))
        else:
            valid(item["role"] is None and item["http"] == 0)
    return events


def _healthy_sequence():
    for phase in PHASES[:4]:
        if phase == "restore":
            yield phase, "snapshot", None, 0
        yield phase, "stage", None, 0
        yield phase, "launch", None, 0
        if phase == "baseline":
            yield phase, "import", "coordinator", 201
        yield phase, "database", None, 0
        for role in ROLES:
            yield phase, "page", role, 200
            yield phase, "roster", role, 200
        for role in ("viewer", "reviewer"):
            yield phase, "deny", role, 403
        yield phase, "replay", "coordinator", 200
        yield phase, "conflict", "coordinator", 409
        yield phase, "database", None, 0
        yield phase, "finish", None, 0
        if phase == "baseline":
            yield phase, "snapshot", None, 0


def full_journey(events):
    actual = [(e["phase"], e["step"], e["role"], e["http"]) for e in events]
    return actual == list(_healthy_sequence())


def guidance(failure):
    if not failure:
        return None
    finding = failure["finding"]
    if finding in ("malformed response", "page status", "page version", "roster status"):
        return "Inspect the HTTP status and response format for this role in the staged service."
    if finding in ("coordinator roster", "reviewer roster", "viewer privacy"):
        return "Compare the role response in roster_v2.py with the independent roster contract."
    if finding in ("stored people", "audit history", "snapshot"):
        return "Check the closed snapshot and database state before and after the version change."
    if failure["step"] in ("import", "deny", "replay", "conflict"):
        return "Inspect import permissions and idempotency handling in the staged service."
    if failure["phase"] == "runner":
        return "Check the development dependencies and rerun the roster upgrade check."
    return "Inspect staging and service startup for the affected phase."


def signature(events):
    for event in events:
        if event["finding"]:
            return {k: v for k, v in event.items() if k != "ms"}
    return None


def summarize(record):
    events = validate(record["events"])
    failed = signature(events)
    complete = [e["phase"] for e in events if e["step"] == "finish" and not e["finding"]]
    if not failed:
        valid(full_journey(events) and record["fault"] is None)
    requests = [e for e in events if e["step"] in REQUESTS]
    metrics = dict(requests=len(requests), launches=sum(e["step"] == "launch" for e in events),
                   failures=sum(bool(e["finding"]) for e in events),
                   denials=sum(e["step"] == "deny" and e["http"] == 403 for e in requests),
                   slowest_request_ms=max((e["ms"] for e in requests), default=0),
                   phase_ms={p: round(sum(e["ms"] for e in events if e["phase"] == p), 3)
                             for p in PHASES if any(e["phase"] == p for e in events)})
    return dict(status="failed" if failed else "passed", first_failure=failed, completed=complete,
                guidance=guidance(failed),
                metrics=metrics, **{k: v for k, v in record.items() if k != "events"})
