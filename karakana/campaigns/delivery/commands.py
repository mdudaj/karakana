"""Local delivery reports. No stores, execution adapters or model calls."""

import json
from pathlib import Path

import typer

from .readiness import evaluate, replay

app = typer.Typer(help="Inspect delivery snapshots without executing work.", no_args_is_help=True)


def _unique(pairs):
    obj = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError("Duplicate JSON field")
        obj[name] = value
    return obj


def _load(path):
    if not path.is_file():
        raise ValueError("Expected a regular JSON file")
    with path.open("rb") as stream:
        data = stream.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Snapshot exceeds 2 MB")
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)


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
        report = (replay if restore else evaluate)(_load(path))
        encoded = json.dumps(report, sort_keys=True)
        if expect and encoded != json.dumps(_load(expect), sort_keys=True):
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
