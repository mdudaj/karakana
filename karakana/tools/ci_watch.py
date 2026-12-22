"""Read one GitHub Actions run. The invoking host owns process supervision."""

import json
import re
import subprocess
import time
from enum import Enum

import typer

from karakana.tools import foundation_reuse


class Trigger(str, Enum):
    pull_request = "pull_request"
    push = "push"


class InvalidEvidence(Exception):
    """The observation cannot be attributed to the requested run."""


def _read(path, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "--method", "GET", path],
        stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=min(15, remaining),
    )
    data = json.loads(result.stdout)
    if not isinstance(data, dict) and not (path.endswith('/pulls?per_page=2') and isinstance(data, list)):
        raise InvalidEvidence
    return data


def _job(row, run_id, sha, attempt):
    if (row["run_id"] != run_id or row["head_sha"] != sha or row["run_attempt"] != attempt
            or not isinstance(row["name"], str) or not isinstance(row["status"], str)):
        raise InvalidEvidence
    step = next((s["name"] for s in (row.get("steps") or []) if s["status"] == "in_progress"), None)
    return dict(name=row["name"], status=row["status"], conclusion=row["conclusion"], step=step)


def _observe(repo, run_id, sha, event, deadline):
    path = f"repos/{repo}/actions/runs/{run_id}"
    run = _read(path, deadline)
    if (run["id"] != run_id or run["repository"]["full_name"].lower() != repo.lower()
            or run["event"] != event or run["head_sha"] != sha):
        raise InvalidEvidence
    attempt = run["run_attempt"]
    if type(attempt) is not int or attempt < 1:
        raise InvalidEvidence
    details = dict(workflow=run["name"], attempt=attempt, status=run["status"],
                   conclusion=run["conclusion"], jobs=None)
    # Job metadata can be unavailable even after a conclusive workflow failure.
    if run["status"] == "completed" and run["conclusion"] != "success":
        return "failed", details
    page = _read(f"{path}/jobs?filter=latest&per_page=100", deadline)
    rows = page["jobs"]
    if (not isinstance(rows, list) or len(rows) != page["total_count"] or len(rows) > 100
            or len({j["id"] for j in rows}) != len(rows)):
        raise InvalidEvidence
    jobs = [_job(row, run_id, sha, attempt) for row in rows]
    details["jobs"] = jobs
    if any(j["status"] == "completed" and j["conclusion"] in ("failure", "timed_out") for j in jobs):
        return "failed", details
    if run["status"] != "completed":
        return "waiting", details
    if not jobs or any(j["status"] != "completed" or not j["conclusion"] for j in jobs):
        raise InvalidEvidence
    if all(j["conclusion"] == "success" for j in jobs):
        return "passed", details
    if any(j["conclusion"] == "skipped" for j in jobs):
        reuse = foundation_reuse.verify(run, rows, lambda suffix: _read(f"repos/{repo}/{suffix}", deadline))
        if reuse:
            return "passed", details | {"reuse": reuse}
    return "failed", details


def _watch(repo, run_id, sha, event, interval, timeout, notify):
    start = time.monotonic()
    deadline = start + timeout
    target = dict(repo=repo, run_id=run_id, sha=sha, event=event, timeout_s=timeout,
                  url=f"https://github.com/{repo}/actions/runs/{run_id}")
    previous = None
    last_update = start
    delay = interval
    details = {}
    while time.monotonic() < deadline:
        try:
            state, details = _observe(repo, run_id, sha, event, deadline)
            delay = interval
        except FileNotFoundError:
            return 1, target | dict(state="failed", action="Install GitHub CLI and check gh access.")
        except (InvalidEvidence, KeyError, TypeError, AttributeError):
            return 1, target | dict(state="failed", action="Check run identity, attempt and complete job list.")
        except (OSError, subprocess.SubprocessError, ValueError, RecursionError) as error:
            if isinstance(error, subprocess.CalledProcessError) and error.returncode == 4:
                return 1, target | dict(state="failed", action="Check gh authentication before retrying.")
            state = "retrying"
            delay = min(120, delay * 2)
        now = time.monotonic()
        if now >= deadline:
            break
        observation = dict(last_observation=details) if state == "retrying" else details
        report = target | observation | dict(state=state, elapsed_s=int(now - start))
        if state == "passed":
            return 0, report
        if state == "failed":
            return 1, report | dict(action="Inspect the run and resolve unsuccessful checks before proceeding.")
        if previous != (state, details, delay) or now - last_update >= 120:
            notify(report | dict(next_poll_s=delay if delay < deadline - now else None))
            previous = state, details, delay
            last_update = now
        time.sleep(max(0, min(delay, deadline - time.monotonic())))
    return 124, target | dict(state="timeout", elapsed_s=int(time.monotonic() - start),
                              last_observation=details,
                              action="Check GitHub and gh access. Resume monitoring if the run is still pending.")


def watch_ci(
    repo: str = typer.Argument(help="GitHub owner/repository."),
    run_id: int = typer.Argument(min=1, help="GitHub Actions run ID."),
    sha: str = typer.Option(..., help="Expected full commit SHA."),
    event: Trigger = typer.Option(..., help="Expected workflow trigger."),
    interval: int = typer.Option(30, min=10, max=120, help="Seconds between polls."),
    timeout: int = typer.Option(2700, min=1, max=7200, help="Total monitoring budget in seconds."),
):
    """Watch one run with gh. Stream progress to stderr and one JSON result to stdout."""
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) or repo.split("/")[1] in (".", ".."):
        raise typer.BadParameter("Use owner/repository.")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise typer.BadParameter("Use the full lowercase commit SHA.")

    def notify(report):
        typer.echo(json.dumps(report), err=True)

    code, result = _watch(repo, run_id, sha, event, interval, timeout, notify)
    typer.echo(json.dumps(result))
    raise typer.Exit(code)
