"""Execute two isolated capability trials using the M1 contract and M2 journal."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from ...manifest import digest
from ..selection import context_report
from . import runner
from .catalog import CAPABILITIES, ROSTER
from .progress import PreviewJournal, eligible, valid_result

_MODULE_CODE = sys._getframe().f_code


# Existing integration, release and proposal consumers use the roster contract.
GUIDANCE, JOURNEYS = ROSTER.guidance, ROSTER.journeys


class WorkerInterrupted(runner.PreviewError):
    """Lost a worker process before receiving its result."""


def _plan(spec, strategy, candidate, verifier, *, outcome=None, admitted_at=None):
    run = uuid4().hex if outcome is None else outcome
    now = int(time.time()) if admitted_at is None else admitted_at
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
        runner.require(active and not status["holds"] and not status["checkpoints"], "Preview stopped. Check the grant, lease and inputs.")

    eligible(journal.begin(run, attempt))
    try:
        with TemporaryDirectory(prefix="karakana-preview-") as work:
            result = spec.observer.exercise(Path(work), files, contexts[name], check=check)
            runner.require(valid_result(spec, result), "Preview evidence incomplete or incorrect")
            check()
    except Exception as error:
        journal.fail_local_preview(run, attempt, "journey-failed")
        message = str(error) if isinstance(error, runner.PreviewError) else "Check the local runtime and inputs"
        raise runner.PreviewError(f"{spec.name} trial {name} failed for run {run}. {message}") from error
    journal.checkpoint(run, attempt, result)
    journal.finish(run, attempt, "trial/" + digest(result))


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
    content = json.dumps(proposal, indent=2, sort_keys=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(content)
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.read_bytes() != content.encode():
            raise
    return path.name


def admit(root, strategy, learning, capability):
    spec = CAPABILITIES.get(capability)
    runner.require(spec is not None, "Choose a reviewed capability: roster or offline-handoff")
    runner.require(not learning or spec is ROSTER, "Learning drafts require roster Preview")
    _, candidate, verifier = spec.inputs(root.resolve())
    plan = _plan(spec, strategy, candidate, verifier)
    return PreviewJournal(root).start(plan, learning=learning)["run"]


def _inputs(root, plan):
    spec = CAPABILITIES[plan["target"]["project"]]
    files, candidate, verifier = spec.inputs(root.resolve())
    runner.require((candidate, verifier) == (plan["target"]["head"], plan["target"]["base"]),
                   "Preview inputs changed")
    selection = context_report(plan["context"], spec.name)
    contexts = {"full": {k: v for k, (_, v) in spec.guidance.items()},
                "targeted": {k: spec.guidance[k][1] for k in selection["selected"]}}
    return files, contexts, spec


def worker(root, run, attempt):
    journal = PreviewJournal(root)
    status, plan, _ = journal.progress(run)
    row = next((t for t in status["outstanding"] if t["attempt"] == attempt), None)
    runner.require(row and row["phase"] == "claimed", "No current Preview claim")
    _trial(journal, run, dict(key=row["name"], attempt=attempt), *_inputs(root, plan))


def drive(root, run, dispatch):
    """The caller owns the run fence. Results always come from committed checkpoints."""
    journal = PreviewJournal(root)
    status, plan, saved = journal.recover(run)
    _, contexts, spec = _inputs(root, plan)
    with ThreadPoolExecutor(max_workers=2) as pool:
        while status["queue"]:
            tickets = [journal.claim(run, "local-preview", lease=120) for _ in status["queue"]]
            journal.progress(run, width=len(tickets))
            pending = [pool.submit(dispatch, ticket["attempt"]) for ticket in tickets]
            failures = [exc for future in pending if (exc := future.exception())]
            if failures:
                if all(isinstance(exc, WorkerInterrupted) for exc in failures):
                    raise failures[0]
                raise runner.PreviewError(" ".join(map(str, failures)))
            status, plan, saved = journal.progress(run)
    trials = {name: item["result"] for name, item in saved["trials"].items()}
    runner.require(status["next"] in ("verify", "complete"), f"Preview held for run {run}. Inspect recovery resume.")
    runner.require(trials.keys() == contexts.keys(), f"Preview held for run {run}. Inspect recovery resume.")
    runner.require(trials["full"] == trials["targeted"], "Context trials disagree")
    source = "verification/" + digest(trials)
    for key, value in trials["targeted"].items():
        proof = "journey." + key if key in spec.journeys else key
        status = journal.observe(run, dict(id=proof, key=proof, actor=spec.name + "-observer", role="check",
                                            binding=status["binding"], status="pass", value=value,
                                            until=plan["valid_until"], source=source))
        eligible(status)
    runner.require(status["ready_to_finish"] and status["notice"], f"Preview evidence incomplete for {run}")
    report = dict(run=run, capability=spec.name, candidate=plan["target"]["head"], verifier=plan["target"]["base"],
                  binding=status["binding"], recovery=spec.recovery, ready_to_finish=True, notice=status["notice"],
                  strategy=plan["strategy"], parallelism=saved["width"], trials=trials, learning="off",
                  context={k: sum(map(len, v.values())) for k, v in contexts.items()})
    if saved["learning"]:
        try:
            report["draft"] = _draft(journal.path.parent, report)
            report["learning"] = "draft"
        except OSError:
            report["learning"] = "unavailable"
    return report


def run_preview(root, strategy="adaptive", learning=False, *, capability="roster"):
    """In-process entry point for library users with their own process lifecycle."""
    from .supervisor import fence

    run = admit(root, strategy, learning, capability)
    with fence(root, run):
        return drive(root, run, lambda attempt: worker(root, run, attempt))
