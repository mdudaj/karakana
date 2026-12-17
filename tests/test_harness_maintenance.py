"""The live scan is a PR gate. Mutations run only in disposable development checkouts."""

from dataclasses import replace
import json
import shutil
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from karakana.harness import rules
from karakana.harness.commands import app
from karakana.harness.maintenance import INDEX, VERIFY
from karakana.harness.maintenance.documents import DIAGNOSIS, ENTRIES, GUIDES, MAINTENANCE, MAP, READINESS
from tests.test_harness_checks import ROOT, checkout  # noqa: F401


def invoke(code=1):
    result = CliRunner().invoke(app, ["maintain", "--json"])
    assert result.exit_code == code, result.output
    return json.loads(result.stdout)


def test_repository_maintenance(monkeypatch):
    monkeypatch.chdir(ROOT)
    assert invoke(0) == dict(status="clean", rules=6, minimum_cases=160, findings=[], proposal=None)


@pytest.fixture
def project(checkout):
    for name in (*ENTRIES, MAP, *GUIDES, "docs/engineering-process.md", "docs/delivery/2026-12-17-m6-release.md",
                 "docs/delivery/2026-12-17-m3-preview.md", "docs/delivery/2026-12-17-m2-recovery.md"):
        target = checkout / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    return checkout


@pytest.mark.parametrize("name,before,after,kind", [
    ("README.md", "](ARCHITECTURE.md)", "](missing/ARCHITECTURE.md)", "navigation"),
    ("AGENTS.md", "](ARCHITECTURE.md)", "](https://example.org/ARCHITECTURE.md)", "navigation"),
    (MAP, "#operator-guide", "#obsolete", "anchor"),
    (MAP, "2026-12-17-h3-behavior.md", "missing.md", "link"),
    (MAP, "explain --changed", "explain --invalid", "command"),
    (MAP, "trace RUN_ID", "trace", "command"),
    (DIAGNOSIS, "--fault viewer-leak", "--fault stale", "command"),
    (DIAGNOSIS, "--reproduce RUN_ID", "--replay RUN_ID", "command"),
    (MAINTENANCE, "python -m karakana harness maintain", "python -m karakana harness maintenance --bogus", "command"),
    ("README.md", "karakana harness maintain", "karakana harness unused", "command"),
    (READINESS, "def evaluate(", "import socket\n\ndef evaluate(", "boundary"),
    ("tests/test_harness_replay.py", "def test_snapshot_only(", "def was_snapshot_only(", "test"),
])
def test_targeted_drift_and_recovery(project, name, before, after, kind):
    path = project / name
    original = path.read_text()
    assert before in original
    path.write_text(original.replace(before, after, 1))
    report = invoke()
    assert any(item["kind"] == kind and item["path"] == name for item in report["findings"])
    assert report["proposal"]["files"] == [name] and report["proposal"]["verify"] == VERIFY
    assert "independent review" in report["proposal"]["review"]
    path.write_text(original)
    assert invoke(0)["proposal"] is None


@pytest.mark.parametrize("defect,kind", [
    ("rule", "rule"), ("duplicate", "rule"), ("minimum", "minimum"), ("tests", "minimum"),
    ("pair", "selector"), ("duplicate_test", "selector"), ("owner", "guidance"),
    ("example", "guidance"), ("repair", "guidance"), ("paths", "selection"),
])
def test_eroded_rules(project, monkeypatch, defect, kind):
    r = rules.CLOCK
    changes = {
        "minimum": dict(minimum_cases=(59, 15)),
        "tests": dict(tests=r.tests[:1], minimum_cases=(60,)),
        "duplicate_test": dict(tests=r.tests + r.tests, minimum_cases=(60, 15, 60, 15)),
        "pair": dict(minimum_cases=(60,)),
        "paths": dict(paths=r.paths[1:]),
    }
    if defect == "rule":
        replacements = ()
    elif defect == "duplicate":
        replacements = (r, r)
    else:
        replacements = (replace(r, **changes.get(defect, {defect: " "})),)
    monkeypatch.setattr(rules, "RULES", replacements + rules.RULES[1:])
    report = invoke()
    assert report["proposal"]["files"] == [INDEX]
    assert any(item["kind"] == kind for item in report["findings"])


