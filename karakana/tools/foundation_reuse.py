"""Narrow read-only verifier for EDCS Foundation's skipped push matrix."""

import re

REPO = "mdudaj/edcs"
WORKFLOW = ".github/workflows/foundation.yml"
SOURCE = "Verify source and prior Foundation results"
CHECK = "Check for a qualifying pull request on main"
PACKAGE = "Package and portable checks (Python {})"
SKIPPED = PACKAGE.format("${{ matrix.python }}")
TARGETS = {PACKAGE.format(version) for version in ("3.13", "3.14")}


def _success(record):
    return record["status"] == "completed" and record["conclusion"] == "success"


def _step(job, name):
    matches = [step for step in job["steps"] if step["name"] == name]
    return len(matches) == 1 and _success(matches[0])


def _foundation(run):
    return (run["name"] == "Foundation" and run["path"] == WORKFLOW
            and run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPO
            and type(run["workflow_id"]) is int and run["workflow_id"] > 0 and _success(run))


def verify(push, rows, read):
    """Caller checked push identity, attempt and complete job inventory."""
    if (push["repository"]["full_name"] != REPO or push["event"] != "push"
            or not _foundation(push) or push["head_branch"] != "main" or len(rows) != 2):
        return None
    jobs = {job["name"]: job for job in rows}
    if (jobs.keys() != {SOURCE, SKIPPED} or not _success(jobs[SOURCE])
            or jobs[SKIPPED]["conclusion"] != "skipped" or not _step(jobs[SOURCE], CHECK)):
        return None

    sha = push["head_sha"]
    commit = read(f"git/commits/{sha}")
    tree = commit["tree"]["sha"]
    if commit["sha"] != sha or not re.fullmatch("[a-f0-9]{40}", tree):
        return None
    pulls = read(f"commits/{sha}/pulls?per_page=2")
    if not isinstance(pulls, list) or len(pulls) != 1:
        return None
    pr = pulls[0]
    head, number = pr["head"]["sha"], pr["number"]
    if not (pr["merged_at"] and pr["merge_commit_sha"] == sha and pr["base"]["ref"] == "main"
            and pr["base"]["repo"]["full_name"] == pr["head"]["repo"]["full_name"] == REPO
            and type(number) is int and number > 0 and re.fullmatch("[a-f0-9]{40}", head)):
        return None
    runs = read(f"actions/workflows/foundation.yml/runs?event=pull_request&head_sha={head}&per_page=1")
    candidates = runs["workflow_runs"]
    if not isinstance(candidates, list) or len(candidates) != 1:
        return None
    run = candidates[0]
    rid, attempt = run["id"], run["run_attempt"]
    if not (_foundation(run) and run["event"] == "pull_request" and run["head_sha"] == head
            and run["workflow_id"] == push["workflow_id"] and run["updated_at"] <= push["created_at"]
            and type(rid) is int and rid > 0 and rid != push["id"]
            and type(attempt) is int and attempt > 0):
        return None
    page = read(f"actions/runs/{rid}/jobs?filter=latest&per_page=100")
    original = page["jobs"]
    marker = f"Qualify {number} tree {tree}"
    if not (isinstance(original, list) and len(original) == page["total_count"] == 3
            and len({job["id"] for job in original}) == 3
            and {job["name"] for job in original} == TARGETS | {SOURCE}):
        return None
    for job in original:
        if not (job["run_id"] == rid and job["head_sha"] == head and job["run_attempt"] == attempt
                and _success(job) and (job["name"] == SOURCE or _step(job, marker))):
            return None
    return dict(run_id=rid, attempt=attempt, pr=number, head=head, tree=tree, jobs=sorted(TARGETS))
