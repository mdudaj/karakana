"""Staged release checks use the M5 journal, no release provider or real deployment."""

import json
from pathlib import Path
import time

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery.commands import app
from karakana.campaigns.delivery.preview import runner
from karakana.campaigns.delivery.release import controller, stage
from karakana.campaigns.supervisor import _lock
from tests.test_delivery_integration import host, trial  # noqa: F401


@pytest.fixture
def plan(host, monkeypatch):
    host.publish()
    host.apply()
    host.publish()
    result = host.apply()

    def git(root, *args):
        if args[-1] == host.tip:
            return ("c" * 40 + " " + "1" * 40).encode()
        if args[-1] == "1" * 40:
            return b"a" * 40
        return runner.assets()[Path(args[-1]).name]

    monkeypatch.setattr(controller, "_git", git)
    host.now = int(time.time())
    return dict(mode="release", environment="roster-disposable", owner="test", group="roster",
                run="exercise-1", grant="qualify-and-restore", candidate=host.tip,
                rollback="1" * 40, notice=result["notice"], window=2, valid_until=host.now + 300)


def events(host):
    return [r["detail"]["event"] for r in host.journal.history(host.run) if r["action"] == "release"]


def inspect(host, plan):
    return controller.release(host.root, plan, clock=host.journal.clock)["approval"]


def run(host, plan, **kwargs):
    return controller.release(host.root, plan, apply=inspect(host, plan), clock=host.journal.clock, **kwargs)


@pytest.mark.parametrize(("key", "value"), [
    ("environment", "staging"), ("grant", "release"), ("mode", "integrate"), ("owner", ""),
    ("window", 1), ("window", 61), ("window", True), ("valid_until", 1),
    ("notice", "f" * 64), ("group", "another"), ("candidate", "e" * 40), ("rollback", "f" * 40),
    ("learning", True), ("command", "deploy"), ("candidate", "--help"),
])
def test_invalid_or_unverified_plan_never_stages(host, plan, key, value):
    plan[key] = value
    with pytest.raises(ValueError):
        run(host, plan)
    assert not events(host)


@pytest.mark.parametrize("prefix", ["a", "c", "2"])
def test_substituted_rollback_candidate_or_tree(host, plan, monkeypatch, prefix):
    git = controller._git

    def substitute(root, *args):
        return b"wrong" if args[-1].startswith(prefix * 40) else git(root, *args)

    monkeypatch.setattr(controller, "_git", substitute)
    with pytest.raises(ValueError):
        run(host, plan)
    assert not events(host)


def test_no_effect_until_approved_and_exclusive(host, plan):
    approval = inspect(host, plan)
    with pytest.raises(ValueError, match="digest"):
        controller.release(host.root, dict(plan, owner="other"), apply=approval)
    with pytest.raises(ValueError, match="grant"):
        run(host, plan, guard=lambda: False)
    with _lock(host.root / ".karakana/delivery/release.lock"):
        with pytest.raises(ValueError, match="active"):
            run(host, plan)
    assert not events(host)


def test_real_cli_qualification_replay_and_no_optional_learning(host, plan, monkeypatch):
    monkeypatch.chdir(host.root)
    path = host.root / "plan.json"
    path.write_text(json.dumps(plan))
    cli = CliRunner()
    args = ["release", str(path), "--json"]
    local = cli.invoke(app, args)
    assert local.exit_code == 0 and not events(host)
    args += ["--apply", json.loads(local.stdout)["approval"]]
    result = cli.invoke(app, args)
    assert result.exit_code == 0, result.output
    receipt = json.loads(result.stdout)
    assert receipt["status"] == "qualified" and receipt["recovery"] == "verified"
    assert receipt["health"]["elapsed_ms"] >= 2000 and receipt["health"]["samples"] >= 2
    assert receipt["journey"]["retry"] == 11 and receipt["journey"]["audit"] == 1
    assert cli.invoke(app, args).stdout == result.stdout
    host.now = int(time.time())
    assert events(host) == ["intent", "receipt"]
    assert not any(x["action"].startswith("proposal") for x in host.journal.history(host.run))
    with pytest.raises(ValueError, match="run name"):
        run(host, dict(plan, window=3))


@pytest.mark.parametrize(("fault", "stage_name", "recovery"), [
    ("baseline", "baseline", "unavailable"), ("candidate", "candidate", "restored"),
    ("corrupt", "restore", "failed"), ("observation", "observation", "restored"),
    ("both", "observation", "failed"),
])
def test_real_staged_faults_never_qualify(host, plan, monkeypatch, fault, stage_name, recovery):
    exercise = runner.exercise
    probe = stage._probe
    paths = []

    def fail_trial(root, *args, **kwargs):
        paths.append(root)
        if root.name == fault:
            raise runner.PreviewError("private row")
        return exercise(root, *args, **kwargs)

    def fail_probe(root, *args):
        paths.append(root)
        if (fault == "both" and len(paths) >= 4) or (root.name == "candidate" and fault == "observation"):
            raise OSError("private row")
        return probe(root, *args)

    if fault == "corrupt":
        monkeypatch.setattr(stage.shutil, "copyfile", lambda src, dst: dst.write_bytes(b"corrupt"))
    monkeypatch.setattr(runner, "exercise", fail_trial)
    monkeypatch.setattr(stage, "_probe", fail_probe)
    result = run(host, plan)
    assert (result["status"], result["stage"], result["recovery"]) == ("stopped", stage_name, recovery)
    assert all(not path.exists() for path in paths)
    assert "private row" not in json.dumps(host.journal.history(host.run))
    assert run(host, plan) == result
    assert events(host) == ["intent", "receipt"]


