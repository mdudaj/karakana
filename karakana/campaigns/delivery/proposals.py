"""Review-only roster proposals. No writes to product branches or active guidance."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

import typer

from karakana.improvement.schemas import EvidenceRef, ImprovementProposal, ProposedChange
from karakana.improvement.summary import render_proposal_markdown

from ..manifest import digest
from .contract import _name, _require
from .inputs import load_input
from .journal import load, log, operation_id
from .preview import runner
from .preview.controller import GUIDANCE, JOURNEYS
from .readiness import evaluate
from .recovery import Journal
from .selection import context_report


app = typer.Typer(help="Review isolated roster proposals. Nothing is promoted.", no_args_is_help=True)


def _evidence(journal, db, now, run):
    _name(run, re.compile("[a-f0-9]{24}"))
    plan = load(db, run, now)["plan"]
    target = plan["target"]
    _require(target["project"] == "roster" and target["mode"] == "preview"
             and target["head"] == runner.fingerprint(runner.assets())
             and target["policy"] == "roster-v1" and plan["state"] == "active"
             and plan["journeys"] == JOURNEYS, "Expected a current roster Preview candidate")
    completion = db.execute("SELECT tick FROM history WHERE run=? AND action='complete'", (run,)).fetchone()
    _require(completion, "Preview never completed")
    # Historical evidence only. This never renews the original grant.
    report = evaluate(dict(plan, now=completion["tick"]))
    receipt = operation_id(run, report["binding"], "complete")
    attempts = db.execute("SELECT name,receipt FROM attempts WHERE run=? AND phase='confirmed' "
                          "AND worker='local-preview'", (run,)).fetchall()
    _require({r["name"] for r in attempts} == {"task.full", "task.targeted"}, "Missing paired attempts")
    path = journal.path.parent / f"draft-{run}.json"
    _require(not path.is_symlink(), "Use the original draft")
    draft = load_input(path)
    _require(report["ready_to_finish"] and draft["source"] == run and draft["receipt"] == receipt
             and draft["project"] == "roster" and draft["candidate"] == target["head"],
             "Draft does not match verified outcome")
    trials = draft["observations"]
    _require(set(trials) == {"full", "targeted"} and trials["full"] == trials["targeted"],
             "Expected paired trials")
    _require(all(r["receipt"] == "trial/" + digest(trials["full"]) for r in attempts),
             "Paired receipts changed")
    for name, (_, text) in GUIDANCE.items():
        _require(any(s["id"] == name and s["revision"] == digest(text) for s in plan["context"]["sections"]),
                 "Guidance changed. Repeat Preview.")
    for key, row in report["proof"].items():
        if key.startswith("task."):
            expected = "trial/" + digest(trials["full"])
        else:
            expected = "verification/" + digest(trials)
        _require(row.get("source") == expected, "Trial evidence changed")
    return EvidenceRef(run, summary=f"Paired roster import passed. Receipt {receipt}.")


def _regression():
    """Held-out contexts deliberately include cases where import-only guidance is wrong."""
    cases = []
    for topic, expected in (("roster", "import"), ("release", "release"), ("integration", "review")):
        sections = [dict(id=key, project="roster", revision=digest(text), tags=[tag], chars=len(text),
                         active=True, allowed=True) for key, (tag, text) in GUIDANCE.items()]
        sections.append(dict(sections[0], id="foreign", tags=[topic], project="other"))
        context = dict(required=["policy"], sections=sections, keywords=[topic], limit=500)
        result = context_report(context, "roster")
        _require(result["ready"] and set(result["selected"]) == {"policy", expected},
                 "Regression in scoped selection. No proposal created.")
        cases.append(f"{topic} passed with policy and {expected}, {result['selected_chars']} "
                     f"of {result['available_chars']} characters, foreign section excluded.")
    return cases


def propose(journal, runs):
    _require(1 <= len(runs) <= 20 and len(set(runs)) == len(runs), "Use 1 to 20 distinct Preview runs")
    runs = sorted(runs)
    base = digest(GUIDANCE)
    cases = _regression()
    with journal.transaction() as (db, now):
        evidence = [_evidence(journal, db, now, run) for run in runs]
        change = ProposedChange(
            "karakana/campaigns/delivery/preview/controller.py", "prompt_update",
            "Select guidance by roster operation", "The shorter input preserved the tested import outcome.",
            "For roster import, retain mandatory policy and import guidance. Select the appropriate "
            "topic again when the operation changes.", evidence=evidence)
        identity = digest([base, runs, change.proposed_content, cases])
        existing = _find(db, identity)
        if existing:
            return existing
        proposal = ImprovementProposal(
            identity, "roster", "ready_for_review", datetime.fromtimestamp(now, timezone.utc).isoformat(), runs,
            f"Roster controller · {len(runs)} paired runs of one synthetic scenario. Guidance base {base}.",
            [change], warnings=["Release and integration need different guidance. Import-only selection "
                                "would omit it. No model or production efficiency claim.", *cases],
            next_actions=["Roster owner reviews after independent trials. Re-evaluate on guidance changes.",
                          "Reject to leave guidance intact. Any future promotion needs a separate reviewed PR."])
        log(db, runs[0], now, "roster-proposal", proposal=proposal.to_dict())
        return proposal


def _find(db, identity):
    _name(identity, re.compile("[a-f0-9]{64}"))
    rows = db.execute("SELECT detail FROM history WHERE action IN ('roster-proposal','roster-rejection') "
                      "ORDER BY seq DESC")
    for row in rows:
        item = json.loads(row["detail"])["proposal"]
        if item["proposal_id"] == identity:
            return ImprovementProposal.from_dict(item)
    return None


def read(journal, identity, *, reason=None):
    with journal.transaction() as (db, now):
        item = _find(db, identity)
        _require(item, "Unknown proposal")
        if reason is not None:
            _require(item.status == "ready_for_review", "Proposal already decided")
            _require(reason in ("insufficient-evidence", "stale", "regression", "out-of-scope"),
                     "Use insufficient-evidence, stale, regression or out-of-scope")
            item.status = "rejected"
            item.warnings.append("Rejected by local reviewer · " + reason)
            log(db, item.source_run_ids[0], now, "roster-rejection", proposal=item.to_dict())
        return item


def _render(method, *args, **kwargs):
    try:
        item = method(Journal(Path.cwd()), *args, **kwargs)
        typer.echo(render_proposal_markdown(item))
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError, RecursionError) as exc:
        typer.echo("Proposal held. " + (str(exc) if isinstance(exc, ValueError)
                                       else "Check the local journal and Preview drafts."), err=True)
        raise typer.Exit(2) from exc


@app.command()
def create(runs: list[str]):
    """Build a private proposal from local Preview runs captured with --learning."""
    _render(propose, runs)


@app.command()
def show(identity: str):
    """Read one immutable proposal and its decision."""
    _render(read, identity)


@app.command()
def reject(identity: str, reason: str = typer.Option(..., "--reason")):
    """Record one local rejection. No active guidance changes."""
    _render(read, identity, reason=reason)
