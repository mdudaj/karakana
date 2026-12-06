from dataclasses import replace
import json
from pathlib import Path
import subprocess
from time import time

import pytest

from karakana.campaigns import supervisor
from karakana.campaigns.manifest import digest
from karakana.campaigns.store import CampaignStore
from tests.test_campaigns import harness, git, prepare, states, task


def enroll(root, *tasks, blocked=(), seconds=30):
    store, campaign_id, manifest = prepare(root, *tasks)
    store.approve(campaign_id, digest(manifest))
    store.supervise(campaign_id, seconds=seconds, blocked=blocked)
    return store, campaign_id


def test_detached_worker_pins_worktree_and_recovers_an_unconsumed_receipt(harness):
    store, campaign = enroll(harness, task("A1", "alpha"))
    claim = store.claim(campaign, supervised=True)
    process = supervisor._launch(store, claim)
    assert process.wait(timeout=15) == 0
    assert store.status(campaign)["state"] == "running"
    evidence = supervisor._attempt_dir(store, claim)
    assert git(evidence / "checkout", "rev-parse", "HEAD") == claim.task["base"]
    assert not (evidence / "checkout" / "design.md").exists()
    supervisor.supervise(CampaignStore(harness), campaign)
    result = store.status(campaign)
    assert result["state"] == "simulation_complete"
    assert result["tasks"][0]["attempt"] == claim.attempt
    assert result["tasks"][0]["result"]["receipt"] == str(evidence / "receipt.json")
    assert [event["kind"] for event in result["inbox"]] == ["simulation_complete"]
    assert not git(harness / "alpha", "status", "--short")


def test_recovery_does_not_release_live_worker_and_retries_missing_result_once(harness):
    store, campaign = enroll(harness, task("A1", "alpha"), task("A2", "alpha", depends_on=["A1"]))
    claim = store.claim(campaign, supervised=True)
    with supervisor._lock(supervisor._attempt_dir(store, claim) / "worker.lock") as lock:
        assert lock is not None
        supervisor.reconcile(CampaignStore(harness), campaign)
        assert store.claim(campaign, supervised=True) is None
        assert store.status(campaign)["tasks"][0]["attempt"] == claim.attempt

    supervisor.reconcile(CampaignStore(harness), campaign)
    retry = store.claim(campaign, supervised=True)
    assert retry.attempt != claim.attempt
    with pytest.raises(ValueError, match="no longer owns"):
        store.finish(claim, checks={"verify": True})
    supervisor.reconcile(CampaignStore(harness), campaign)
    state = store.status(campaign)
    assert states(state) == {"A1": "needs_decision", "A2": "blocked_by_dependency"}
    assert state["inbox"][0]["subject"] == "A1"
    assert "interrupted twice" in state["inbox"][0]["detail"]


def test_attempt_recovery_rejects_a_mismatched_receipt(harness):
    store, campaign = enroll(harness, task("A1", "alpha"))
    claim = store.claim(campaign, supervised=True)
    path = supervisor._attempt_dir(store, claim)
    supervisor._write_receipt(path, replace(claim, attempt="old"), mode="implementation",
                              issue=None, checks={"verify": True})
    supervisor.reconcile(store, campaign)
    state = store.status(campaign)
    assert state["state"] == "needs_decision"
    assert "could not be verified" in state["inbox"][0]["detail"]


def test_early_decision_and_independent_work_use_durable_receipts(harness):
    store, campaign = enroll(
        harness, task("A1", "alpha"), task("A2", "alpha", depends_on=["A1"]), task("B1", "beta"),
        blocked=("A1",),
    )
    supervisor.supervise(store, campaign)
    result = CampaignStore(harness).status(campaign)
    assert states(result) == {"A1": "needs_decision", "A2": "blocked_by_dependency", "B1": "simulated_passed"}
    assert result["supervision"]["state"] == "drained"
    assert [event["subject"] for event in result["inbox"]] == ["A1"]
    assert all(Path(row["result"]["receipt"]).is_file() for row in result["tasks"] if row["result"])