def test_crash_after_intent_restarts_only_isolated_work(host, plan, monkeypatch):
    def interrupt(*args):
        assert events(host) == ["intent"]
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(stage, "qualify", interrupt)
        with pytest.raises(KeyboardInterrupt):
            run(host, plan)
    monkeypatch.setattr(stage, "qualify", lambda *args: dict(status="stopped"))
    assert run(host, plan)["status"] == "stopped"
    assert events(host) == ["intent", "receipt"]


@pytest.mark.parametrize("when", ["before-start", "during-probe", "before-receipt"])
def test_withdrawal_always_fences_completion(host, plan, monkeypatch, when):
    allowed = True

    def qualify(builds, window, check):
        nonlocal allowed
        if when == "before-start":
            allowed = False
            check()
        elif when == "during-probe":
            host.now = plan["valid_until"]
            check()
        allowed = False
        return dict(status="qualified", recovery="verified")

    monkeypatch.setattr(stage, "qualify", qualify)
    receipt = run(host, plan, guard=lambda: allowed)
    assert receipt["status"] == "stopped" and receipt["stage"] == "authority"
    assert events(host) == ["intent", "receipt"]


def test_missed_probe_deadline_triggers_real_restore(host, plan, monkeypatch):
    from types import SimpleNamespace
    times = iter([0, 0.1, 2.2])
    monkeypatch.setattr(stage, "time", SimpleNamespace(monotonic=lambda: next(times), sleep=lambda t: None))
    result = run(host, plan)
    assert result["stage"] == "observation" and result["recovery"] == "restored"


def test_cli_rejects_duplicate_fields_without_echo(host, plan, monkeypatch):
    monkeypatch.chdir(host.root)
    path = host.root / "plan.json"
    path.write_text('{"grant":"sensitive","grant":"other"}')
    result = CliRunner().invoke(app, ["release", str(path)])
    assert result.exit_code == 2 and "sensitive" not in result.output
    assert not events(host)


def test_withdrawal_during_restore_blocks_final_restart(host, plan, monkeypatch):
    original = stage._probe
    allowed = True
    probes = []

    def withdraw(root, *args):
        nonlocal allowed
        original(root, *args)
        probes.append(root)
        allowed = False

    monkeypatch.setattr(stage, "_probe", withdraw)
    result = run(host, plan, guard=lambda: allowed)
    assert result["stage"] == "authority" and result["recovery"] == "withheld"
    assert len(probes) == 1 and not probes[0].exists()


def test_cli_deleted_plan_during_trial_stops_before_second_launch(host, plan, monkeypatch):
    monkeypatch.chdir(host.root)
    path = host.root / "plan.json"
    path.write_text(json.dumps(plan))
    original = runner.inspect_database
    visits = []
    requests_after_withdrawal = []
    request = runner.request

    def watch(port, endpoint, *args):
        if not path.exists():
            requests_after_withdrawal.append(endpoint)
        return request(port, endpoint, *args)

    monkeypatch.setattr(runner, "request", watch)

    def withdraw(root, expected):
        if not visits:
            path.unlink()
        visits.append(root)
        return original(root, expected)

    monkeypatch.setattr(runner, "inspect_database", withdraw)
    result = CliRunner().invoke(app, ["release", str(path), "--apply", inspect(host, plan), "--json"])
    assert result.exit_code == 3 and json.loads(result.stdout)["stage"] == "authority"
    assert {p.name for p in visits} == {"baseline"}
    assert not requests_after_withdrawal


def test_probe_withdrawal_after_first_read_never_posts(host, plan, monkeypatch):
    allowed = True
    requests = []
    request = runner.request
    probe = stage._probe

    def withdraw(port, endpoint, *args):
        nonlocal allowed
        requests.append(endpoint)
        allowed = False
        return request(port, endpoint, *args)

    def watch(*args):
        with monkeypatch.context() as patch:
            patch.setattr(runner, "request", withdraw)
            return probe(*args)

    monkeypatch.setattr(stage, "_probe", watch)
    result = run(host, plan, guard=lambda: allowed)
    assert result["stage"] == "authority"
    assert requests == ["/roster"]


@pytest.mark.parametrize("download", ["/corrected.csv", "/invalid.csv"])
@pytest.mark.parametrize("fault", ["status", "body"])
def test_invalid_download_never_qualifies(host, plan, monkeypatch, download, fault):
    original = runner.request

    requests = []

    def broken(port, endpoint, *args):
        requests.append(endpoint)
        status, body = original(port, endpoint, *args)
        if endpoint != download:
            return status, body
        return (500, body) if fault == "status" else (status, b"wrong roster")

    monkeypatch.setattr(runner, "request", broken)
    result = run(host, plan)
    assert result["status"] == "stopped" and result["stage"] == "baseline"
    # A later import failure cannot stand in for rejecting a bad download.
    assert requests[-1] == download


def test_expiry_before_receipt_preserves_actual_recovery(host, plan, monkeypatch):
    def recovered(*args):
        host.now = plan["valid_until"]
        return dict(status="stopped", stage="observation", recovery="restored")

    monkeypatch.setattr(stage, "qualify", recovered)
    result = run(host, plan)
    assert result["stage"] == "observation" and result["recovery"] == "restored"
    assert result["authority"] == "withdrawn-or-expired"


def test_expiry_after_verified_drill_stops_before_observation(host, plan, monkeypatch):
    restore = stage._restore

    def expire_after_restore(*args):
        restore(*args)
        host.now = plan["valid_until"]

    monkeypatch.setattr(stage, "_restore", expire_after_restore)
    approval = inspect(host, plan)
    result = run(host, plan)
    assert result["status"] == "stopped" and result["stage"] == "authority"
    assert result["recovery"] == "verified" and "health" not in result
    assert controller.release(host.root, plan, apply=approval, clock=host.journal.clock) == result
