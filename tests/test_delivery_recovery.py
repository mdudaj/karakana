"""Recovery tests use disposable journals and an explicit clock, never a live worker."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from karakana.campaigns.delivery import evaluate
from karakana.campaigns.delivery.recovery import Journal
from tests.test_delivery import EXAMPLE, proved, without


@pytest.fixture
def plan():
    return json.loads(EXAMPLE.read_text())


@pytest.fixture
def clock():
    return [10]


@pytest.fixture
def db(tmp_path, clock):
    return Journal(tmp_path, clock=lambda: clock[0])


def ready(plan):
    proved(plan)
    without(plan, "merge", "assembled", "ci.tests", "review")
    return plan


def observation(plan, key, **changes):
    event = {"id": key, "binding": evaluate(plan)["binding"], "key": key, "status": "pass",
             "source": "checks/result", "until": 90, "value": True, "actor": "inspector",
             "role": "human" if key == "review" else "check"}
    return event | changes


@pytest.mark.parametrize("first,second", [("review", "ci.tests"), ("ci.tests", "review")])
def test_restart_before_ci_and_deduplicated_merge(plan, db, clock, tmp_path, first, second):
    run = db.start(ready(plan))["run"]
    event = observation(plan, first)
    waiting = db.observe(run, event)
    assert waiting["next"] == "wait"
    restarted = Journal(tmp_path, clock=lambda: clock[0])
    assert restarted.observe(run, event) == waiting
    report = restarted.observe(run, observation(plan, second))
    assert report["next"] == "merge" and report["queue"] == ["merge"]
    assert "human-review" not in report["checkpoints"]
    assert restarted.observe(run, observation(plan, second)) == report
    assert db.start(plan) == report
    with pytest.raises(ValueError):
        db.observe(run, dict(event, status="fail"))
    ticket = db.claim(run, "builder")
    assert ticket["key"] == "merge"
    assert not restarted.resume(run)["queue"]
    db.begin(run, ticket["attempt"])
    done = restarted.finish(run, ticket["attempt"], "github/abc")
    assert done["next"] == "verify"
    assert restarted.finish(run, ticket["attempt"], "github/abc") == done
    last = observation(plan, "assembled")
    result = db.observe(run, last)
    assert result["ready_to_finish"] and result["notice"]
    assert restarted.observe(run, last)["notice"] == result["notice"]
    assert sum(e["action"] == "complete" for e in restarted.history(run)) == 1
    assert db.resume(run)["queue"] == []


def test_expired_unstarted_claim_reuses_operation_and_fences_owner(plan, db, clock):
    run = db.start(plan)["run"]
    old = db.claim(run, "one", lease=3)
    clock[0] += 3
    new = db.claim(run, "two")
    assert old["operation"] == new["operation"] and old["attempt"] != new["attempt"]
    with pytest.raises(ValueError):
        db.begin(run, old["attempt"])
    db.begin(run, new["attempt"])
    with pytest.raises(ValueError):
        db.finish(run, old["attempt"], "obsolete")
    result = db.finish(run, new["attempt"], "test/receipt")
    assert result["completed"] == ["A"] and result["queue"] == ["task.B"]


@pytest.mark.parametrize("resolution", ["confirmed", "absent", "unknown"])
def test_crash_between_intent_and_receipt(plan, db, clock, resolution):
    run = db.start(plan)["run"]
    ticket = db.claim(run, "worker", lease=5)
    db.begin(run, ticket["attempt"])
    clock[0] += 6
    report = db.resume(run)
    assert report["queue"] == ["task.B"]
    assert report["reconcile"] == [ticket["operation"]]
    with pytest.raises(ValueError):
        db.finish(run, ticket["attempt"], "late")
    report = db.reconcile(run, ticket["attempt"], resolution, "lookup/1")
    if resolution == "confirmed":
        assert report["completed"] == ["A"]
    elif resolution == "absent":
        retry = db.claim(run, "replacement")
        assert retry["operation"] == ticket["operation"]
        assert retry["attempt"] != ticket["attempt"]
    else:
        assert report["reconcile"] == [ticket["operation"]]
        assert "task.A" not in report["queue"]


def test_parallel_claims_are_serialized_across_process_connections(db, plan):
    run = db.start(plan)["run"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        tickets = list(pool.map(lambda name: db.claim(run, name), ["one", "two"]))
    assert {t["key"] for t in tickets} == {"task.A", "task.B"}
    second = deepcopy(plan)
    second["target"]["outcome"] = "roster-2"
    other = db.start(second)["run"]
    assert not db.resume(other)["queue"]
    for ticket in tickets:
        db.begin(run, ticket["attempt"])
        db.finish(run, ticket["attempt"], "done/" + ticket["key"])
    assert db.resume(other)["queue"] == ["task.A", "task.B"]



@pytest.mark.parametrize("state", ["cancelled", "revoked", "paused"])
def test_control_fences_ticket_and_rechecks_authority(plan, db, state):
    run = db.start(plan)["run"]
    ticket = db.claim(run, "worker")
    report = db.control(run, 1, {"state": state, "reason": "hold"})
    assert report["next"] == "hold" and not report["queue"]
    with pytest.raises(ValueError):
        db.begin(run, ticket["attempt"])
    with pytest.raises(ValueError):
        db.control(run, 1, {"state": "active", "reason": "stale"})
    if state == "paused":
        assert db.control(run, 2, {"state": "active", "reason": "resume"})["queue"]
    else:
        with pytest.raises(ValueError):
            db.control(run, 2, {"state": "active", "reason": "resume"})


def test_inflight_revocation_retains_receipt_without_reopening(plan, db):
    run = db.start(plan)["run"]
    ticket = db.claim(run, "one")
    db.begin(run, ticket["attempt"])
    stopped = db.control(run, 1, {"state": "revoked", "reason": "access"})
    assert stopped["reconcile"] == [ticket["operation"]]
    with pytest.raises(ValueError):
        db.finish(run, ticket["attempt"], "late")
    result = db.reconcile(run, ticket["attempt"], "confirmed", "provider/1")
    assert result["completed"] == ["A"] and not result["queue"] and not result["notice"]


def test_only_affect_dependent_path(plan, db):
    a, b = plan["tasks"]
    b["depends_on"] = ["A"]
    plan["tasks"].append(dict(b, id="C", repo="other", depends_on=[], resources=[]))
    run = db.start(plan)["run"]
    db.control(run, 1, {"reason": "fixture", "blocked": {"A": "fixture"}})
    t = db.claim(run, "worker")
    assert t["key"] == "task.C"
    db.begin(run, t["attempt"])
    report = db.control(run, 2, {"reason": "resolved", "blocked": {"A": None}})
    assert report["queue"] == ["task.A"]
    db.finish(run, t["attempt"], "case/c")
    t = db.claim(run, "worker")
    db.begin(run, t["attempt"])
    assert db.finish(run, t["attempt"], "case/a")["queue"] == ["task.B"]


def test_delegation_is_explicit_and_cannot_replace_human_review(plan, db):
    with pytest.raises(ValueError, match="Human"):
        db.start(plan, reviewer="reviewer")
    plan["review"] = "automated"
    run = db.start(ready(plan), reviewer="reviewer")["run"]
    db.observe(run, observation(plan, "ci.tests"))
    for actor, role in [("other", "technical"), ("reviewer", "check")]:
        with pytest.raises(ValueError):
            db.observe(run, observation(plan, "review", actor=actor, role=role))
    report = db.observe(run, observation(plan, "review", actor="reviewer", role="technical"))
    assert report["queue"] == ["merge"]
    with pytest.raises(ValueError):
        db.claim(run, "reviewer")


def test_review_cannot_be_fabricated_by_worker_or_replayed_on_changed_head(plan, db):
    run = db.start(plan)["run"]
    db.claim(run, "worker")
    with pytest.raises(ValueError):
        db.observe(run, observation(plan, "review", actor="worker"))
    with pytest.raises(ValueError):
        db.observe(run, observation(plan, "review", role="technical"))
    db.observe(run, observation(plan, "review"))
    changed = db.control(run, 1, {"head": "new", "reason": "repair"})
    assert changed["proof"]["review"]["status"] == "stale"
    with pytest.raises(ValueError):
        db.observe(run, observation(plan, "review", id="new"))
    with pytest.raises(ValueError):
        db.control(run, 2, {"reason": "extra", "grants": ["release"]})


def test_ci_expiry_before_begin(plan, db, clock):
    run = db.start(ready(plan))["run"]
    db.observe(run, observation(plan, "review"))
    db.observe(run, observation(plan, "ci.tests", until=11))
    ticket = db.claim(run, "merger")
    clock[0] = 11
    with pytest.raises(ValueError):
        db.begin(run, ticket["attempt"])
    clock[0] = 9
    with pytest.raises(ValueError, match="backwards"):
        db.resume(run)


def test_cli_restart_and_no_duplicate_notices(tmp_path, plan):
    import os
    import time

    env = dict(os.environ, PYTHONPATH=str(EXAMPLE.parents[2]))
    def command(*args):
        output = subprocess.check_output([sys.executable, "-m", "karakana", "delivery", "recovery",
                                          *args], cwd=tmp_path, env=env, text=True)
        return json.loads(output)

    ready(plan)
    now = int(time.time())
    plan.update(now=now, valid_until=now+600)
    for event in plan["events"]:
        event["until"] = now+600
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(plan))
    run = command("start", path)["run"]
    for key in ("review", "ci.tests"):
        path.write_text(json.dumps(observation(plan, key, until=now+600)))
        report = command("observe", run, path)
    assert report["queue"] == ["merge"]
    ticket = command("claim", run, "worker")
    command("begin", run, ticket["attempt"])
    command("finish", run, ticket["attempt"], "fixture/result")
    path.write_text(json.dumps(observation(plan, "assembled", until=now+600)))
    final = command("observe", run, path)
    assert final["notice"] and command("resume", run)["notice"] == final["notice"]
    assert sum(e["action"] == "complete" for e in command("history", run)) == 1
    assert (tmp_path / ".karakana/delivery/state.sqlite3").stat().st_mode & 0o077 == 0



def test_unsafe_runtime_and_other_project_are_excluded(db, tmp_path, plan):
    plan["context"]["sections"].append(dict(plan["context"]["sections"][0],
                                            project="other", id="private-other"))
    run = db.start(plan)["run"]
    assert "private-other" not in db.path.read_bytes().decode("utf8", "ignore")
    db.path.chmod(0o644)
    with pytest.raises(ValueError, match="private"):
        db.resume(run)
    other = tmp_path / "other"
    other.mkdir()
    (other / ".karakana").symlink_to(tmp_path / ".karakana")
    with pytest.raises(ValueError, match="symbolic"):
        Journal(other).start(plan)


def test_retry_exhaustion_and_shared_cost_survive_restart(plan, db, clock):
    plan["capacity"]["shared_budget"] = 2
    plan["repairs_left"] = 0
    run = db.start(plan)["run"]
    other = deepcopy(plan)
    other["target"]["outcome"] = "other"
    peer = db.start(other)["run"]
    t = db.claim(run, "w", lease=1)
    db.begin(run, t["attempt"])
    clock[0] += 2
    result = db.reconcile(run, t["attempt"], "absent", "lookup/none")
    assert "task.A" not in result["queue"] and not db.resume(peer)["queue"]
    assert db.resume(peer)["remaining_budget"] == 0


@pytest.mark.parametrize("effect", ["pr", "merge", "deployed"])
def test_reconciliation_never_repeats_target_action(plan, db, clock, effect):
    proved(plan, "release")
    after = ["pr", "ci.tests", "merge", "assembled", "deployed", "health", "recovery-drill"]
    without(plan, "review", *after[after.index(effect):])
    # For a release, first accept the reviewed head, then its integration evidence.
    if effect == "deployed":
        without(plan, "merge", "assembled")
    run = db.start(plan)["run"]
    if effect != "pr":
        db.observe(run, observation(plan, "review"))
    if effect == "deployed":
        merge = db.claim(run, "bot")
        db.begin(run, merge["attempt"])
        db.finish(run, merge["attempt"], "github/merged")
        db.observe(run, observation(plan, "assembled"))
    ticket = db.claim(run, "bot", lease=1)
    assert ticket["key"] == effect
    db.begin(run, ticket["attempt"])
    clock[0] += 2
    assert db.resume(run)["next"] == "reconcile"
    with pytest.raises(ValueError):
        db.claim(run, "bot2")
    result = db.reconcile(run, ticket["attempt"], "confirmed", "remote/receipt")
    assert effect not in result["queue"]
    assert result == db.reconcile(run, ticket["attempt"], "confirmed", "remote/receipt")
    assert result["proof"][effect]["status"] == "pass"


def test_binding_cannot_be_rewound_or_snapshot_overwritten(db, plan):
    run = db.start(plan)["run"]
    old = plan["target"]["head"]
    db.control(run, 1, {"head": "candidate-4", "reason": "repair"})
    with pytest.raises(ValueError):
        db.control(run, 2, {"head": old, "reason": "old"})
    with pytest.raises(ValueError):
        db.start(dict(plan, owner="other"))
    assert db.start(plan)["target"]["head"] == "candidate-4"


def test_private_note_reference_and_unsupported_worker_evidence(plan, db):
    run = db.start(plan)["run"]
    for key in ("task.A", "merge", "pr", "deployed"):
        with pytest.raises(ValueError):
            db.observe(run, observation(plan, key))
    result = db.observe(run, observation(plan, "ci.tests", note_ref="private-check-2",
                                          status="fail", reason="missing-tool"))
    assert "private-check-2" not in json.dumps(result)
    assert any(row["detail"].get("note_ref") == "private-check-2" for row in db.history(run))


def test_wait_wakes_on_ci_without_losing_review(db, plan, monkeypatch):
    run = db.start(ready(plan))["run"]
    db.observe(run, observation(plan, "review"))
    def during_sleep(_):
        db.observe(run, observation(plan, "ci.tests"))

    monkeypatch.setattr("karakana.campaigns.delivery.recovery.sleep", during_sleep)
    result = db.wait(run, 2)
    assert result["queue"] == ["merge"] and result["checkpoints"] == []


def test_wait_wakes_when_intent_becomes_ambiguous(db, plan, clock, monkeypatch):
    plan["strategy"] = "sequential"
    run = db.start(plan)["run"]
    t = db.claim(run, "worker", lease=3)
    db.begin(run, t["attempt"])
    monkeypatch.setattr("karakana.campaigns.delivery.recovery.sleep", lambda _: clock.__setitem__(0, 14))
    assert db.wait(run, 1)["next"] == "reconcile"


def test_sensitive_values_are_rejected_before_storage(plan, db):
    plan["journeys"]["bad"] = "password=pretend"
    with pytest.raises(ValueError, match="secret-like"):
        db.start(plan)
    del plan["journeys"]["bad"]
    run = db.start(plan)["run"]
    with pytest.raises(ValueError, match="secret-like"):
        db.observe(run, observation(plan, "ci.tests", value="token=pretend"))
    assert b"pretend" not in db.path.read_bytes()


def test_partial_receipt_cannot_be_used_by_peer_or_overwrite_approval(plan, db):
    run = db.start(plan)["run"]
    other = deepcopy(plan)
    other["target"]["project"] = "peer"
    peer = db.start(other)["run"]
    issued = db.claim(run, "worker")
    with pytest.raises(ValueError):
        db.begin(peer, issued["attempt"])
    db.begin(run, issued["attempt"])
    with pytest.raises(ValueError):
        db.reconcile(run, issued["attempt"], "absent", "test/1")
    db.finish(run, issued["attempt"], "test/2")
    with pytest.raises(ValueError):
        db.finish(run, issued["attempt"], "test/3")
