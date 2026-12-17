"""Execute two isolated capability trials using the M1 contract and M2 journal."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from ...manifest import digest
from ..recovery import Journal
from ..selection import context_report
from . import runner

# Fixture instructions are packaged data. Only these named sections may guide
# the client. Neither guidance nor optional learning supplies evidence.
GUIDANCE = {
    "policy": ("mandatory", "Use the isolated roster only. Never publish or deploy."),
    "import": ("roster", '{"invalid":"/invalid.csv","valid":"/corrected.csv"}'),
    "release": ("release", "Check deployment health and rollback authority before rollout."),
    "review": ("integration", "Match the current pull request head and target before integration."),
}
JOURNEYS = {"invalid": 0, "corrected": 11, "restart": 11, "retry": 11,
            "audit": 1, "lost_response": True, "conflict": True}


def _plan(strategy, candidate):
    run = uuid4().hex
    now = int(time.time())
    sections = [dict(id=name, revision=digest(text), project="roster", active=True, allowed=True,
                     tags=[tag], chars=len(text)) for name, (tag, text) in GUIDANCE.items()]
    return {
        "version": 1, "owner": "preview-controller", "strategy": strategy,
        "target": dict(project="roster", outcome=run, head=candidate, base=candidate,
                       environment="disposable", policy="roster-v1", scope="capability", mode="preview"),
        "now": now, "valid_until": now + 300, "state": "active",
        "grants": ["preview"], "ready": ["inputs", "monitor", "recovery"],
        "review": "human", "checks": [], "repairs_left": 0,
        "tasks": [dict(id=name, repo=f"{run}-{name}", resources=[], depends_on=[], cost=1,
                       isolated=True, location="local") for name in ("full", "targeted")],
        "capacity": dict(slots=2, risk_limit=2, budget=6, shared_budget=6, busy=[]),
        "context": dict(required=["policy"], keywords=["roster"], limit=500, sections=sections),
        "journeys": JOURNEYS, "events": [],
    }


def _trial(journal, run, ticket, files, contexts):
    name = ticket["key"].removeprefix("task.")
    attempt = ticket["attempt"]
    journal.begin(run, attempt)
    try:
        with TemporaryDirectory(prefix="karakana-preview-") as work:
            result = runner.exercise(Path(work), files, contexts[name])
    except Exception:
        journal.fail_local_preview(run, attempt, "journey-failed")
        raise
    journal.finish(run, attempt, "trial/" + digest(result))
    return name, result


def _draft(root, report):
    """An isolated proposal for inspection only. Never fed back into the evaluator."""
    path = root / ("draft-" + report["run"] + ".json")
    counts = report["context"]
    proposal = {
        "status": "draft", "project": "roster", "candidate": report["candidate"],
        "source": report["run"], "receipt": report["notice"], "observations": report["trials"],
        "context_chars": counts, "distinct_outcomes": 1,
        "proposal": "Retain required policy and retrieve import guidance for this roster fixture.",
        "limit": "One paired synthetic outcome. Measure additional independent tasks before promotion.",
    }
    with path.open("x", encoding="utf-8") as stream:
        json.dump(proposal, stream, indent=2, sort_keys=True)
    return path.name


def run_preview(root, strategy="adaptive", learning=False):
    files = runner.assets()
    candidate = runner.fingerprint(files)
    plan = _plan(strategy, candidate)
    selection = context_report(plan["context"], "roster")
    contexts = {"full": {k: v for k, (_, v) in GUIDANCE.items()},
                "targeted": {k: GUIDANCE[k][1] for k in selection["selected"]}}
    journal = Journal(root)
    status = journal.start(plan)
    run = status["run"]
    trials = {}
    parallelism = 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        while status["queue"]:
            tickets = [journal.claim(run, "local-preview", lease=120) for _ in status["queue"]]
            parallelism = max(parallelism, len(tickets))
            pending = [pool.submit(_trial, journal, run, t, files, contexts) for t in tickets]
            for future in pending:
                name, result = future.result()
                trials[name] = result
            status = journal.resume(run)
    runner.require(trials.keys() == contexts.keys(), f"Preview held for run {run}. Inspect recovery resume.")
    runner.require(trials["full"] == trials["targeted"], "Context trials disagree")
    source = "verification/" + digest(trials)
    for key, value in trials["targeted"].items():
        proof = "journey." + key if key in JOURNEYS else key
        status = journal.observe(run, dict(id=proof, key=proof, actor="roster-observer", role="check",
                                            binding=status["binding"], status="pass", value=value,
                                            until=plan["valid_until"], source=source))
    runner.require(status["ready_to_finish"] and status["notice"], f"Preview evidence incomplete for {run}")
    report = dict(run=run, candidate=candidate, ready_to_finish=True, notice=status["notice"],
                  strategy=strategy, parallelism=parallelism, trials=trials, learning="off",
                  context={k: sum(map(len, v.values())) for k, v in contexts.items()})
    if learning:
        try:
            report["draft"] = _draft(journal.path.parent, report)
            report["learning"] = "draft"
        except OSError:
            report["learning"] = "unavailable"
    return report
