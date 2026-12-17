"""Exercise engineering checks with deliberate defects in disposable checkouts."""

import json
from pathlib import Path
import shutil

import pytest
from typer.testing import CliRunner

from karakana.harness import checks
from karakana.harness.boundaries import violations
from karakana.harness.commands import app
from karakana.harness.rules import CLOCK, DELIVERY, DOWNLOAD, RULES

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    for name in ("karakana", "tests", "docs/examples"):
        shutil.copytree(ROOT / name, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "pyproject.toml", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_real_pilot_passes_and_path_selection_matches_guidance(checkout):
    assert list(violations(checkout)) == []
    result = CliRunner().invoke(app, ["check", "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert report["passed"] >= 255 and not report["failures"]
    assert report["rules"] == [rule.id for rule in RULES]
    assert report["fingerprint"] == checks.fingerprint(checkout)


@pytest.mark.parametrize("source", [
    "import time as t", "from time import time as now", "from datetime import datetime",
    "from .pull_request import github", "from ..manifest import subprocess as run",
    "import socket", "import pathlib", "def f(): return open('example')", "clock = __import__('time')",
])
def test_forbidden_dependencies_identified_before_execution(checkout, source):
    relative = DELIVERY + "selection.py"
    with (checkout / relative).open("a") as f:
        f.write("\n" + source + "\n")
    result = CliRunner().invoke(app, ["check", relative, "--json"])
    assert result.exit_code == 1
    report = json.loads(result.stdout)
    assert report["rules"] == [CLOCK.id] and report["passed"] == 0
    failure, = report["failures"]
    assert failure["location"].startswith(relative + ":")
    assert failure["repair"] and failure["rerun"]


@pytest.mark.parametrize(("dependency", "call"), [
    ("import time", "time.time()"),
    ("from time import time as host_clock", "host_clock()"),
])
def test_indirect_eager_clock_fallback_fails_guarded_replay(checkout, dependency, call):
    helper = checkout / "karakana/campaigns/manifest.py"
    helper.write_text(helper.read_text().replace("def packed(value) -> str:", f"""{dependency}


def packed(value) -> str:
    if isinstance(value, dict):
        value.get("now", int({call}))"""))
    assert not list(violations(checkout))
    result = checks.check(checkout, (CLOCK,), "paths")
    assert result["status"] == "failed"
    assert any("test_snapshot_only" in f["location"] for f in result["failures"])


@pytest.mark.parametrize("fault", ["skip", "missing", "error", "changed", "partial", "absent-report"])
def test_incomplete_evidence_holds(checkout, monkeypatch, fault):
    def run(root, selectors, report):
        if fault == "absent-report":
            return 0
        if fault == "changed":
            (root / "tests/test_delivery.py").write_text("")
        cases = []
        for selector, minimum in zip(selectors, CLOCK.minimum_cases, strict=True):
            path, name = selector.split("::")
            module = path[:-3].replace("/", ".")
            for i in range(minimum - int(fault == "partial")):
                cases.append(f'<testcase classname="{module}" name="{name}[{i}]" />')
        if fault == "skip":
            cases.append('<testcase classname="tests.test_delivery" name="test_matrix"><skipped/></testcase>')
        report.write_text("<testsuite>" + ("" if fault == "missing" else "".join(cases)) + "</testsuite>")
        return int(fault == "error")

    monkeypatch.setattr(checks, "_run", run)
    result = checks.check(checkout, (CLOCK,), "paths")
    assert result["status"] == "failed" and result["failures"]


def test_harness_rejects_removed_body_comparisons(checkout):
    source = checkout / DELIVERY / "preview/runner.py"
    text = source.read_text()
    changed = text.replace(" and valid == sample(False)", "").replace(" and invalid == sample(True)", "")
    assert text != changed
    source.write_text(changed)
    result = checks.check(checkout, (DOWNLOAD,), "paths")
    assert result["status"] == "failed" and result["failures"][0]["id"] == "release-downloads"
