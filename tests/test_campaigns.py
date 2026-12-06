from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import subprocess
from threading import Event

import pytest
from typer.testing import CliRunner

from karakana.campaigns import runner
from karakana.campaigns.manifest import build_manifest, digest
from karakana.campaigns.preflight import file_proof
from karakana.campaigns.store import CampaignStore, NotReady
from karakana.cli import app


def git(root, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.name=Campaign Test", "-c", "user.email=test@example.invalid",
         *arguments], text=True, stderr=subprocess.DEVNULL,
    ).strip()


def checkout(path):
    path.mkdir()
    git(path, "init", "--initial-branch=main")
    (path / "backlog.md").write_text(
        "# Backlog\n\n"
        "- [ ] **A1** Qualify the first task\n"
        "  Inspect the evidence and verify the result.\n"
        "- [ ] **A2** Qualify the dependent task\n"
        "- [ ] **B1** Qualify the independent task\n"
        "- [ ] **OTHER** A separate idea\n"
    )
    (path / "design.md").write_text("Review and confirm the proposed acceptance behavior.\n")
    git(path, "add", ".")
    git(path, "commit", "-m", "Set up the disposable project")
    return path


@pytest.fixture
def harness(tmp_path):
    root = tmp_path / "harness"
    (root / "workspaces").mkdir(parents=True)
    for project in ("alpha", "beta", "gamma"):
        checkout(root / project)
    (root / "workspaces" / "default.yml").write_text(
        "name: default\ndescription: Campaign fixture\nversion: '1'\nstatus: stable\nprojects:\n"
        "  - id: alpha\n    path: alpha\n"
        "  - id: beta\n    path: beta\n"
        "  - id: gamma\n    path: gamma\n"
    )
    return root


def task(task_id, project, **updates):
    return {
        "id": task_id, "project": project, "title": f"Work item {task_id}",
        "backlog": "backlog.md", "checklist": {"verify": "Verify the expected output"},
        "actions": ["assess", "test"], "evidence": ["design.md"], **updates,
    }


def proposal(*tasks):
    return {"title": "Run an approved review with simulated workers", "workspace": "default", "tasks": list(tasks)}


def prepare(root, *tasks):
    manifest = build_manifest(root, proposal(*tasks))
    store = CampaignStore(root)
    campaign_id = store.plan(manifest)
    return store, campaign_id, manifest


def states(result):
    return {entry["id"]: entry["state"] for entry in result["tasks"]}


def test_approval_requires_exact_seal_and_preflight_for_all_tasks(harness):
    store, campaign_id, manifest = prepare(
        harness, task("A1", "alpha", required_tools=["missing-campaign-test-binary"]),
        task("B1", "beta"),
    )
    with pytest.raises(ValueError, match="exact campaign"):
        runner.simulate(store, campaign_id, set())
    with pytest.raises(ValueError, match="manifest digest"):
        store.approve(campaign_id, "c" * 64)

    (harness / "beta" / "design.md").unlink()
    with pytest.raises(NotReady) as outcome:
        store.approve(campaign_id, digest(manifest))
    report = {item["task_id"]: item["issues"] for item in outcome.value.report}
    assert "Required tool is unavailable: missing-campaign-test-binary." in report["A1"]
    assert any("uncommitted changes" in text for text in report["B1"])
    assert any("Required input is missing: design.md" in text for text in report["B1"])
    assert not store.status(campaign_id)["approved"]

    altered = proposal(task("A1", "alpha", checklist={"verify": "Compare a different outcome"}))
    new_id = store.plan(build_manifest(harness, altered))
    assert new_id != campaign_id
    assert not store.status(new_id)["approved"]


def test_reports_all_unsealable_tasks_and_rejects_wrong_project(harness):
    with pytest.raises(ValueError) as caught:
        build_manifest(harness, proposal(
            task("A1", "unregistered"),
            task("B1", "beta", backlog="missing.md"),
        ))
    assert "A1: The project must be registered" in str(caught.value)
    assert "B1: Required input is missing" in str(caught.value)
    assert not (harness / ".karakana").exists()


