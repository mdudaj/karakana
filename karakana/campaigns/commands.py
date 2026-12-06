"""Stage 1 campaign commands."""

import json
from pathlib import Path
import sqlite3
from typing import Annotated

import typer

from .manifest import build_manifest
from .preflight import preflight
from .runner import simulate
from .store import CampaignStore, NotReady
from .supervisor import start_service, stop_service

app = typer.Typer(help="Plan, approve and simulate a local backlog campaign.")


@app.command()
def plan(manifest: Path) -> None:
    """Seal a proposed JSON manifest and show task readiness."""
    root = Path.cwd()
    try:
        sealed = build_manifest(root, json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=_object))
        store = CampaignStore(root)
        campaign_id = store.plan(sealed)
        result = store.status(campaign_id)
        result["manifest"] = sealed
        result["preflight"] = preflight(root, sealed)
        _show(result)
    except (OSError, ValueError, KeyError, sqlite3.Error) as error:
        _fail(error)


@app.command("preflight")
def check_readiness(campaign_id: str) -> None:
    """Report prerequisites across the sealed set without dispatching work."""
    root = Path.cwd()
    try:
        report = preflight(root, CampaignStore(root).manifest(campaign_id))
        ready = not any(item["issues"] for item in report)
        _show({"id": campaign_id, "ready": ready, "preflight": report})
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)
    if not ready:
        raise typer.Exit(1)


@app.command()
def approve(campaign_id: str, digest: Annotated[str, typer.Option("--digest")]) -> None:
    """Approve exactly the displayed digest after readiness checks."""
    try:
        store = CampaignStore(Path.cwd())
        store.approve(campaign_id, digest)
        _show(store.status(campaign_id))
    except NotReady as error:
        _show({"id": campaign_id, "ready": False, "preflight": error.report})
        _fail(error)
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command("simulate")
def run_simulation(
    campaign_id: str, block_task: Annotated[list[str] | None, typer.Option("--block-task")] = None,
) -> None:
    """Run approved tasks with fake workers and optionally inject an unexpected blocker."""
    try:
        result = simulate(CampaignStore(Path.cwd()), campaign_id, set(block_task or []))
        _show(result)
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)
    if result["state"] != "simulation_complete":
        raise typer.Exit(1)


@app.command()
def start(
    campaign_id: str,
    seconds: Annotated[int, typer.Option(min=1, max=7200)] = 900,
    block_task: Annotated[list[str] | None, typer.Option("--block-task")] = None,
) -> None:
    """Start an approved campaign in a detached user service with fake workers."""
    try:
        store = CampaignStore(Path.cwd())
        store.supervise(campaign_id, seconds=seconds, blocked=tuple(block_task or ()))
        start_service(store, campaign_id)
        _show(store.status(campaign_id))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command()
def pause(campaign_id: str) -> None:
    """Pause new claims while already-running workers finish."""
    try:
        store = CampaignStore(Path.cwd())
        store.set_control(campaign_id, "paused")
        _show(store.status(campaign_id))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command()
def resume(
    campaign_id: str, seconds: Annotated[int | None, typer.Option(min=1, max=7200)] = None,
) -> None:
    """Resume using the existing budget, or set an explicit new time budget."""
    try:
        store = CampaignStore(Path.cwd())
        store.supervise(campaign_id, seconds=seconds, blocked=None)
        start_service(store, campaign_id)
        _show(store.status(campaign_id))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command()
def cancel(campaign_id: str) -> None:
    """Cancel new work and stop this campaign's supervised processes."""
    try:
        store = CampaignStore(Path.cwd())
        stop_service(store, campaign_id)
        _show(store.status(campaign_id))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command()
def status(campaign_id: str) -> None:
    """Read progress and decision events for a local campaign."""
    try:
        _show(CampaignStore(Path.cwd()).status(campaign_id))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


def _object(pairs) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Campaign JSON must not repeat object keys.")
    return result


def _show(value: dict) -> None:
    typer.echo(json.dumps(value, indent=2))


def _fail(error: Exception) -> None:
    typer.echo(str(error), err=True)
    raise typer.Exit(1)
