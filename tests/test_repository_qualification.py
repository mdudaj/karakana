"""Exercise the onboarding gate from discovery through review and candidate invalidation."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from karakana.harness.commands import app
from karakana.repository.qualification import doctor
from karakana.repository.scaffold import generate
from tests.onboarding_fixture import seed

MAP = "repository.json"


def receipt(root, projection, observations, author="builder", reviewer="independent"):
    """Stand in for a trusted host that already observed and verified the outcomes."""
    report = projection["evidence_template"]
    report.update(author=author, reviewer=reviewer)
    for key, body in observations.items():
        path = root / (key + ".log")
        path.write_bytes(body)
        report["outcomes"][key] = dict(status="passed", artifact=path.name, sha256=sha256(body).hexdigest())
    (root / "evidence.json").write_text(json.dumps(report))
    return report


@pytest.fixture
def project(tmp_path, monkeypatch):
    generate(tmp_path, "init", True, name=None, owner=None, key=None, example=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def invoke(*args, code=0):
    result = CliRunner().invoke(app, ["doctor", "--json", *args])
    assert result.exit_code == code, result.output
    return json.loads(result.output)


def test_explicit_gate_and_recovery(project):
    assert invoke(code=1)["status"] == "held"
    plan = invoke("--static")
    assert plan["status"] == "static-only" and plan["authority"] == "none"
    receipt(project, plan, {k: k.encode() for k in plan["outcomes"]})
    assert invoke("--static", "--evidence", "evidence.json", code=1)["status"] == "held"
    current = invoke("--evidence", "evidence.json")
    assert current["status"] == "evidence-complete" and current["authority"] == "none"
    before = Path("src/shipping/model.py").read_bytes()
    Path("src/shipping/model.py").write_bytes(before + b"\n")
    assert invoke("--evidence", "evidence.json", code=1)["candidate"] != current["candidate"]
    Path("src/shipping/model.py").write_bytes(before)
    assert invoke("--evidence", "evidence.json") == current


@pytest.mark.parametrize("fault", [
    "self", "shared", "absent", "failed", "tests", "artifact", "tamper", "changed-test", "changed-guide",
    "unindexed", "symlink", "escape", "pending", "duplicate",
])
def test_incomplete_or_stale_proof_blocks(project, fault):
    plan = invoke("--static")
    report = receipt(project, plan, {k: k.encode() for k in plan["outcomes"]})
    outcomes = report["outcomes"]
    if fault == "self":
        report["reviewer"] = " Builder "
    elif fault == "shared":
        outcomes["review"] = outcomes["change"]
    elif fault == "absent":
        del outcomes["denial"]
    elif fault in ("failed", "pending"):
        outcomes["recovery"]["status"] = fault
    elif fault == "tests":
        report["tests"] = []
    elif fault == "artifact":
        Path("change.log").unlink()
    elif fault == "tamper":
        Path("review.log").write_text("different")
    elif fault == "changed-test":
        Path("tests/test_shipping.py").write_text("raise RuntimeError()")
    elif fault == "changed-guide":
        Path("AGENTS.md").write_text("# Different")
    elif fault == "unindexed":
        Path("docs/extra.md").write_text("new")
    elif fault == "symlink":
        Path("linked.log").symlink_to("change.log")
        outcomes["change"]["artifact"] = "linked.log"
    elif fault == "escape":
        outcomes["review"]["artifact"] = "../review.log"
    elif fault == "duplicate":
        outcomes["more"] = outcomes["change"]
    Path("evidence.json").write_text(json.dumps(report))
    failure = invoke("--evidence", "evidence.json", code=1)["failures"][0]
    assert failure["repair"] and "harness doctor" in failure["rerun"]


def test_requires_indexed_navigation(project):
    assert invoke("--static", "--guide", "unknown.md", code=1)["status"] == "held"


def test_disposable_projects_find_fault_repair_and_check_behavior(tmp_path):
    seed(tmp_path)
    for directory, manifest, architecture, file, marker, script in [
        ("parcel", MAP, "ARCHITECTURE.md", "src/shipping/service.py", "def unused", "tests/test_shipping.py"),
        ("desk", "karakana-adoption/repository.json", "guide.md", "lib/tickets.py", "def legacy", "checks/reservations.py"),
    ]:
        root = tmp_path / directory
        blocked = doctor(root, manifest, architecture=architecture, static=True)
        assert blocked["status"] == "held" and blocked["failures"][0]["id"] == "EDGE"
        path = root / file
        path.write_text(path.read_text().partition(marker)[0])
        assert doctor(root, manifest, architecture=architecture, static=True)["status"] == "static-only"
        subprocess.run([sys.executable, "-IB", script], cwd=root, check=True, timeout=15)