@pytest.mark.parametrize("tasks, message", [
    ([task("A1", "alpha", depends_on=["A2"]), task("A2", "alpha", depends_on=["A1"])], "cycle"),
    ([task("A1", "alpha", depends_on=["B1"])], "same campaign"),
    ([task("A1", "alpha"), task("A1", "beta")], "unique"),
    ([task("A1", "alpha", actions=["publish"])], "approved actions"),
])
def test_manifest_rejects_unsafe_actions_and_invalid_dependency_graph(harness, tasks, message):
    with pytest.raises(ValueError, match=message):
        build_manifest(harness, proposal(*tasks))


def test_evidence_is_confined_and_selected_backlog_entry_has_its_own_proof(harness):
    repository = harness / "alpha"
    backlog = repository / "backlog.md"
    before = file_proof(repository, "backlog.md", "A1")
    backlog.write_text(backlog.read_text().replace("A separate idea", "Modified unrelated idea"))
    assert file_proof(repository, "backlog.md", "A1") == before
    backlog.write_text(backlog.read_text().replace("Inspect the evidence", "Check a new precondition"))
    assert file_proof(repository, "backlog.md", "A1") != before

    (repository / ".env").touch()
    (repository / "other.md").symlink_to(harness / "beta" / "design.md")
    (repository / "untracked.md").write_text("Unreviewed input")
    for path in (".env", "../beta/design.md", "other.md", "untracked.md"):
        with pytest.raises(ValueError):
            file_proof(repository, path)


def test_complete_campaign_reopens_with_exact_results_and_one_terminal_notice(harness):
    store, campaign_id, manifest = prepare(
        harness, task("A1", "alpha"), task("A2", "alpha", depends_on=["A1"]), task("B1", "beta"),
    )
    store.approve(campaign_id, digest(manifest))
    reopened = CampaignStore(harness)
    result = runner.simulate(reopened, campaign_id, set())
    assert result["state"] == "simulation_complete"
    assert set(states(result).values()) == {"simulated_passed"}
    assert all(entry["result"]["simulated_checks"] == {"verify": True} for entry in result["tasks"])
    assert [event["kind"] for event in result["inbox"]] == ["simulation_complete"]
    assert runner.simulate(reopened, campaign_id, set()) == result


def test_base_drift_is_reported_before_other_work_starts(harness, monkeypatch):
    store, campaign_id, manifest = prepare(
        harness, task("A1", "alpha"), task("A2", "alpha", depends_on=["A1"]), task("B1", "beta"),
    )
    store.approve(campaign_id, digest(manifest))
    git(harness / "alpha", "commit", "--allow-empty", "-m", "Change the approved base")
    actual_worker = runner._run
    seen = []

    def inspect_inbox(*args):
        seen.extend(event["subject"] for event in CampaignStore(harness).status(campaign_id)["inbox"])
        actual_worker(*args)

    monkeypatch.setattr(runner, "_run", inspect_inbox)
    result = runner.simulate(store, campaign_id, set())
    assert states(result) == {"A1": "needs_decision", "A2": "needs_decision", "B1": "simulated_passed"}
    assert seen == ["A1"]
    assert "alpha (A1, A2)" in result["inbox"][0]["detail"]
    assert "approved base" in result["inbox"][0]["detail"]


def test_unexpected_alert_is_visible_while_an_independent_project_is_running(harness, monkeypatch):
    store, campaign_id, manifest = prepare(
        harness, task("A1", "alpha"), task("A2", "alpha", depends_on=["A1"]), task("B1", "beta"),
    )
    store.approve(campaign_id, digest(manifest))
    beta_entered = Event()
    unblock_beta = Event()
    decision_recorded = Event()
    actual_worker = runner._run

    def coordinate(*args):
        claim = args[2]
        if claim.task["id"] == "B1":
            beta_entered.set()
            assert unblock_beta.wait(timeout=10)
        actual_worker(*args)
        if claim.task["id"] == "A1":
            decision_recorded.set()

    monkeypatch.setattr(runner, "_run", coordinate)
    with ThreadPoolExecutor(max_workers=1) as pool:
        run = pool.submit(runner.simulate, store, campaign_id, {"A1"})
        try:
            assert beta_entered.wait(timeout=8)
            assert decision_recorded.wait(timeout=8)
            progress = CampaignStore(harness).status(campaign_id)
            assert states(progress) == {"A1": "needs_decision", "A2": "blocked_by_dependency", "B1": "running"}
            assert [event["subject"] for event in progress["inbox"]] == ["A1"]
        finally:
            unblock_beta.set()
        result = run.result(timeout=8)
    assert states(result)["B1"] == "simulated_passed"
    assert result["state"] == "needs_decision"
    assert len(result["inbox"]) == 1


