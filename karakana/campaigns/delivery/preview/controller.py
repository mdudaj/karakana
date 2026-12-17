"""Execute two isolated capability trials using the M1 contract and M2 journal."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from ...manifest import digest
from ..recovery import Journal
from ..selection import context_report
from . import runner
from .catalog import CAPABILITIES, ROSTER

_MODULE_CODE = sys._getframe().f_code


# Existing integration, release and proposal consumers use the roster contract.
GUIDANCE, JOURNEYS = ROSTER.guidance, ROSTER.journeys


class PreviewJournal(Journal):
    managed_preview = True


def _plan(spec, strategy, candidate, verifier):
    run = uuid4().hex
    now = int(time.time())
    sections = [dict(id=name, revision=digest(text), project=spec.name, active=True, allowed=True,
                     tags=[tag], chars=len(text)) for name, (tag, text) in spec.guidance.items()]
    return {
        "version": 1, "owner": "preview-controller", "strategy": strategy,
        "target": dict(project=spec.name, outcome=run, head=candidate, base=verifier,
                       environment="capability-preview", policy=spec.policy, scope="capability", mode="preview"),
        "now": now, "valid_until": now + 300, "state": "active",
        "grants": ["preview"], "ready": ["inputs", "monitor", "recovery"],
        "review": "human", "checks": [], "repairs_left": 0,
        "tasks": [dict(id=name, repo=f"{run}-{name}", resources=[], depends_on=[], cost=1,
                       isolated=True, location="local") for name in ("full", "targeted")],
        "capacity": dict(slots=2, risk_limit=2, budget=6, shared_budget=6, busy=[]),
        "context": dict(required=["policy"], keywords=[spec.name], limit=500, sections=sections),
        "journeys": spec.journeys, "events": [],
    }


def _trial(journal, run, ticket, files, contexts, spec):
    name = ticket["key"].removeprefix("task.")
    attempt = ticket["attempt"]

    def check():
        status = journal.resume(run)
        active = any(row["attempt"] == attempt and row["phase"] == "started" for row in status["outstanding"])
        runner.require(active and not status["holds"], "Preview stopped. Check the grant, lease and inputs.")

    journal.begin(run, attempt)
    try:
        with TemporaryDirectory(prefix="karakana-preview-") as work:
            result = spec.observer.exercise(Path(work), files, contexts[name], check=check)
            expected = spec.journeys | dict.fromkeys(
                ("clean-start", "launch", "recovery", "persistence", "handoff", "denial"), True)
            runner.require(isinstance(result, dict) and result.keys() == expected.keys()
                           and all(type(result[k]) is type(v) and result[k] == v for k, v in expected.items()),
                           "Preview evidence incomplete or incorrect")
            check()
    except Exception as error:
        journal.fail_local_preview(run, attempt, "journey-failed")
        message = str(error) if isinstance(error, runner.PreviewError) else "Check the local runtime and inputs"
        raise runner.PreviewError(f"{spec.name} trial {name} failed for run {run}. {message}") from error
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


def run_preview(root, strategy="adaptive", learning=False, *, capability="roster"):
    spec = CAPABILITIES.get(capability)
    runner.require(spec is not None, "Choose a reviewed capability: roster or offline-handoff")
    runner.require(not learning or spec is ROSTER, "Learning drafts require roster Preview")
    files, candidate, verifier = spec.inputs(root.resolve())
    plan = _plan(spec, strategy, candidate, verifier)
    selection = context_report(plan["context"], spec.name)
    contexts = {"full": {k: v for k, (_, v) in spec.guidance.items()},
                "targeted": {k: spec.guidance[k][1] for k in selection["selected"]}}
    journal = PreviewJournal(root)
    status = journal.start(plan)
    run = status["run"]
    trials = {}
    parallelism = 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        while status["queue"]:
            tickets = [journal.claim(run, "local-preview", lease=120) for _ in status["queue"]]
            parallelism = max(parallelism, len(tickets))
            pending = [pool.submit(_trial, journal, run, t, files, contexts, spec) for t in tickets]
            for future in pending:
                name, result = future.result()
                trials[name] = result
            status = journal.resume(run)
    runner.require(trials.keys() == contexts.keys(), f"Preview held for run {run}. Inspect recovery resume.")
    runner.require(trials["full"] == trials["targeted"], "Context trials disagree")
    source = "verification/" + digest(trials)
    for key, value in trials["targeted"].items():
        proof = "journey." + key if key in spec.journeys else key
        status = journal.observe(run, dict(id=proof, key=proof, actor=spec.name + "-observer", role="check",
                                            binding=status["binding"], status="pass", value=value,
                                            until=plan["valid_until"], source=source))
    runner.require(status["ready_to_finish"] and status["notice"], f"Preview evidence incomplete for {run}")
    report = dict(run=run, capability=spec.name, candidate=candidate, verifier=verifier,
                  binding=status["binding"], recovery=spec.recovery, ready_to_finish=True, notice=status["notice"],
                  strategy=strategy, parallelism=parallelism, trials=trials, learning="off",
                  context={k: sum(map(len, v.values())) for k, v in contexts.items()})
    if learning:
        try:
            report["draft"] = _draft(journal.path.parent, report)
            report["learning"] = "draft"
        except OSError:
            report["learning"] = "unavailable"
    return report
