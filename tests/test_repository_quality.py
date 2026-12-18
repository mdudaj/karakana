"""Controlled adoption cannot weaken the normal static checks."""

from datetime import date
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from karakana.harness.commands import app
from karakana.repository.audit import audit
from karakana.repository.quality import quality
from karakana.repository.scaffold import generate

ROOT = Path(__file__).resolve().parents[1]
MAP = "repository.json"
REGISTER = "quality.json"
SERVICE = Path("src/shipping/service.py")
TODAY = date(2026, 12, 18)


def review():
    return quality(Path.cwd(), MAP, REGISTER, today=TODAY)


@pytest.fixture
def legacy(tmp_path, monkeypatch):
    generate(tmp_path, "init", True, name=None, owner=None, key=None, example=True)
    monkeypatch.chdir(tmp_path)
    SERVICE.write_text("from .store import add_once\n")
    result = quality(tmp_path, MAP, today=TODAY)
    assert result["status"] == "failed" and result["by_component"]["shipping"]["new"] == 1
    failure, = result["failures"]
    debt = dict(fingerprint=failure["fingerprint"], owner="Fulfilment", expires="2026-12-19",
                reason="Legacy adapter", remedy="Inject storage")
    register = dict(version=1, policy=result["policy"], debt=[debt])
    Path(REGISTER).write_text(json.dumps(register))
    return register


def test_current_delivery_baseline():
    result = quality(ROOT, MAP, "docs/delivery/quality.json")
    assert result["status"] == "clean" and not result["debt"]
    assert result["by_component"]["delivery"]["behavior"] == "unverified"


def test_exact_debt_stays_visible_and_does_not_suppress_checks(legacy):
    before = Path(REGISTER).read_bytes()
    result = review()
    assert result["status"] == "debt" and result["debt"][0]["owner"] == "Fulfilment"
    assert result["by_component"]["shipping"]["known"] == 1
    assert result == review() and Path(REGISTER).read_bytes() == before
    assert audit(Path.cwd(), MAP)["status"] == "failed"
    assert quality(Path.cwd(), MAP, REGISTER, today=date(2026, 12, 19))["status"] == "failed"


@pytest.mark.parametrize("mutation", ["expired", "duplicate", "owner", "remedy", "reason", "wildcard", "version"])
def test_invalid_register_never_grants_credit(legacy, mutation):
    item = legacy["debt"][0]
    if mutation == "expired":
        item["expires"] = TODAY.isoformat()
    elif mutation == "duplicate":
        legacy["debt"].append(item)
    elif mutation == "wildcard":
        item["fingerprint"] = "*"
    elif mutation == "version":
        legacy["version"] = True
    else:
        item[mutation] = " "
    Path(REGISTER).write_text(json.dumps(legacy))
    result = review()
    assert {f["id"] for f in result["failures"]} == {"BASELINE", "EDGE"}
    assert not result["debt"]


def test_new_violation_cannot_inherit_debt(legacy):
    Path("src/shipping/model.py").write_text("import os")
    result = review()
    assert result["status"] == "failed" and len(result["debt"]) == 1
    assert result["failures"][0]["target"] == "os"
    assert result["by_component"]["shipping"]["new"] == 1


def test_modified_source_and_retirement(legacy):
    SERVICE.write_text("from .store import add_once as old\n")
    assert {f["id"] for f in review()["failures"]} == {"EDGE", "STALE"}
    SERVICE.write_text("from .model import parcel_id\n")
    assert [f["id"] for f in review()["failures"]] == ["STALE"]
    legacy["debt"].clear()
    Path(REGISTER).write_text(json.dumps(legacy))
    assert review()["status"] == "clean"


def test_policy_relaxation_requires_independent_review(legacy):
    path = Path("docs/component.json")
    policy = json.loads(path.read_text())
    policy["allow"]["service"].append("adapter")
    path.write_text(json.dumps(policy))
    assert review()["failures"][0]["id"] == "BASELINE"


def test_unrelated_record_drift_still_blocks(legacy):
    Path("docs/shipping.md").write_text("# Shipping\n\nID shipping · Owner Wrong team\n")
    result = review()
    assert result["failures"][0]["id"] == "CONFLICT" and result["status"] == "failed"


def test_quality_cli_reports_missing_input(legacy):
    result = CliRunner().invoke(app, ["quality", "--baseline", "absent.json", "--json"])
    assert result.exit_code == 1
    assert "BASELINE" in {f["id"] for f in json.loads(result.output)["failures"]}


def test_local_and_shared_findings_have_distinct_scopes(tmp_path, monkeypatch):
    generate(tmp_path, "init", True, name=None, owner=None, key=None, example=True)
    monkeypatch.chdir(tmp_path)
    mapping = json.loads(Path(MAP).read_text())
    mapping["components"].append("docs/billing.json")
    Path(MAP).write_text(json.dumps(mapping))
    policy = json.loads(Path("docs/component.json").read_text())
    policy.update(id="billing", record="docs/billing.md", owner="Billing", modules={"billing.py": "domain"},
                  public=["billing.py"])
    Path("docs/billing.json").write_text(json.dumps(policy))
    Path("docs/billing.md").write_text("# Billing\n\nID billing · Owner Billing\n\nOwner changes require approval.")
    Path("src/billing.py").write_text("amount = (")
    local = quality(tmp_path, MAP)
    assert [f["id"] for f in local["failures"]] == ["SOURCE"]
    assert local["by_component"]["shipping"]["status"] == "clean"
    assert local["by_component"]["billing"]["new"] == 1
    Path("src/billing.py").write_text("amount = 0")
    assert quality(tmp_path, MAP)["status"] == "clean"
    Path("ARCHITECTURE.md").write_text("{{missing}}")
    shared = quality(tmp_path, MAP)
    assert all(row["new"] == 1 for row in shared["by_component"].values())


@pytest.mark.parametrize("metadata", [
    "Revision 1 · Owner Wrong team · Synthetic demonstration only",
    "Revision 1 · ID other · Owner Fulfilment team",
    "Revision 1 · Owner Wrong team",
])
def test_conflicts_in_reordered_contract_metadata(legacy, metadata):
    Path("docs/shipping.md").write_text("# Shipping\n\n" + metadata)
    assert [f["id"] for f in review()["failures"]] == ["CONFLICT"]
