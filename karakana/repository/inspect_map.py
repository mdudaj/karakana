"""CLI presentation for static project inspection."""

import json
from pathlib import Path

import typer

from .audit import audit


def inspect_map(manifest, as_json, focus=None):
    result = audit(Path.cwd(), manifest, focus)
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    elif result["failures"]:
        for f in result["failures"]:
            typer.echo(f"{f['id']}  {f['location']}  {f['reason']}\nRepair  {f['repair']}\nRerun   {f['rerun']}")
    elif focus is not None:
        for key, value in result.items():
            if key not in ("scope", "failures", "status"):
                typer.echo(f"{key}  {value}")
    else:
        typer.echo(f"{result['project']}  {result['components']} components  {result['modules']} modules  "
                   f"{result['records']} records  static checks passed. Run behavioral tests separately.")
    if result["failures"]:
        raise typer.Exit(1)


def quality(manifest: str = typer.Option("repository.json", "--map"),
            baseline: str | None = typer.Option(None, "--baseline", help="Reviewed quality register."),
            as_json: bool = typer.Option(False, "--json")):
    """Report static regressions and exact, time-limited debt. Never run project tests."""
    from .quality import quality as inspect_quality

    result = inspect_quality(Path.cwd(), manifest, baseline)
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        typer.echo(f"Static quality  {result['status']}  ·  behavior unverified")
        for name, row in result.get("by_component", {}).items():
            typer.echo(f"{name}  {row['owner']}  {row['status']}  {row['new']} blocking  {row['known']} known")
        for item in result.get("debt", []):
            typer.echo(f"{item['location']}  {item['reason']}  {item['owner']} by {item['expires']}  {item['remedy']}")
        for f in result["failures"]:
            typer.echo(f"{f['id']}  {f['location']}  {f['reason']}\nRepair  {f['repair']}\nRerun   {f['rerun']}")
    if result["failures"]:
        raise typer.Exit(1)


def doctor(manifest: str = typer.Option("repository.json", "--map"),
           guide: str = typer.Option("AGENTS.md", "--guide"),
           architecture: str = typer.Option("ARCHITECTURE.md", "--architecture"),
           static: bool = typer.Option(False, "--static", help="Check mapped inputs only."),
           evidence: str | None = typer.Option(None, "--evidence", help="Reviewed qualification report."),
           as_json: bool = typer.Option(False, "--json")):
    """Check onboarding readiness without executing project commands or granting authority."""
    from .qualification import doctor as assess

    result = assess(Path.cwd(), manifest, guide=guide, architecture=architecture, static=static, evidence=evidence)
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        typer.echo(f"Onboarding  {result['status']}  ·  {result['verification']}")
        if "candidate" in result:
            typer.echo(f"Candidate  {result['candidate']}\nTests  {result['tests']}\nOutcomes  {result['outcomes']}")
        for f in result["failures"]:
            typer.echo(f"{f['id']}  {f['location']}  {f['reason']}\nRepair  {f['repair']}\nRerun   {f['rerun']}")
    if result["failures"]:
        raise typer.Exit(1)
