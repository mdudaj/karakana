"""Operator-facing, explicit-run diagnostics."""

import json
from pathlib import Path
import typer

from . import store
from .controller import diagnose as run_diagnostic
from .events import FAULTS, summarize


def _show(report, as_json):
    if as_json:
        typer.echo(json.dumps(report, sort_keys=True))
        return
    typer.echo(f"Roster upgrade  {report['status']}  ·  {report['run']}")
    if report["fault"]:
        typer.echo(f"Injected fault  {report['fault']}")
    if report["parent"]:
        typer.echo(f"Comparison  {report['comparison']}  ·  {report['parent']}")
    metrics = report["metrics"]
    typer.echo(f"{report['elapsed_ms']} ms  ·  {metrics['launches']} launches  ·  "
               f"{metrics['requests']} requests  ·  {metrics['denials']} denied writes")
    if report["completed"]:
        typer.echo("Completed  " + ", ".join(report["completed"]))
    failure = report["first_failure"]
    if failure:
        typer.echo(f"First failure  {failure['phase']} / {failure['step']} / "
                   f"{failure['role'] or 'service'}  ·  {failure['finding']}")
        typer.echo(report["guidance"])
    for event in report.get("events", []):
        result = event["finding"] or "ok"
        typer.echo(f"{event['phase']:9} {event['step']:9} {event['role'] or '-':12} "
                   f"{event['http'] or '-':>3} {event['ms']:>5} ms  {result}")
    if "events" not in report:
        typer.echo(f"Inspect  karakana harness trace {report['run']}")
    if failure:
        typer.echo(f"Repeat   karakana harness diagnose --reproduce {report['run']}")
        typer.echo(f"Recheck  karakana harness diagnose --verify {report['run']}")


def diagnose(
    fault: str | None = typer.Option(None, "--fault", help="Inject one test fault. Choose " + ", ".join(FAULTS)),
    reproduce: str | None = typer.Option(None, "--reproduce", help="Repeat a run on unchanged inputs."),
    verify: str | None = typer.Option(None, "--verify", help="Recheck after repair without any injected fault."),
    as_json: bool = typer.Option(False, "--json"),
):
    """Observe an isolated roster upgrade in a trusted development checkout."""
    try:
        report = run_diagnostic(Path.cwd(), fault=fault, reproduce=reproduce, verify=verify)
    except (ValueError, OSError, RecursionError, RuntimeError) as exc:
        message = str(exc) if type(exc) is ValueError else "Check the development checkout and private run ID."
        typer.echo(f"Diagnostic held. {message}", err=True)
        raise typer.Exit(2) from exc
    _show(report, as_json)
    if report["status"] != "passed" or report["comparison"] == "different":
        raise typer.Exit(1)


def trace(run: str, as_json: bool = typer.Option(False, "--json")):
    """Read one private roster trace by exact run ID."""
    try:
        record = store.load(Path.cwd(), run)
        report = summarize(record)
    except (ValueError, OSError, RecursionError, RuntimeError) as exc:
        typer.echo("Trace unavailable. Check the run ID, retention and private directory.", err=True)
        raise typer.Exit(2) from exc
    _show(dict(run=run, events=record["events"], **report), as_json)
