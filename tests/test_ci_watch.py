import json
import subprocess
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from karakana.cli import app
from karakana.tools import ci_watch as watch


SHA = "a" * 40
TARGET = ("org/project", 71, SHA, "pull_request")
ARGS = ["github", "watch-ci", "org/project", "71", "--sha", SHA, "--event", "pull_request"]
RUN = dict(id=71, repository=dict(full_name="Org/Project"), head_sha=SHA, event="pull_request",
           run_attempt=1, name="CI", status="completed", conclusion="success")
JOB = dict(id=2, run_id=71, head_sha=SHA, run_attempt=1, name="Build", status="completed", conclusion="success")
BUSY = RUN | dict(status="in_progress", conclusion=None)
BUILD = JOB | dict(status="in_progress", conclusion=None, steps=[dict(status="in_progress", name="Install")])


def page(*jobs):
    return dict(total_count=len(jobs), jobs=list(jobs))


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        now = 0

        def monotonic(self):
            return self.now

        def sleep(self, seconds):
            assert seconds > 0
            self.now += seconds

    clock = Clock()
    monkeypatch.setattr(watch, "time", clock)
    return clock


def replies(monkeypatch, *items):
    queue = iter(items)
    monkeypatch.setattr(watch, "_read", lambda path, deadline: next(queue))


def test_progress_changes_heartbeat_and_one_result(monkeypatch, clock):
    testing = BUILD | dict(steps=[dict(status="in_progress", name="Test")])
    replies(monkeypatch, BUSY, page(BUILD), *([BUSY, page(testing)] * 5), RUN, page(JOB))
    result = CliRunner().invoke(app, ARGS)
    assert result.exit_code == 0, result.output
    events = [json.loads(line) for line in result.stderr.splitlines()]
    assert [e["elapsed_s"] for e in events] == [0, 30, 150]
    assert [e["jobs"][0]["step"] for e in events] == ["Install", "Test", "Test"]
    assert events[0]["next_poll_s"] == 30
    final = json.loads(result.stdout)
    assert final["state"] == "passed" and final["elapsed_s"] == 180
    assert final["url"] == "https://github.com/org/project/actions/runs/71"


@pytest.mark.parametrize("run,jobs", [
    (RUN | dict(id=72), page(JOB)), (RUN | dict(event="push"), page(JOB)),
    (RUN | dict(repository=dict(full_name="other/project")), page(JOB)),
    (RUN | dict(head_sha="b" * 40), page(JOB)),
    (RUN, page(JOB | dict(run_id=72))), (RUN, page(JOB | dict(head_sha="b" * 40))),
    (RUN, page(JOB | dict(run_attempt=2))), (RUN, page()), (RUN, page(JOB, JOB)),
    (RUN, page(JOB) | dict(total_count=101)), (RUN, page(BUILD)), (RUN, page({})),
    (RUN, page(JOB | dict(conclusion="skipped"))), (RUN | dict(conclusion="cancelled"), page(JOB)),
    (BUSY, page(BUILD, JOB | dict(id=3, conclusion="failure"))),
])
def test_hold_missing_wrong_or_failed_evidence(monkeypatch, clock, run, jobs):
    replies(monkeypatch, run, jobs)
    code, result = watch._watch(*TARGET, 30, 300, pytest.fail)
    assert code == 1 and result["state"] == "failed" and result["action"]
    assert clock.now == 0


def test_known_failure_never_waits_for_job_details(monkeypatch, clock):
    replies(monkeypatch, RUN | dict(conclusion="failure"))
    code, result = watch._watch(*TARGET, 30, 2700, pytest.fail)
    assert code == 1 and result["conclusion"] == "failure"
    assert result["jobs"] is None and result["elapsed_s"] == 0


def test_authentication_required_is_not_transient(monkeypatch, clock):
    def unauthenticated(*args):
        raise subprocess.CalledProcessError(4, "gh", stderr=b"secret")

    monkeypatch.setattr(watch, "_read", unauthenticated)
    code, result = watch._watch(*TARGET, 30, 2700, pytest.fail)
    assert code == 1 and "authentication" in result["action"]
    assert "secret" not in str(result) and clock.now == 0


def test_retries_read_only_and_redacts_provider_errors(monkeypatch, clock):
    responses = iter([None, None, RUN, page(JOB)])
    paths = []

    def gh(command, **kwargs):
        assert command[:-1] == ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        assert kwargs["timeout"] == 15 and kwargs["stdin"] == subprocess.DEVNULL
        paths.append(command[-1])
        data = next(responses)
        if data is None:
            raise subprocess.CalledProcessError(1, command, stderr=b"secret")
        return SimpleNamespace(stdout=json.dumps(data))

    monkeypatch.setattr(subprocess, "run", gh)
    events = []
    code, result = watch._watch(*TARGET, 30, 300, events.append)
    assert code == 0 and result["elapsed_s"] == 180
    assert [e["next_poll_s"] for e in events] == [60, 120]
    assert "secret" not in str(events)
    path = "repos/org/project/actions/runs/71"
    assert paths == [path, path, path, path + "/jobs?filter=latest&per_page=100"]


