"""Black-box runtime diagnosis and private trace lifecycle."""

from concurrent.futures import ThreadPoolExecutor
import json
import time

import pytest
from typer.testing import CliRunner

from karakana.harness.commands import app
from karakana.harness.diagnostics import controller, store
from tests.test_harness_checks import checkout  # noqa: F401


def cli(*args, code=0):
    result = CliRunner().invoke(app, [*args, "--json"])
    assert result.exit_code == code, result.output
    return json.loads(result.stdout)


def test_diagnose_reproduce_and_control(checkout):
    first = cli("diagnose", "--fault", "viewer-leak", code=1)
    assert first["completed"] == ["baseline", "restore", "retry"]
    assert first["first_failure"] == dict(phase="upgrade", role="viewer", http=200, step="roster",
                                          finding="viewer privacy")
    assert "events" not in first
    trace = cli("trace", first["run"])
    assert trace["metrics"]["denials"] == 6
    assert trace["metrics"]["launches"] == 4
    assert trace["metrics"]["failures"] == 1
    assert trace["metrics"]["requests"] == sum(bool(e["http"]) for e in trace["events"])
    assert set(trace["metrics"]["phase_ms"]) == {"baseline", "upgrade", "restore", "retry"}
    assert all(event["ms"] >= 0 for event in trace["events"])
    assert all(not event["finding"] for event in trace["events"] if event["http"] in (403, 409))
    again = cli("diagnose", "--reproduce", first["run"], code=1)
    assert again["comparison"] == "reproduced" and again["first_failure"] == first["first_failure"]
    control = cli("diagnose", "--verify", first["run"])
    assert control["comparison"] == "control" and control["status"] == "passed"
    assert control["fault"] is None and control["parent"] == again["parent"] == first["run"]
    assert len({r["run"] for r in (first, again, control)}) == 3
    assert cli("trace", first["run"]) == trace


def test_locate_and_recheck_real_change(checkout):
    path = checkout / "karakana/campaigns/delivery/preview/roster_v2.py"
    original = path.read_text()
    path.write_text(original.replace("dict(sorted(totals.items()))", "{}"))
    failed = cli("diagnose", code=1)
    assert failed["fault"] is None and failed["first_failure"]["finding"] == "coordinator roster"
    assert failed["completed"] == ["baseline", "restore"]
    path.write_text(original)
    with pytest.raises(ValueError, match="checkout changed"):
        controller.diagnose(checkout, reproduce=failed["run"])
    verified = cli("diagnose", "--verify", failed["run"])
    assert verified["comparison"] == "changed-build" and verified["first_failure"] is None
    assert verified["fingerprint"] != failed["fingerprint"]
    assert verified["contract"] == failed["contract"]
    (checkout / "tests/roster_contract.py").write_text("changed")
    with pytest.raises(ValueError, match="fixture changed"):
        controller.diagnose(checkout, verify=failed["run"])


def test_concurrent_faults_do_not_mix(checkout):
    faults = {"wrong-receipt": "retry receipt", "changed-row": "stored people"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(lambda fault: controller.diagnose(checkout, fault=fault), faults))
    assert reports[0]["run"] != reports[1]["run"]
    for report in reports:
        trace = cli("trace", report["run"])
        assert trace["first_failure"]["finding"] == faults[report["fault"]]
        assert trace["metrics"]["failures"] == 1
        assert reports[1]["run"] not in json.dumps(trace) or report == reports[1]


def test_no_raw_payloads_or_exception_text(checkout, monkeypatch):
    secret = "private-value-9d340bb1"
    monkeypatch.setenv("PRIVATE_TEST", secret)
    path = checkout / "tests/roster_contract.py"
    path.write_text(path.read_text().replace("def database(root):", f'def database(root):\n    raise ValueError("{secret}")'))
    result = cli("diagnose", code=1)
    trace = cli("trace", result["run"])
    assert trace["first_failure"]["step"] == "database"
    assert trace["first_failure"]["finding"] == "runtime"
    directory = checkout / ".karakana/diagnostics"
    assert directory.stat().st_mode & 0o077 == 0
    record, = directory.iterdir()
    assert record.stat().st_mode & 0o077 == 0
    for text in (json.dumps(trace), record.read_text()):
        for value in (secret, "Traceback", "K001", "Field", "upgrade-receipt", "127.0.0.1", str(checkout)):
            assert value not in text


