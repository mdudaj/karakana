"""Explicit opt-in PR delivery."""

import json
from pathlib import Path
import sqlite3

import typer

from ..continuation import supervise
from ..inputs import load_input
from .controller import deliver
from .github import Unavailable


def pr(spec: Path, publish: str | None = typer.Option(None, "--publish", help="Open the PR for this exact input digest."),
       monitor: bool = typer.Option(False, "--monitor", help="Refresh GitHub status without publishing."),
       watch: int = typer.Option(0, "--watch", min=0, max=3600, help="Wait up to this many seconds for CI."),
       as_json: bool = typer.Option(False, "--json")):
    """Inspect a verified snapshot locally. Publication stops at the open PR."""
    try:
        if publish is not None:
            if monitor:
                raise ValueError("Use --monitor alone or --publish with the inspected binding")
            result = supervise(Path.cwd(), "publish", path=spec, approval=publish, watch=watch)
        elif monitor and watch:
            result = supervise(Path.cwd(), "monitor", path=spec, watch=watch)
        else:
            result = deliver(Path.cwd(), load_input(spec), monitor=monitor, watch=watch, recover=True)
    except (ValueError, OSError, sqlite3.Error, Unavailable, RecursionError, KeyError, TypeError) as exc:
        reason = str(exc) if isinstance(exc, (ValueError, Unavailable)) else "Check input, journal and GitHub access."
        typer.echo(f"PR held. {reason}", err=True)
        raise typer.Exit(2) from exc
    status = result["status"]
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        dest = result["destination"]
        typer.echo(f"{dest['repo']}  {dest['branch']} → {dest['base']}  {status}")
        typer.echo(f"Candidate  {result['target']['head']}   Base  {result['target']['base']}")
        typer.echo(f"Evidence  {result['evidence']}")
        if "run" in result:
            typer.echo(f"Run  {result['run']}")
        if status == "local":
            typer.echo(f"Title  {dest['title']}   Review path  {dest['reviewer']}")
            typer.echo(f"Checks  {', '.join(result['checks'])}   Grant expires  {result['valid_until']} Unix time")
            typer.echo(f"No remote action. With approval use --publish {result['approval']}")
        elif "url" in result:
            typer.echo(f"{result['url']}   GitHub review  {result['review']}")
            for name, state in result["checks"].items():
                typer.echo(f"  {name}  {state}")
        else:
            typer.echo(result["reason"])
        request = result.get("independent")
        if request:
            typer.echo(f"Independent review  {request['action']}  {request['request']}")
            if request["action"] == "delegate":
                typer.echo(f"Assign a separate reviewer agent to run delivery review claim {result['run']} ACTOR")
            if "result" in request:
                typer.echo(request["result"]["evidence"])
            elif "reason" in request:
                typer.echo(request["reason"])
        if status == "waiting":
            typer.echo("Repeat with --monitor --watch 300 to refresh.")
        elif status == "repair":
            typer.echo("Inspect failed jobs. Reverify any changed candidate before continuing.")
    if status in ("waiting", "repair"):
        raise typer.Exit(3 if status == "waiting" else 1)