def test_real_weakened_index_in_child_process(project):
    path = project / INDEX
    path.write_text(path.read_text().replace("(60, 15)", "(1, 15)"))
    result = subprocess.run([sys.executable, "-B", "-m", "karakana", "harness", "maintain", "--json"],
                            cwd=project, env={"PYTHONPATH": str(project)}, capture_output=True, timeout=15)
    assert result.returncode == 1
    finding, = json.loads(result.stdout)["findings"]
    assert finding["kind"] == "minimum" and "test_matrix" in finding["reason"]
    # A differently installed harness must also reject this checkout.
    assert invoke()["findings"][0]["kind"] == "checkout"


def test_no_execution_or_raw_output(project):
    secret = "sensitive-example-4931"
    guide = project / DIAGNOSIS
    guide.write_text(guide.read_text() + f"\n`karakana harness diagnose --{secret} $(touch ran)`\n")
    test = project / "tests/test_harness_replay.py"
    test.write_text(f'raise RuntimeError("{secret}")\n\ndef test_snapshot_only(): pass\n')

    def snapshot():
        return {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}

    before = snapshot()
    result = invoke()
    assert result == invoke()
    assert {f["kind"] for f in result["findings"]} == {"command", "test"}
    assert secret not in json.dumps(result)
    text = CliRunner().invoke(app, ["maintain"])
    assert text.exit_code == 1 and "Proposed repairs" in text.output and "independent review" in text.output
    assert secret not in text.output
    assert before == snapshot()


def test_unavailable_inputs_and_unsafe_links(project):
    (project / DIAGNOSIS).unlink()
    original = project / READINESS
    original.unlink()
    original.symlink_to(ROOT / READINESS)
    result = invoke()
    assert {"document", "link", "source"} <= {f["kind"] for f in result["findings"]}


def test_missing_pr_gate(project):
    (project / "tests/test_harness_maintenance.py").unlink()
    assert invoke()["findings"][0]["kind"] == "gate"


def test_empty_pr_gate_and_valid_help_examples(project):
    (project / "tests/test_harness_maintenance.py").write_text("def test_repository_maintenance(): assert True\n")
    with (project / MAP).open("a") as out:
        out.write("\n`karakana harness --help` and `karakana harness trace --help`\n")
    finding, = invoke()["findings"]
    assert finding["kind"] == "gate"


def test_selection_drift_even_with_intact_rule_paths(project, monkeypatch):
    original = rules.select
    monkeypatch.setattr(rules, "select", lambda paths: ((), "paths") if paths == [READINESS] else original(paths))
    findings = invoke()["findings"]
    assert len(findings) == 2
    assert all(f["kind"] == "selection" and READINESS in f["reason"] for f in findings)
    assert {f["reason"].split()[-1] for f in findings} == {"readiness-determinism.", "capability-preview."}


def test_setup_only_cannot_replace_gate_assertion(project):
    gate = project / "tests/test_harness_maintenance.py"
    gate.write_text("def test_repository_maintenance(monkeypatch):\n    monkeypatch.chdir(ROOT)\n")
    finding, = invoke()["findings"]
    assert finding["kind"] == "gate"


def test_changed_checkout_faults_cannot_use_installed_copy(project):
    events = "karakana/harness/diagnostics/events.py"
    path = project / events
    path.write_text(path.read_text().replace("viewer-leak", "viewer-leak-two"))
    finding, = invoke()["findings"]
    assert finding["kind"] == "checkout" and finding["path"] == events
    result = subprocess.run([sys.executable, "-B", "-m", "karakana", "harness", "maintain", "--json"],
                            cwd=project, env={"PYTHONPATH": str(project)}, capture_output=True, timeout=15)
    assert result.returncode == 1
    finding, = json.loads(result.stdout)["findings"]
    assert finding["path"] == DIAGNOSIS and finding["kind"] == "command"


@pytest.mark.parametrize("paths", [
    [], ["unmapped.file"], [rules.DELIVERY + "contract.py"], [READINESS, "unmapped.file"],
])
def test_default_and_fallback_select_every_rule(project, monkeypatch, paths):
    original = rules.select

    def narrowed(items):
        selected, scope = original(items)
        return (selected[:1], scope) if items == paths else (selected, scope)

    monkeypatch.setattr(rules, "select", narrowed)
    finding, = invoke()["findings"]
    assert finding["kind"] == "selection" and finding["path"] == INDEX


def test_links_outside_guide_set_check_file_only(project):
    guide = project / MAINTENANCE
    with guide.open("a") as out:
        out.write("\n[Group delivery](../engineering-process.md#delivering-an-approved-group)\n")
    assert invoke(0)["findings"] == []
    (project / "docs/engineering-process.md").unlink()
    assert any(f["kind"] == "link" and f["path"] == MAINTENANCE for f in invoke()["findings"])
