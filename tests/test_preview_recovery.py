"""Kill real processes at committed boundaries. Production has no fault injection flags."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery.commands import app
from karakana.campaigns.delivery.preview import controller, runner, supervisor
from karakana.campaigns.delivery.recovery import Journal
from tests.test_harness_checks import checkout  # noqa: F401


def inject(monkeypatch, method, *, worker=False, kill_parent=False):
    hook = f"""
from karakana.campaigns.delivery.preview.controller import PreviewJournal
import os, signal
from pathlib import Path
original = PreviewJournal.{method}
def interrupt(self, *args, **kwargs):
    result = original(self, *args, **kwargs)
    try:
        Path('stopped').touch(exist_ok=False)
    except FileExistsError:
        return result
    os.kill(os.{'getppid' if kill_parent else 'getpid'}(), signal.SIGKILL)
    return result
PreviewJournal.{method} = interrupt
"""
    if worker:
        hook = f"""
from karakana.campaigns.delivery.preview import supervisor
supervisor._BOOT = supervisor._BOOT.replace('child(*sys.argv', {hook!r} + 'child(*sys.argv')
"""
    monkeypatch.setattr(supervisor, "_BOOT", supervisor._BOOT.replace("child(*sys.argv", hook + "child(*sys.argv"))


def actions(root, run):
    return [row["action"] for row in Journal(root).history(run)]


@pytest.mark.parametrize("method,worker,parent", [
    ("claim", False, False), ("begin", True, True), ("checkpoint", True, False),
    ("finish", True, True), ("observe", False, False),
])
def test_process_replacement(tmp_path, monkeypatch, capsys, method, worker, parent):
    inject(monkeypatch, method, worker=worker, kill_parent=parent)
    run = controller.admit(tmp_path, "sequential", False, "offline-handoff")
    report = supervisor.supervise(tmp_path, run)
    assert (tmp_path / "stopped").exists() and capsys.readouterr().err.count("Replacing") == 1
    events = actions(tmp_path, run)
    assert events.count("intent") == events.count("verified") == events.count("finish") == 2
    assert events.count("complete") == 1 and events.count("expired") == int(method == "claim")
    assert events.count("observe") == len(report["trials"]["full"])
    assert report["run"] == run and report["notice"] and report["parallelism"] == 1
    assert all(row["restorations"] == 1 for row in report["trials"].values())


def test_uncertain_worker_never_replays(tmp_path, monkeypatch):
    inject(monkeypatch, "begin", worker=True)
    run = controller.admit(tmp_path, "sequential", False, "roster")
    for _ in range(2):
        with pytest.raises(runner.PreviewError, match="Uncertain trial"):
            supervisor.supervise(tmp_path, run)
    assert actions(tmp_path, run).count("intent") == 1
    assert not Journal(tmp_path).resume(run)["notice"]


def test_restart_fence_and_draft(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run = controller.admit(tmp_path, "adaptive", True, "roster")
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(lambda _: supervisor.supervise(tmp_path, run), range(2)))
    draft = tmp_path / ".karakana/delivery" / reports[0]["draft"]
    stamp = draft.stat().st_mtime_ns
    result = CliRunner().invoke(app, ["preview", "--resume", run, "--json"])
    assert result.exit_code == 0 and json.loads(result.stdout) == reports[0] == reports[1]
    assert reports[0]["parallelism"] == 2 and reports[0]["trials"]["full"]["audit"] == 1
    assert stamp == draft.stat().st_mtime_ns and json.loads(draft.read_text())["receipt"] == reports[0]["notice"]
    events = actions(tmp_path, run)
    assert events.count("intent") == 2 and events.count("complete") == 1


def test_reconcile_verified_after_lease(tmp_path, monkeypatch):
    run = controller.admit(tmp_path, "sequential", False, "roster")
    inject(monkeypatch, "checkpoint", worker=True)
    assert supervisor._launch(tmp_path, run).returncode == 75
    # Advance only the test clock beyond the original lease and inside the grant.
    journal = controller.PreviewJournal(tmp_path, clock=lambda: time.time() + 125)
    status = journal.resume(run)
    assert status["reconcile"] and not status["ready_unattended"]
    monkeypatch.setattr(controller, "PreviewJournal", lambda root: journal)
    with supervisor.fence(tmp_path, run):
        report = controller.drive(tmp_path, run, lambda attempt: controller.worker(tmp_path, run, attempt))
    events = [e["action"] for e in journal.history(run)]
    assert report["notice"] and events.count("lookup") == 1 and events.count("intent") == 2


@pytest.mark.parametrize("change", [dict(state="revoked"), dict(state="cancelled"), dict(grants=[]),
                                    dict(ready=["inputs"])])
def test_resume_rechecks_authority(tmp_path, change):
    run = controller.admit(tmp_path, "adaptive", False, "roster")
    Journal(tmp_path).control(run, 1, dict(change, reason="stop"))
    with pytest.raises(runner.PreviewError, match="stopped"):
        supervisor.supervise(tmp_path, run)
    assert "intent" not in actions(tmp_path, run)


def test_resume_rejects_stale_observer(checkout):
    run = controller.admit(checkout, "adaptive", False, "roster")
    path = checkout / "karakana/campaigns/delivery/preview/supervisor.py"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(runner.PreviewError, match="stopped"):
        supervisor.supervise(checkout, run)
    assert "intent" not in actions(checkout, run)


@pytest.mark.parametrize("kind", [
    "result", "attempt", "receipt", "missing", "learning", "notice", "lost-notice", "lost-completion",
    "lost-observation", "lost-event", "lost-history", "changed-fingerprint",
])
def test_damaged_checkpoint(tmp_path, kind):
    run = controller.run_preview(tmp_path)["run"]
    journal = Journal(tmp_path)
    with sqlite3.connect(journal.path) as db:
        state = json.loads(db.execute("SELECT state FROM runs").fetchone()[0])
        trials = state["preview"]["trials"]
        if kind == "learning":
            state["preview"]["learning"] = True
        if kind == "notice":
            db.execute("UPDATE runs SET notice='unrelated'")
        if kind == "lost-notice":
            db.execute("UPDATE runs SET notice=NULL")
        if kind == "lost-completion":
            db.execute("DELETE FROM history WHERE action='complete'")
        if kind == "lost-observation":
            db.execute("DELETE FROM observations WHERE id='launch'")
        if kind == "lost-event":
            state["plan"]["events"] = [e for e in state["plan"]["events"] if e["key"] != "launch"]
        if kind == "lost-history":
            db.execute("DELETE FROM history WHERE action='observe'")
        if kind == "changed-fingerprint":
            db.execute("UPDATE observations SET fingerprint='other' WHERE id='launch'")
        if kind == "result":
            trials["full"]["result"]["audit"] = True
        if kind == "attempt":
            trials["full"]["attempt"] = trials["targeted"]["attempt"]
        if kind == "receipt":
            db.execute("UPDATE attempts SET receipt='unrelated'")
        if kind == "missing":
            del trials["full"]
        db.execute("UPDATE runs SET state=?", (json.dumps(state),))
    before = actions(tmp_path, run).count("observe")
    assert not journal.resume(run)["notice"]
    with pytest.raises(runner.PreviewError, match="stopped"):
        supervisor.supervise(tmp_path, run)
    assert actions(tmp_path, run).count("intent") == 2
    assert actions(tmp_path, run).count("complete") == int(kind != "lost-completion")
    assert actions(tmp_path, run).count("observe") == before


@pytest.mark.parametrize("damage", [
    "DELETE FROM attempts", "UPDATE attempts SET phase='claimed'", "DELETE FROM history WHERE action='intent'",
    "UPDATE attempts SET phase='expired'", "UPDATE attempts SET operation='other'",
])
def test_intent_mismatch_stops_reclaim(tmp_path, damage):
    journal = controller.PreviewJournal(tmp_path)
    run = controller.admit(tmp_path, "sequential", False, "roster")
    ticket = journal.claim(run, "local-preview")
    journal.begin(run, ticket["attempt"])
    with sqlite3.connect(journal.path) as db:
        db.execute(damage)
    before = actions(tmp_path, run)
    with pytest.raises(runner.PreviewError, match="stopped"):
        supervisor.supervise(tmp_path, run)
    assert Journal(tmp_path).resume(run)["holds"]["all"] == "preview-evidence-changed"
    assert actions(tmp_path, run).count("intent") == before.count("intent")
    assert actions(tmp_path, run).count("claim") == 1 and "complete" not in actions(tmp_path, run)


def test_no_new_authority_or_unbounded_restarts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run = controller.admit(tmp_path, "adaptive", False, "roster")
    for opt in (["--strategy", "parallel"], ["--capability", "roster"], ["--serve"], ["--learning"]):
        assert CliRunner().invoke(app, ["preview", "--resume", run, *opt]).exit_code != 0
    with pytest.raises(runner.PreviewError, match="run ID"):
        supervisor.supervise(tmp_path, "../other")
    calls = []

    def crash(root, key):
        calls.append(key)
        return subprocess.CompletedProcess([], -9)

    monkeypatch.setattr(supervisor, "_launch", crash)
    with pytest.raises(runner.PreviewError, match="restart limit"):
        supervisor.supervise(tmp_path, run)
    assert calls == [run] * 3 and "intent" not in actions(tmp_path, run)


def test_launcher_loss(tmp_path):
    cli = [sys.executable, "-B", "-m", "karakana", "delivery", "preview", "--json"]
    env = {"PYTHONPATH": str(Path(controller.__file__).resolve().parents[4])}
    with subprocess.Popen(cli, cwd=tmp_path, env=env, stderr=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        line = process.stderr.readline().decode()
        process.kill()
        process.wait(timeout=5)
    assert line.startswith("Preview run ")
    run = line.strip().split()[-1]
    result = subprocess.run([*cli, "--resume", run], cwd=tmp_path, env=env, capture_output=True, timeout=25)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["run"] == run
    events = actions(tmp_path, run)
    assert events.count("intent") == 2 and events.count("complete") == 1


@pytest.mark.parametrize("damage", ["deleted", "changed", "duplicate"])
def test_terminal_failure_cannot_be_lost(tmp_path, damage):
    journal = controller.PreviewJournal(tmp_path)
    run = controller.admit(tmp_path, "sequential", False, "roster")
    ticket = journal.claim(run, "local-preview")
    journal.begin(run, ticket["attempt"])
    failed = journal.fail_local_preview(run, ticket["attempt"], "journey-failed")
    assert failed["proof"]["task.full"]["status"] == "fail"
    with sqlite3.connect(journal.path) as db:
        state = json.loads(db.execute("SELECT state FROM runs").fetchone()[0])
        events = state["plan"]["events"]
        if damage == "deleted":
            events.clear()
        elif damage == "changed":
            events[0].update(status="pass", value=True)
        else:
            events.append(dict(events[0], seq=2))
        db.execute("UPDATE runs SET state=?", (json.dumps(state),))
    assert Journal(tmp_path).resume(run)["holds"]["all"] == "preview-evidence-changed"
    with pytest.raises(runner.PreviewError, match="stopped"):
        supervisor.supervise(tmp_path, run)
    assert actions(tmp_path, run).count("intent") == 1 and "complete" not in actions(tmp_path, run)


@pytest.mark.parametrize("missing", ["monitor", "recovery"])
def test_readiness_withdrawal_hides_completion(tmp_path, missing):
    report = controller.run_preview(tmp_path)
    journal = Journal(tmp_path)
    run = report["run"]
    ready = [key for key in ("inputs", "monitor", "recovery") if key != missing]
    held = journal.control(run, 1, dict(ready=ready, reason="pause"))
    assert held["next"] == "hold" and held["wake_on"] == [missing] and not held["notice"]
    assert not journal.resume(run)["ready_to_finish"]
    with pytest.raises(runner.PreviewError, match="stopped"):
        supervisor.supervise(tmp_path, run)
    restored = journal.control(run, 2, dict(ready=ready + [missing], reason="available"))
    assert restored["notice"] == report["notice"] and actions(tmp_path, run).count("complete") == 1


@pytest.mark.parametrize("damage", [
    "repairs", "revoked", "grant", "readiness", "generation", "missing-control", "missing-start",
    "spent", "blocker", "strategy", "expires", "managed",
])
def test_plan_must_match_admission_and_controls(tmp_path, damage):
    journal = controller.PreviewJournal(tmp_path)
    run = controller.admit(tmp_path, "sequential", False, "roster")
    if damage in ("repairs", "expires"):
        ticket = journal.claim(run, "local-preview")
        if damage == "repairs":
            journal.begin(run, ticket["attempt"])
            journal.fail_local_preview(run, ticket["attempt"], "journey-failed")
    else:
        change = {"revoked": dict(state="revoked"), "grant": dict(grants=[]),
                  "readiness": dict(ready=["inputs"]), "blocker": dict(blocked={"full": "hold"})}
        journal.control(run, 1, dict(change.get(damage, {}), reason="stop"))
    with sqlite3.connect(journal.path) as db:
        state = json.loads(db.execute("SELECT state FROM runs").fetchone()[0])
        plan = state["plan"]
        if damage == "repairs":
            plan["repairs_left"] = 1
        if damage == "revoked":
            plan["state"] = "active"
        if damage == "grant":
            plan["grants"] = ["preview"]
        if damage == "readiness":
            plan["ready"] = ["inputs", "monitor", "recovery"]
        if damage == "generation":
            state["generation"] = 1
        if damage == "spent":
            state["prior_spend"] += 1
        if damage == "managed":
            state["managed_preview"] = False
        if damage == "blocker":
            del plan["tasks"][0]["blocked"]
        if damage == "strategy":
            plan["strategy"] = "parallel"
        if damage == "expires":
            db.execute("UPDATE attempts SET expires=expires+60")
        if damage.startswith("missing-"):
            db.execute("DELETE FROM history WHERE action=?", (damage.removeprefix("missing-"),))
        db.execute("UPDATE runs SET state=?", (json.dumps(state),))
    assert Journal(tmp_path).resume(run)["holds"]["all"] == "preview-evidence-changed"
    with pytest.raises(runner.PreviewError):
        supervisor.supervise(tmp_path, run)
    assert actions(tmp_path, run).count("intent") == int(damage == "repairs")
    assert "complete" not in actions(tmp_path, run)
