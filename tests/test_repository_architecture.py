"""Static boundary checks on real and disposable projects."""

import json
from pathlib import Path
import shutil

import pytest
from typer.testing import CliRunner

from karakana.harness.commands import app
from karakana.repository.audit import audit
from karakana.repository.scaffold import generate

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def parcel(tmp_path, monkeypatch):
    generate(tmp_path, "init", True, name=None, owner=None, key=None, example=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def command(*args, code=0):
    result = CliRunner().invoke(app, [*args, "--map", "repository.json", "--json"])
    assert result.exit_code == code, result.output
    return json.loads(result.output)


def test_explain_and_check(parcel):
    report = command("explain", "src/shipping/service.py")
    assert report["allowed_layers"] == ["domain"]
    assert report["tests"] == ["tests/test_shipping.py"]
    assert report["owner"] == "Fulfilment team"
    assert command("check")["modules"] == 5
    assert command("explain", "../escape", code=1)["failures"]


@pytest.mark.parametrize("statement", [
    "from . import store as db", "from .store import add_once", "import shipping.store",
    "from shipping import store", "import shipping.future", "import json, os",
])
def test_forbidden_import(parcel, statement):
    path = parcel / "src/shipping/service.py"
    path.write_text(f"raise RuntimeError()\ndef attempt():\n    {statement}\n")
    failure = command("check", code=1)["failures"][0]
    assert failure["id"] == "EDGE" and failure["location"] == "src/shipping/service.py:3"
    assert "docs/shipping.md" in failure["repair"] and "--map" in failure["rerun"]


def test_cross_component_requires_permission_and_public_entry(parcel):
    other = parcel / "src/outbox"
    other.mkdir()
    (other / "api.py").touch()
    (other / "private.py").touch()
    config = json.loads(Path("docs/component.json").read_text())
    Path("docs/outbox.md").write_text("# Outbox")
    outbox = dict(config, id="outbox", record="docs/outbox.md", modules={"outbox/api.py": "api", "outbox/private.py": "domain"},
                  public=["outbox/api.py"])
    Path("docs/outbox.json").write_text(json.dumps(outbox))
    mapping = json.loads(Path("repository.json").read_text())
    mapping["components"].append("docs/outbox.json")
    Path("repository.json").write_text(json.dumps(mapping))
    service = Path("src/shipping/service.py")
    service.write_text("from outbox import api")
    assert command("check", code=1)["failures"][0]["target"] == "outbox.api"
    config["uses"] = ["outbox"]
    Path("docs/component.json").write_text(json.dumps(config))
    assert command("check")["components"] == 2
    service.write_text("from outbox.private import value")
    assert command("check", code=1)["failures"][0]["target"] == "outbox.private"


@pytest.mark.parametrize("defect", ["new", "duplicate", "syntax", "link", "missing", "owner", "draft"])
def test_incomplete_evidence(parcel, defect):
    path = Path("docs/component.json")
    if defect == "new":
        Path("src/unowned.py").touch()
    elif defect == "duplicate":
        path.write_text('{"owner":"x",' + path.read_text()[1:])
    elif defect == "syntax":
        Path("src/shipping/store.py").write_text("def ?")
    elif defect == "link":
        Path("src/link").symlink_to(parcel.parent)
    elif defect == "missing":
        Path("tests/test_shipping.py").unlink()
    else:
        policy = json.loads(path.read_text())
        policy["owner"] = "" if defect == "owner" else "{{owner}}"
        path.write_text(json.dumps(policy))
    assert command("check", code=1)["failures"][0]["id"] in ("MAP", "SOURCE")


def test_delivery_journal_cannot_import_the_cli(tmp_path):
    mapping = json.loads((ROOT / "repository.json").read_text())
    source = mapping["source_root"]
    assert audit(ROOT, "repository.json")["status"] == "passed"
    shutil.copytree(ROOT / source, tmp_path / source, ignore=shutil.ignore_patterns("__pycache__"))
    for path in ["repository.json", *mapping["components"]]:
        (tmp_path / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy(ROOT / path, tmp_path / path)
    component = json.loads((tmp_path / mapping["components"][0]).read_text())
    for path in [component["record"], *component["tests"]]:
        (tmp_path / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy(ROOT / path, tmp_path / path)
    with (tmp_path / source / "journal.py").open("a") as stream:
        stream.write("\ndef attempt():\n    from .commands import app\n")
    failure = audit(tmp_path, "repository.json")["failures"][0]
    assert failure["id"] == "EDGE" and failure["target"] == "karakana.campaigns.delivery.commands"


def test_numbered_migration_still_requires_ownership_and_respects_boundaries(parcel):
    relative = "shipping/migrations/0001_initial.py"
    migration = Path("src", relative)
    migration.parent.mkdir()
    migration.write_text("raise RuntimeError('never execute')\n")
    assert command("check", code=1)["failures"][0]["id"] == "MAP"
    policy = json.loads(Path("docs/component.json").read_text())
    policy["modules"][relative] = "domain"
    Path("docs/component.json").write_text(json.dumps(policy))
    assert command("check")["modules"] == 6
    assert command("explain", str(migration))["module"] == "shipping.migrations.0001_initial"
    migration.write_text("from ..store import add_once")
    assert command("check", code=1)["failures"][0]["target"] == "shipping.store"


def test_migrations_package_as_source_root():
    from karakana.repository.policy import module_name

    assert module_name("product.migrations", "0002_index.py") == "product.migrations.0002_index"
    for path in ("0001_bad.py", "migrations/01_.py", "migrations/01_a.b.py", "01_app/migrations/01_a.py",
                 "migrations/01_name/__init__.py", "migrations/01_name/other.py"):
        with pytest.raises(ValueError):
            module_name("product", path)