def record():
    return dict(created_ns=time.time_ns(), fingerprint="a"*64, contract="b"*64, elapsed_ms=1,
                parent=None, comparison=None, fault=None, events=[controller._failure("timeout")])


def test_retention_and_id_binding(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "LIMIT", 2)
    ids = [store.save(tmp_path, record()) for _ in range(3)]
    directory = tmp_path / ".karakana/diagnostics"
    assert len(list(directory.iterdir())) == 2
    with pytest.raises(FileNotFoundError):
        store.load(tmp_path, ids[0])
    target = directory / (ids[2] + ".json")
    target.write_bytes((directory / (ids[1] + ".json")).read_bytes())
    with pytest.raises(ValueError):
        store.load(tmp_path, ids[2])
    monkeypatch.setattr(store, "LIFETIME", 1)
    with pytest.raises(ValueError):
        store.load(tmp_path, ids[1])
    store.save(tmp_path, record())
    assert len(list(directory.iterdir())) == 1


@pytest.mark.parametrize("fault", ["extra", "role", "finding", "oversized", "empty", "forged"])
def test_store_rejects_arbitrary_metadata(tmp_path, fault):
    item = record()
    event = item["events"][0]
    if fault == "oversized":
        item["events"] *= 101
    elif fault == "empty":
        item["events"] = []
    elif fault == "forged":
        event.update(finding=None, step="finish")
    else:
        event[fault] = "sensitive"
    with pytest.raises(ValueError):
        store.save(tmp_path, item)


@pytest.mark.parametrize("name", ["latest", "..", "f" * 31, "f" * 33, "f" * 32 + "/../x"])
def test_explicit_id_only(tmp_path, name):
    with pytest.raises(ValueError):
        store.load(tmp_path, name)


def test_unsafe_storage(tmp_path):
    run = store.save(tmp_path, record())
    path = tmp_path / ".karakana/diagnostics" / (run + ".json")
    path.chmod(0o644)
    with pytest.raises(ValueError):
        store.load(tmp_path, run)
    path.chmod(0o600)
    other = tmp_path / "other"
    path.rename(other)
    path.symlink_to(other)
    with pytest.raises(ValueError):
        store.load(tmp_path, run)
    with pytest.raises(ValueError):
        store.save(tmp_path, record())
    assert other.exists()


def test_malformed_cli_input_fails_closed(checkout):
    for args in (["trace", "latest"], ["diagnose", "--fault", "secret"],
                 ["diagnose", "--fault", "wrong-groups", "--verify", "invalid"]):
        result = CliRunner().invoke(app, args)
        assert result.exit_code == 2 and "secret" not in result.output
    assert not (checkout / ".karakana/diagnostics").exists()


@pytest.mark.parametrize("fault", ["timeout", "partial", "empty"])
def test_incomplete_observations_never_pass(checkout, monkeypatch, fault):
    import subprocess
    from pathlib import Path

    def simulate(cmd, **kwargs):
        if fault == "timeout":
            raise subprocess.TimeoutExpired(cmd, 45)
        if fault == "partial":
            events = [dict(phase=phase, step="finish", finding=None, http=0, role=None, ms=1)
                      for phase in ("baseline", "upgrade", "restore", "retry")]
            Path(cmd[-2]).write_text(json.dumps(events))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(controller.subprocess, "run", simulate)
    failed = controller.diagnose(checkout)
    assert failed["status"] == "failed" and not failed["completed"]
    assert failed["first_failure"]["finding"] == ("timeout" if fault == "timeout" else "incomplete")