def test_pause_finishes_accepted_claim_but_leaves_following_work_queued(harness):
    store, campaign = enroll(harness, task("A1", "alpha"), task("A2", "alpha"))
    claim = store.claim(campaign, supervised=True)
    store.set_control(campaign, "paused")
    assert store.claim(campaign, supervised=True) is None
    process = supervisor._launch(store, claim)
    assert process.wait(timeout=15) == 0
    supervisor.reconcile(store, campaign)
    result = store.status(campaign)
    assert result["state"] == "paused"
    assert states(result) == {"A1": "simulated_passed", "A2": "pending"}
    store.supervise(campaign, seconds=None, blocked=None)
    supervisor.supervise(store, campaign)
    assert store.status(campaign)["state"] == "simulation_complete"


def test_budget_gate_survives_restarts_and_can_only_resume_with_new_budget(harness, monkeypatch):
    store, campaign = enroll(harness, task("A1", "alpha"))
    recorded = store.control(campaign)["deadline"]
    for module in ("karakana.campaigns.store", "karakana.campaigns.supervisor"):
        monkeypatch.setattr(f"{module}.time", lambda: recorded + 1)
    supervisor.supervise(store, campaign)
    assert store.claim(campaign, supervised=True) is None
    assert store.status(campaign)["state"] == "budget_exhausted"
    with pytest.raises(ValueError, match="explicit new"):
        store.supervise(campaign, seconds=None, blocked=None)
    store.supervise(campaign, seconds=30, blocked=None)
    assert store.control(campaign)["deadline"] == recorded + 31


def test_each_supervised_campaign_shares_stage_one_resource_claims(harness):
    store, campaign = enroll(harness, task("A1", "alpha", resources=["port:8000"]))
    _, other = enroll(harness, task("B1", "beta", resources=["port:8000"]))
    claim = store.claim(campaign, supervised=True)
    assert store.claim(other, supervised=True) is None
    store.recover_interrupted(claim)
    assert store.claim(other, supervised=True) is not None


def test_cancel_preserves_active_claim_until_lock_is_released(harness):
    store, campaign = enroll(harness, task("A1", "alpha"), task("A2", "alpha"))
    claim = store.claim(campaign, supervised=True)
    with supervisor._lock(supervisor._attempt_dir(store, claim) / "worker.lock"):
        store.set_control(campaign, "cancelled")
        supervisor.reconcile(store, campaign)
        assert states(store.status(campaign)) == {"A1": "running", "A2": "cancelled"}
        assert store.claim(campaign, supervised=True) is None
    supervisor.reconcile(store, campaign)
    result = store.status(campaign)
    assert result["state"] == "cancelled"
    assert [event["kind"] for event in result["inbox"]] == ["cancelled"]
    assert states(result) == {"A1": "cancelled", "A2": "cancelled"}


def test_launch_failure_leaves_a_durable_alert_and_scoped_control(harness, monkeypatch):
    store, campaign = enroll(harness, task("A1", "alpha"))
    attempted = []

    def failure(command, **kwargs):
        attempted.append(command)
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(supervisor.subprocess, "run", failure)
    with pytest.raises(ValueError, match="could not start"):
        supervisor.start_service(store, campaign)
    assert attempted[0][:2] == ["systemd-run", "--user"]
    assert "--expand-environment=no" in attempted[0]
    assert "worker" not in attempted[0]
    assert store.status(campaign)["inbox"][0]["subject"] == "launcher"


def test_old_campaign_database_upgrades_without_changing_approved_manifest(harness):
    store, campaign, manifest = prepare(harness, task("A1", "alpha"))
    store.approve(campaign, digest(manifest))
    import sqlite3
    with sqlite3.connect(store.path) as db:
        db.executescript("DROP TABLE supervised_attempts; DROP TABLE supervision; PRAGMA user_version=0;")
    reopened = CampaignStore(harness)
    assert reopened.status(campaign)["approved"]
    assert reopened.manifest(campaign) == json.loads(json.dumps(manifest))
    reopened.supervise(campaign, seconds=30, blocked=())
    assert reopened.claim(campaign, supervised=True) is not None
