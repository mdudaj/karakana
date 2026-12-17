"""Delivery projections, recovery, disposable Preview and opt-in publication."""

import json
from pathlib import Path

import typer

from .inputs import load_input
from .integration.commands import integration
from .preview.commands import preview
from .proposals import app as proposal_app
from .pull_request.commands import pr
from .pull_request.reviews import app as review_app
from .readiness import evaluate, replay
from .recovery_commands import app as recovery_app
from .release.commands import release_command
from .run import run

app = typer.Typer(help="Check readiness, recover work, preview, publish, integrate or qualify a local release.", no_args_is_help=True)
app.add_typer(recovery_app, name="recovery")
app.add_typer(proposal_app, name="proposal")
app.command("preview")(preview)
app.command("pr")(pr)
app.command("integrate")(integration)
app.command("release")(release_command)
app.command("run")(run)
app.add_typer(review_app, name="review")


def _text(report):
    target = report["target"]
    yield f"{target['project']} / {target['outcome']}   {target['scope']} → {target['mode']}"
    yield f"Strategy  {report['strategy']}    Owner  {report['owner']}    Next  {report['next']}"
    yield f"Read-only projection. No effects. Clock {report['now']}, grant expires {report['valid_until']}."
    if report["active_conflict"]:
        yield "Conflict between active reservations."
    for key in ("ready_to_start", "ready_unattended", "ready_to_finish"):
        yield f"  {key}  {'yes' if report[key] else 'no'}"
    for key in ("selected", "completed", "checkpoints", "wake_on"):
        yield f"{key}  {', '.join(report[key]) or '—'}"
    for key in ("deferred", "holds"):
        for name, reason in sorted(report[key].items()):
            yield f"{key}  {name}  {reason}"
    yield f"Remaining slots  {report['remaining_slots']}    Budget  {report['remaining_budget']}"
    yield f"Binding  {report['binding']}"
    yield "Target  " + json.dumps(target, sort_keys=True)
    yield "Context  " + json.dumps(report["context"], sort_keys=True)
    for key, row in sorted(report["proof"].items()):
        yield f"  {key}  " + json.dumps(row, sort_keys=True)


def _show(path, as_json, *, restore=False, expect=None):
    try:
        report = (replay if restore else evaluate)(load_input(path))
        encoded = json.dumps(report, sort_keys=True)
        if expect and encoded != json.dumps(load_input(expect), sort_keys=True):
            raise ValueError("Replay differs from the expected report")
        typer.echo(encoded if as_json else "\n".join(_text(report)))
    except (OSError, ValueError, RecursionError) as error:
        typer.echo(f"Invalid delivery input: {error}", err=True)
        raise typer.Exit(2) from error


@app.command()
def readiness(snapshot: Path, as_json: bool = typer.Option(False, "--json")):
    """Report readiness, scheduling decisions and outstanding proof."""
    _show(snapshot, as_json)


@app.command()
def explain(snapshot: Path, as_json: bool = typer.Option(False, "--json")):
    """Explain the next step, holds, wake conditions and supporting evidence."""
    _show(snapshot, as_json)


@app.command("replay")
def replay_command(snapshot: Path, as_json: bool = typer.Option(False, "--json"),
                   expect: Path | None = typer.Option(None, "--expect")):
    """Rebuild after reordered and repeated events. Optionally compare a complete JSON report."""
    _show(snapshot, as_json, restore=True, expect=expect)
