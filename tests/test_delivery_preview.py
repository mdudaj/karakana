"""M3 exercises real local processes. Every test owns a disposable workspace."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from typer.testing import CliRunner

from karakana.cli import app
from karakana.campaigns.delivery.preview import controller, runner
from karakana.campaigns.delivery.recovery import Journal


def test_real_preview_with_learning_off(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["delivery", "preview", "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert report["ready_to_finish"] and report["strategy"] == "adaptive"
    assert report["learning"] == "off"
    assert report["parallelism"] == 2
    assert report["context"]["full"] > report["context"]["targeted"]
    for case in report["trials"].values():
        assert case["invalid"] == 0 and case["corrected"] == case["restart"] == case["retry"] == 11
        assert case["audit"] == 1 and case["denial"] and case["handoff"]
        assert case["lost_response"] and case["conflict"]
    journal = Journal(tmp_path)
    recovered = journal.resume(report["run"])
    assert recovered["target"]["mode"] == "preview"
    assert recovered["target"]["scope"] == "capability"
    assert recovered["ready_to_finish"] and recovered["notice"] == report["notice"]
    assert recovered["completed"] == ["full", "targeted"]
    assert not list(tmp_path.rglob("roster.db"))
    assert not list(tmp_path.rglob("draft*.json"))


def test_server_permissions_and_recovery(tmp_path):
    runner.stage(tmp_path)
    with runner.server(tmp_path) as ports:
        body = runner.sample(False)
        for role in ["viewer", "reviewer"]:
            status, _ = runner.request(ports[role], "/imports", body)
            assert status == 403
        assert runner.request(ports["coordinator"], "/imports", b"bad")[0] == 422
        assert runner.request(ports["coordinator"], "/imports", body)[0] == 201
        assert runner.request(ports["coordinator"], "/imports", body)[0] == 200
        assert runner.request(ports["coordinator"], "/imports", body, key="another")[0] == 409
        assert json.loads(runner.request(ports["viewer"], "/roster")[1]) == {"count": 11}
    with runner.server(tmp_path) as ports:
        assert json.loads(runner.request(ports["reviewer"], "/roster")[1])["count"] == 11


def test_failed_journey_cannot_complete(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise runner.PreviewError("independent check failed")
    monkeypatch.setattr(runner, "inspect_database", fail)
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["delivery", "preview", "--strategy", "sequential"])
    assert result.exit_code != 0 and "independent check failed" in result.output
    assert not list(tmp_path.rglob("roster.db"))


    db = Journal(tmp_path)
    with sqlite3.connect(db.path) as conn:
        run, = conn.execute("SELECT id FROM runs").fetchone()
    failed = db.resume(run)
    assert "notice" in failed and not failed["notice"] and not failed["ready_to_finish"]
    assert not failed["outstanding"] and failed["proof"]["task.full"]["status"] == "fail"


@pytest.mark.parametrize("data", [
    b"id,name,team\nR001,Ada,Team\nR001,Ada,Team\n",
    b"id,name,team\nR001,=1+1,Team\n",
    b"id,name,team\nR001,Ada,\xff\n",
    b"id,name,team\nR001,Ada,Team,Extra\n",
    b"id,name,team\nR001,Ada,---\n",
])
def test_rejects_bad_csv_without_partial_save(tmp_path, data):
    runner.stage(tmp_path)
    with runner.server(tmp_path) as ports:
        assert runner.request(ports["coordinator"], "/imports", data)[0] == 422
        assert runner.inspect_database(tmp_path, []) == (0, 0)


def test_duplicate_requests_cannot_race(tmp_path):
    runner.stage(tmp_path)
    with runner.server(tmp_path) as ports:
        port = ports["coordinator"]
        assert runner.request(port, "/imports", b"x" * 65537)[0] == 413
        with ThreadPoolExecutor(max_workers=2) as workers:
            responses = list(workers.map(lambda _: runner.request(port, "/imports", runner.sample(False)), range(2)))
        assert sorted(status for status, _ in responses) == [200, 201]
        assert runner.inspect_database(tmp_path, runner.PEOPLE) == (11, 1)
        with sqlite3.connect(tmp_path / "roster.db") as db:
            db.execute("UPDATE people SET name='Different' WHERE id='R003'")
        with pytest.raises(runner.PreviewError, match="differs"):
            runner.inspect_database(tmp_path, runner.PEOPLE)


def test_isolated_draft_and_sequential_preview(tmp_path):
    report = controller.run_preview(tmp_path, "sequential", learning=True)
    assert report["parallelism"] == 1 and report["learning"] == "draft"
    draft = json.loads((tmp_path / ".karakana/delivery" / report["draft"]).read_text())
    assert draft["status"] == "draft" and draft["distinct_outcomes"] == 1
    assert draft["source"] == report["run"] and draft["candidate"] == report["candidate"]
    assert not (tmp_path / "ubongo").exists()


def test_draft_failure_cannot_block_completion(tmp_path, monkeypatch):
    def unavailable(*args):
        raise OSError("offline")

    monkeypatch.setattr(controller, "_draft", unavailable)
    report = controller.run_preview(tmp_path, "parallel", learning=True)
    assert report["ready_to_finish"] and report["learning"] == "unavailable"


def test_fabricated_draft_does_not_close_missing_journey(tmp_path, monkeypatch):
    fake = tmp_path / ".karakana/delivery"
    fake.mkdir(mode=0o700, parents=True)
    (fake / "draft-test.json").write_text('{"ready_to_finish":true}')
    monkeypatch.setattr(runner, "exercise", lambda *args, **kwargs: {"corrected": 11})
    with pytest.raises(runner.PreviewError, match="incomplete"):
        controller.run_preview(tmp_path)
