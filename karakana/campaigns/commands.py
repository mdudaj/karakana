"""Stage 1 campaign commands."""

import json
from pathlib import Path
import sqlite3
from typing import Annotated

import typer

from .completions import WorkGroupStore, notice_snapshot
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


@app.command("issue")
def issue_groups(manifest: Path) -> None:
    """Record a checklist for each group being assigned to an actual team."""
    try:
        groups = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=_object)
        WorkGroupStore(Path.cwd()).issue(groups)
        _show({"issued": [{"project": group["project"], "id": group["id"]} for group in groups]})
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command("complete")
def complete_group(
    group_id: str, evidence: Path,
    project: Annotated[str, typer.Option("--project")],
    reviewer: Annotated[str, typer.Option("--reviewer")],
    reviewed: Annotated[bool, typer.Option("--reviewed")] = False,
) -> None:
    """Record a completion notice after the assigned reviewer verifies the whole checklist."""
    try:
        files = json.loads(evidence.read_text(encoding="utf-8"), object_pairs_hook=_object)
        receipt = WorkGroupStore(Path.cwd()).complete(project, group_id, files, reviewer=reviewer, reviewed=reviewed)
        _show(notice_snapshot(receipt, project))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command("assign-reviewer")
def assign_group_reviewer(
    group_id: str,
    project: Annotated[str, typer.Option("--project")],
    reviewer: Annotated[str, typer.Option("--reviewer")],
    workers: Annotated[list[str], typer.Option("--worker")],
) -> None:
    """Assign an independent reviewer and the workers for a pending legacy group."""
    try:
        WorkGroupStore(Path.cwd()).assign_reviewer(project, group_id, reviewer, workers)
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command("attention")
def open_group_attention(
    group_id: str, attention_id: str, details: Path,
    project: Annotated[str, typer.Option("--project")],
) -> None:
    """Record an open issue that requires a person to act."""
    try:
        item = json.loads(details.read_text(encoding="utf-8"), object_pairs_hook=_object)
        if not isinstance(item, dict) or set(item) != {"reason", "owner", "next_action", "reference"}:
            raise ValueError("Attention details require reason, owner, next_action and reference.")
        _show(WorkGroupStore(Path.cwd()).open_attention(project, group_id, attention_id, **item))
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command("resolve-attention")
def resolve_group_attention(
    group_id: str, attention_id: str,
    project: Annotated[str, typer.Option("--project")],
) -> None:
    """Clear the specified attention item so group work can continue."""
    try:
        WorkGroupStore(Path.cwd()).resolve_attention(project, group_id, attention_id)
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail(error)


@app.command("notices")
def group_notices(
    project: Annotated[str, typer.Option("--project")],
    all_groups: Annotated[bool, typer.Option("--all")] = False,
    markdown: Annotated[bool, typer.Option("--markdown")] = False,
    details: Annotated[bool, typer.Option("--details", help="Inspect private assignments, evidence and attention history.")] = False,
) -> None:
    """Read completed and open attention notices. Use --all to include pending groups."""
    try:
        groups = WorkGroupStore(Path.cwd()).list(project, attention=True)
        notices = [(group, notice_snapshot(group, project)) for group in groups]
        if details and markdown:
            raise ValueError("Use --details with JSON output only.")
        if not markdown:
            _show({"groups": [
                group if details else notice or {
                    "project": project, "id": group["id"], "mode": group["mode"], "state": "pending",
                }
                for group, notice in notices if notice or all_groups
            ]})
            return
        from karakana.handoffs.summary import render_completion_notices

        typer.echo("# Work group notices")
        typer.echo(f"\nProject: {project}\n")
        typer.echo(render_completion_notices(project, groups))
        issued = [group["id"] for group, notice in notices if all_groups and not notice]
        if issued:
            typer.echo("\nPending work groups: " + ", ".join(issued))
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


@app.command("recovery")
def recovery(snapshot: Path) -> None:
    """Evaluate development recovery controls without executing a service operation."""
    from karakana.safety.recovery import recovery_decision

    try:
        with snapshot.open("rb") as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            raise ValueError("Recovery snapshot too large.")
        result = recovery_decision(json.loads(raw.decode("utf-8"), object_pairs_hook=_object))
    except (ValueError, OSError, RecursionError):
        _fail(ValueError("Expected a valid recovery snapshot. See docs/safety.md."))
    _show(result)
    if result["state"] != "continue":
        raise typer.Exit(2)
