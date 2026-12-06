import json

import pytest

from karakana.campaigns import supervisor
from karakana.campaigns.manifest import build_manifest, digest
from karakana.campaigns.store import CampaignStore
from tests.test_campaigns import harness, proposal, task  # noqa: F401


def research_task():
    return task("A1", "alpha", actions=["assess"],
                checklist={"sources": "Check primary evidence", "findings": "Record findings for discussion"})


def prepare_mode(root, mode):
    sealed = build_manifest(root, {**proposal(research_task()), "mode": mode})
    store = CampaignStore(root)
    campaign_id = store.plan(sealed)
    return store, campaign_id, sealed


def test_mode_is_sealed_and_implementation_needs_its_own_approval(harness):  # noqa: F811
    store, research, assessment = prepare_mode(harness, "research")
    _, implementation, delivery = prepare_mode(harness, "implementation")
    assert research != implementation
    store.approve(research, digest(assessment))
    assert not store.status(implementation)["approved"]
    with pytest.raises(ValueError, match="exact manifest digest"):
        store.approve(implementation, digest(assessment))
    assert assessment["tasks"] == delivery["tasks"]


@pytest.mark.parametrize("actions", [["edit"], ["assess", "test"], ["publish"]])
def test_research_rejects_non_assessment_actions(harness, actions):  # noqa: F811
    pending = proposal(task("A1", "alpha", actions=actions))
    with pytest.raises(ValueError, match="approved actions for research mode are assess"):
        build_manifest(harness, {**pending, "mode": "research"})


@pytest.mark.parametrize(("mode", "outcome", "notice"), [
    ("research", "discussion_ready", "Findings are ready for discussion."),
    ("implementation", "delivery_review_ready", "The group is ready for delivery review."),
])
def test_supervised_mode_routes_checked_results_to_the_right_notice(harness, mode, outcome, notice):  # noqa: F811
    store, campaign_id, sealed = prepare_mode(harness, mode)
    store.approve(campaign_id, digest(sealed))
    store.supervise(campaign_id, seconds=30, blocked=())
    assert store.status(campaign_id)["review_outcome"] is None
    supervisor.supervise(store, campaign_id)
    result = store.status(campaign_id)
    assert result["mode"] == mode and result["review_outcome"] == outcome
    assert result["state"] == "simulation_complete"
    assert [event["kind"] for event in result["inbox"]] == ["simulation_complete"]
    assert notice in result["inbox"][0]["detail"]


def test_wrong_mode_or_incomplete_receipt_cannot_complete_research(harness):  # noqa: F811
    store, campaign_id, sealed = prepare_mode(harness, "research")
    store.approve(campaign_id, digest(sealed))
    store.supervise(campaign_id, seconds=30, blocked=())
    claim = store.claim(campaign_id, supervised=True)
    location = supervisor._attempt_dir(store, claim)
    supervisor._write_receipt(location, claim, mode="implementation", issue=None,
                              checks={"sources": True, "findings": True})
    supervisor.reconcile(store, campaign_id)
    result = store.status(campaign_id)
    assert result["review_outcome"] is None
    assert [event["kind"] for event in result["inbox"]] == ["needs_decision"]


def test_partial_research_checklist_produces_only_a_decision(harness):  # noqa: F811
    store, campaign_id, sealed = prepare_mode(harness, "research")
    store.approve(campaign_id, digest(sealed))
    claim = store.claim(campaign_id)
    store.finish(claim, checks={"sources": True})
    result = store.status(campaign_id)
    assert result["review_outcome"] is None
    assert result["state"] == "needs_decision"
    assert [event["kind"] for event in result["inbox"]] == ["needs_decision"]


def test_legacy_mode_and_receipt_preserve_the_original_approval(harness):  # noqa: F811
    legacy = build_manifest(harness, proposal(task("A1", "alpha")))
    legacy.pop("mode")
    legacy["version"] = 1
    approved = digest(legacy)
    store = CampaignStore(harness)
    campaign_id = store.plan(legacy)
    store.approve(campaign_id, approved)
    store.supervise(campaign_id, seconds=30, blocked=())
    claim = store.claim(campaign_id, supervised=True)
    receipt_path = supervisor._attempt_dir(store, claim) / "receipt.json"
    receipt_path.write_text(json.dumps({
        "campaign": campaign_id, "attempt": claim.attempt, "task": "A1",
        "issue": None, "checks": {"verify": True},
    }))
    supervisor.reconcile(store, campaign_id)
    result = store.status(campaign_id)
    assert result["approved"] and result["digest"] == approved
    assert result["mode"] == "implementation"
    assert result["review_outcome"] == "delivery_review_ready"