def test_global_capacity_resource_claims_and_stale_completions(harness):
    store, first, m1 = prepare(harness, task("A1", "alpha", resources=["port:8000"]), task("A2", "alpha"))
    _, second, m2 = prepare(harness, task("B1", "beta", resources=["port:8000"]))
    _, third, m3 = prepare(harness, task("B1", "gamma"))
    for campaign_id, manifest in ((first, m1), (second, m2), (third, m3)):
        store.approve(campaign_id, digest(manifest))

    claim = store.claim(first)
    reopened = CampaignStore(harness)
    assert reopened.claim(first) is None
    assert reopened.claim(second) is None
    other = reopened.claim(third)
    assert other
    assert reopened.status(first)["state"] == "running"
    with pytest.raises(ValueError, match="no longer owns"):
        reopened.finish(replace(claim, attempt="stale-attempt"), checks={"verify": True})
    reopened.finish(claim, checks={})
    assert reopened.status(first)["inbox"][0]["kind"] == "needs_decision"
    assert reopened.claim(second)
    assert reopened.claim(first) is None  # The other two campaigns occupy both slots.


def test_worker_rechecks_after_group_preflight(harness, monkeypatch):
    store, campaign_id, manifest = prepare(harness, task("A1", "alpha"), task("B1", "beta"))
    store.approve(campaign_id, digest(manifest))
    original = runner.preflight

    def unavailable_at_dispatch(root, manifest, tasks):
        if tasks[0]["id"] == "A1":
            return [{"issues": ["Required tool disappeared."]}]
        return original(root, manifest, tasks)

    monkeypatch.setattr(runner, "preflight", unavailable_at_dispatch)
    result = runner.simulate(store, campaign_id, set())
    assert states(result) == {"A1": "needs_decision", "B1": "simulated_passed"}
    assert "Required tool disappeared" in result["inbox"][0]["detail"]


def test_project_registry_drift_is_reported_for_affected_work(harness):
    store, campaign_id, manifest = prepare(harness, task("A1", "alpha"), task("B1", "beta"))
    store.approve(campaign_id, digest(manifest))
    registry = harness / "workspaces" / "default.yml"
    registry.write_text(registry.read_text().replace("path: alpha", "path: gamma"))
    result = runner.simulate(store, campaign_id, set())
    assert states(result) == {"A1": "needs_decision", "B1": "simulated_passed"}
    assert "registered repository path changed" in result["inbox"][0]["detail"]


def test_cli_approval_and_reopening_a_simulated_run(harness, monkeypatch):
    monkeypatch.chdir(harness)
    source = Path("approved-work.json")
    source.write_text(json.dumps(proposal(task("A1", "alpha"), task("B1", "beta"))))
    cli = CliRunner()
    plan = cli.invoke(app, ["campaign", "plan", str(source)])
    assert plan.exit_code == 0, plan.output
    payload = json.loads(plan.stdout)
    campaign_id = payload["id"]
    readiness = cli.invoke(app, ["campaign", "preflight", campaign_id])
    assert json.loads(readiness.stdout)["ready"]
    approved = cli.invoke(app, ["campaign", "approve", campaign_id, "--digest", payload["digest"]])
    assert approved.exit_code == 0, approved.output
    simulated = cli.invoke(app, ["campaign", "simulate", campaign_id, "--block-task", "A1"])
    assert simulated.exit_code == 1
    saved = cli.invoke(app, ["campaign", "status", campaign_id])
    assert saved.exit_code == 0, saved.output
    assert states(json.loads(saved.stdout)) == {"A1": "needs_decision", "B1": "simulated_passed"}