def test_deadline_bounds_requests_and_sleep(monkeypatch, clock):
    def gh(command, **kwargs):
        assert kwargs["timeout"] == 4
        clock.sleep(4)
        raise subprocess.TimeoutExpired(command, 4)

    monkeypatch.setattr(subprocess, "run", gh)
    code, result = watch._watch(*TARGET, 30, 4, pytest.fail)
    assert code == 124 and result["elapsed_s"] == 4
    replies(monkeypatch, BUSY, page(BUILD))
    result = CliRunner().invoke(app, ARGS + ["--timeout", "5"])
    assert result.exit_code == 124
    assert json.loads(result.stdout)["last_observation"]["jobs"][0]["step"] == "Install"
    assert json.loads(result.stderr)["next_poll_s"] is None
    assert clock.now == 9


@pytest.mark.parametrize("index,value", [(2, "a/.."), (2, "a/b?x"), (3, "0"), (5, "abc"), (7, "schedule")])
def test_invalid_target_never_contacts_github(monkeypatch, index, value):
    monkeypatch.setattr(watch, "_read", lambda *_: pytest.fail("invalid request"))
    args = ARGS.copy()
    args[index] = value
    assert CliRunner().invoke(app, args).exit_code == 2


def foundation():
    from karakana.tools import foundation_reuse as policy
    repo = dict(full_name=policy.REPO)
    head, tree = "b"*40, "c"*40
    push = RUN | dict(repository=repo, head_repository=repo, event="push", head_branch="main",
                      path=policy.WORKFLOW, workflow_id=42, name="Foundation", created_at="2026-12-22T08:15:37Z")
    step = dict(name=policy.CHECK, status="completed", conclusion="success")
    source = JOB | dict(name=policy.SOURCE, steps=[step])
    skipped = JOB | dict(id=3, name=policy.SKIPPED, conclusion="skipped")
    commit = dict(sha=SHA, tree=dict(sha=tree))
    pr = dict(number=49, merged_at=push["created_at"], merge_commit_sha=SHA,
              head=dict(sha=head, repo=repo), base=dict(ref="main", repo=repo))
    run = push | dict(id=72, head_sha=head, head_branch="feature", event="pull_request",
                      updated_at="2026-12-22T08:14:49Z")
    original = JOB | dict(run_id=72, head_sha=head)
    jobs = page(original | dict(name=policy.SOURCE), *[
        original | dict(name=name, id=i, steps=[step | dict(name=f"Qualify 49 tree {tree}")])
        for i, name in enumerate(sorted(policy.TARGETS), 3)
    ])
    return push, page(source, skipped), commit, [pr], dict(workflow_runs=[run]), jobs


@pytest.mark.parametrize("mutation", [
    "pass", "other_repo", "other_workflow", "branch", "source", "extra_skip", "wrong_skip",
    "commit", "tree", "two_prs", "fork", "not_merged", "head", "newer_attempt", "workflow",
    "duplicate", "missing", "partial", "stale", "failed", "wrong_pr", "failed_step",
])
def test_exact_foundation_reuse(monkeypatch, clock, mutation):
    push, jobs, commit, prs, runs, page_data = data = foundation()
    pr, run, original = prs[0], runs["workflow_runs"][0], page_data["jobs"]
    if mutation == "other_repo":
        push["repository"] = {"full_name": "other/repo"}
    elif mutation == "other_workflow":
        push["path"] = "other.yml"
    elif mutation == "branch":
        push["head_branch"] = "feature"
    elif mutation == "source":
        jobs["jobs"][0]["steps"][0]["conclusion"] = "skipped"
    elif mutation == "extra_skip":
        jobs["jobs"].append(jobs["jobs"][1] | dict(id=4))
        jobs["total_count"] += 1
    elif mutation == "wrong_skip":
        jobs["jobs"][1]["name"] = "Unrelated job"
    elif mutation == "commit":
        commit["sha"] = "f"*40
    elif mutation == "tree":
        commit["tree"]["sha"] = "d"*40
    elif mutation == "two_prs":
        prs.append(pr)
    elif mutation == "fork":
        pr["head"]["repo"] = {"full_name": "fork/edcs"}
    elif mutation == "not_merged":
        pr["merged_at"] = None
    elif mutation == "head":
        run["head_sha"] = "e"*40
    elif mutation == "newer_attempt":
        run["updated_at"] = "2026-12-22T11:00:00Z"
    elif mutation == "workflow":
        run["workflow_id"] += 1
    elif mutation == "duplicate":
        original[2]["name"] = original[1]["name"]
    elif mutation == "missing":
        original.pop()
    elif mutation == "partial":
        page_data["total_count"] += 1
    elif mutation == "stale":
        original[2]["run_attempt"] += 1
    elif mutation == "failed":
        original[1]["conclusion"] = "failure"
    elif mutation == "wrong_pr":
        pr["number"] += 1
    elif mutation == "failed_step":
        original[2]["steps"][0]["conclusion"] = "failure"
    replies(monkeypatch, *data)
    code, report = watch._watch(push["repository"]["full_name"], 71, SHA, "push", 30, 120, pytest.fail)
    if mutation == "pass":
        assert code == 0 and report["reuse"]["run_id"] == 72
        assert report["reuse"]["tree"] == "c"*40
    else:
        assert code == 1 and report["state"] == "failed" and "reuse" not in report
