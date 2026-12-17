"""Preview acceptance uses real binaries, a fresh journal and a closed set of observers."""

import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery.commands import app
from karakana.campaigns.delivery.preview import catalog, controller, offline, runner
from karakana.campaigns.delivery.recovery import Journal
from karakana.harness.checks import fingerprint
from tests import handoff_contract
from tests.test_harness_checks import checkout  # noqa: F401

PREVIEW = Path("karakana/campaigns/delivery/preview")
OFFLINE = "offline-handoff"


def test_frozen_transfer_contract(tmp_path):
    result = handoff_contract.exercise(Path(offline.__file__).with_name("seal.py"), tmp_path)
    assert result["extra_changed_missing"] and result["gnu_interop"] and result["refusals"]


@pytest.mark.parametrize("capability,strategy,width", [("roster", "adaptive", 2),
                                                        (OFFLINE, "adaptive", 2), (OFFLINE, "sequential", 1)])
def test_reviewed_preview(tmp_path, monkeypatch, capability, strategy, width):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["preview", "--capability", capability, "--strategy", strategy, "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert report["capability"] == capability and report["parallelism"] == width
    assert report["trials"]["full"] == report["trials"]["targeted"]
    trial = report["trials"]["targeted"]
    assert trial["lost_response"] and trial["handoff"] and trial["denial"]
    if capability == OFFLINE:
        assert trial["files"] == 4 and trial["restorations"] == 1 and trial["interop"]
        assert trial["extra"] and trial["missing"] and trial["changed"]
    else:
        assert trial["audit"] == 1 and trial["corrected"] == trial["restart"] == 11
    journal = Journal(tmp_path)
    state = journal.resume(report["run"])
    assert state["ready_to_finish"] and state["notice"] == report["notice"]
    assert state["target"]["head"] == report["candidate"] and state["target"]["base"] == report["verifier"]
    assert state["binding"] == report["binding"] and not state["checkpoints"]
    assert all(v["status"] == "pass" for v in state["proof"].values())
    assert sum(e["action"] == "complete" for e in journal.history(report["run"])) == 1
    assert not list(tmp_path.rglob("trusted"))


def test_one_write_per_interrupted_trial(tmp_path, monkeypatch):
    calls = []
    original = offline._run

    def record(root, args, code=0, *rest):
        if "create" in args and str(args[-1]).endswith("/trusted"):
            calls.append((root, code))
        return original(root, args, code, *rest)
    monkeypatch.setattr(offline, "_run", record)
    controller.run_preview(tmp_path, capability=OFFLINE)
    assert len(calls) == 2 and calls[0][0] != calls[1][0] and all(code == 73 for _, code in calls)


def test_missing_extra_file_check_blocks_completion(checkout):
    before = fingerprint(checkout)
    path = checkout / PREVIEW / "seal.py"
    path.write_text(path.read_text().replace("extra = actual.keys() - expected.keys()", "extra = set()"))
    assert before != fingerprint(checkout)
    failed = subprocess.run([sys.executable, "-B", "-m", "karakana", "delivery", "preview",
                             "--capability", OFFLINE, "--strategy", "sequential", "--json"],
                            cwd=checkout, capture_output=True, timeout=25, env={"PYTHONPATH": str(checkout)})
    assert failed.returncode == 1 and b"extra" in failed.stderr
    journal = Journal(checkout)
    with sqlite3.connect(journal.path) as db:
        run, = db.execute("SELECT id FROM runs").fetchone()
        assert db.execute("SELECT count(*) FROM history WHERE action='complete'").fetchone()[0] == 0
    assert not journal.resume(run)["ready_to_finish"]


@pytest.mark.parametrize("name", ["seal.py", "offline.py", "catalog.py"])
def test_stale_preview_is_held(checkout, name):
    result = controller.run_preview(checkout, capability=OFFLINE)
    path = checkout / PREVIEW / name
    path.write_bytes(path.read_bytes() + b"\n")
    stale = Journal(checkout).resume(result["run"])
    assert stale["next"] == "hold" and stale["wake_on"] == ["repeat-preview"]
    assert not stale["ready_to_finish"] and not stale["notice"]
    with pytest.raises(runner.PreviewError, match="differs"):
        controller.run_preview(checkout, capability=OFFLINE)


@pytest.mark.parametrize("damage", ["source", "recipient", "denied"])
def test_unknown_repair_is_held(tmp_path, damage):
    source, recipient = tmp_path / "sender", tmp_path / "recipient"
    for folder in (source, recipient):
        for name, value in offline.SAMPLE.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
    trusted = offline._reference(source)
    damaged = recipient / "brief final.txt"
    damaged.write_bytes(b"damaged\n")
    if damage == "source":
        (source / "brief final.txt").write_bytes(b"unknown")
    elif damage == "recipient":
        (recipient / ".note").write_bytes(b"unknown")

    def check():
        runner.require(damage != "denied", "No authority")

    with pytest.raises(runner.PreviewError):
        offline._restore(source, recipient, trusted, check)
    assert damaged.read_bytes() == b"damaged\n"


def test_local_executor_and_receipt_ownership(tmp_path):
    _, product, observer = catalog.OFFLINE.inputs(tmp_path)
    plan = controller._plan(catalog.OFFLINE, "adaptive", product, observer)
    journal = Journal(tmp_path)
    with pytest.raises(ValueError, match="managed capability"):
        journal.start(plan)
    status = controller.PreviewJournal(tmp_path).start(plan)
    assert status["ready_unattended"] and status["checkpoints"] == []
    with pytest.raises(ValueError, match="built-in"):
        journal.claim(status["run"], "other")
    with pytest.raises(ValueError, match="built-in"):
        journal.observe(status["run"], dict(id="fake", actor="fake", role="check", key="launch",
                        source="manual", value=True, status="pass", until=plan["valid_until"], binding=status["binding"]))
    held = journal.control(status["run"], 1, {"state": "revoked", "reason": "stop"})
    assert held["holds"]["all"] == "revoked" and not held["queue"] and not held["ready_unattended"]


def test_unsupported_capability_options_never_start(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for args in (["not-a-runner"], [OFFLINE, "--serve"], [OFFLINE, "--learning"]):
        result = CliRunner().invoke(app, ["preview", "--capability", *args])
        assert result.exit_code != 0
    assert not (tmp_path / ".karakana").exists()


def test_wrong_observation_type_is_rejected(tmp_path, monkeypatch):
    real = offline.exercise

    def wrong(*args, **kwargs):
        return real(*args, **kwargs) | {"restorations": True}

    monkeypatch.setattr(offline, "exercise", wrong)
    with pytest.raises(runner.PreviewError, match="incomplete"):
        controller.run_preview(tmp_path, "sequential", capability=OFFLINE)


def test_dash_is_gnu_stdin_only_at_root(tmp_path):
    script = Path(offline.__file__).with_name("seal.py")
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "-").write_bytes(b"not stdin")
    target = tmp_path / "list"
    cmd = [sys.executable, "-I", script]
    invalid = subprocess.run([*cmd, "create", folder, target], capture_output=True, timeout=10)
    assert invalid.returncode == 2 and not target.exists()
    (folder / "-").rename(folder / "-data")
    (folder / "sub").mkdir()
    (folder / "sub/-").write_bytes(b"nested")
    target.write_text("0" * 64 + "  -\n")
    invalid = subprocess.run([*cmd, "verify", folder, target], capture_output=True, timeout=10)
    assert invalid.returncode == 2
    target.unlink()
    subprocess.run([*cmd, "create", folder, target], check=True, timeout=10)
    subprocess.run(["sha256sum", "--strict", "--check", target], cwd=folder,
                   stdin=subprocess.DEVNULL, check=True, timeout=10)


def test_withdrawal_before_repair_stops_trial(tmp_path, monkeypatch):
    restore = offline._restore
    journal = Journal(tmp_path)
    runs = []

    def withdraw(source, recipient, trusted, check):
        with sqlite3.connect(journal.path) as db:
            run, = db.execute("SELECT id FROM runs").fetchone()
        runs.append(run)
        journal.control(run, 1, {"state": "revoked", "reason": "stop"})
        restore(source, recipient, trusted, check)

    monkeypatch.setattr(offline, "_restore", withdraw)
    with pytest.raises(runner.PreviewError, match="stopped"):
        controller.run_preview(tmp_path, "sequential", capability=OFFLINE)
    report = journal.resume(runs[0])
    assert report["holds"]["all"] == "revoked" and not report["notice"] and not report["outstanding"]


def test_extra_probe_cannot_hide_other_changes(tmp_path):
    files, _, _ = catalog.OFFLINE.inputs(tmp_path)
    files["seal.py"] = files["seal.py"].replace(
        b"if missing or extra or changed:",
        b'if extra:\n                (root / "caf\\u00e9").write_bytes(b"unexpected")\n'
        b'            if missing or extra or changed:')
    with pytest.raises(runner.PreviewError, match="Unexpected recipient change"):
        offline.exercise(tmp_path, files, {"policy": "", "transfer": ""}, check=lambda: None)


@pytest.mark.parametrize("cache", ["loaded", "bytecode"])
def test_observer_must_match_executing_code(checkout, cache):
    import os

    path = checkout / PREVIEW / "offline.py"
    original = path.read_bytes()
    changed = original.replace(b'"transfer" in context', b'"required" in context')
    assert changed != original and len(changed) == len(original)
    env = {"PYTHONPATH": str(checkout)}
    preload = "from karakana.campaigns.delivery.preview import controller\n"
    if cache == "bytecode":
        subprocess.run([sys.executable, "-c", preload], cwd=checkout, env=env, timeout=15, check=True)
        stamp = path.stat().st_mtime_ns
        path.write_bytes(changed)
        os.utime(path, ns=(stamp, stamp))
    else:
        preload += f"from pathlib import Path\nPath({str(path)!r}).write_bytes({changed!r})\n"
    result = subprocess.run([sys.executable, "-c", preload + """
from pathlib import Path
controller.run_preview(Path.cwd(), capability='offline-handoff')
"""], cwd=checkout, env=env, timeout=25, capture_output=True)
    assert result.returncode != 0 and b"observer source" in result.stderr
    assert not (checkout / ".karakana/delivery/state.sqlite3").exists()
