"""Knowledge drift must surface even when the renderer agrees with its stale source."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from karakana.docs import command_reference as reference
from karakana.harness.commands import app
from karakana.repository.audit import audit
from karakana.repository.scaffold import generate

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project(tmp_path, monkeypatch):
    generate(tmp_path, "init", True, name=None, owner=None, key=None, example=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def findings(project):
    return {f["id"] for f in audit(project, "repository.json")["failures"]}


def test_unindexed_spec_and_repair(project):
    probe = project / "docs/probe-spec.md"
    probe.write_text("# Probe\n\n[contract](absent.md)\n")
    before = probe.read_bytes()
    for operation in ("check", "maintain"):
        result = CliRunner().invoke(app, [operation, "--map", "repository.json", "--json"])
        assert result.exit_code == 1
        failures = json.loads(result.output)["failures"]
        assert [(f["id"], f["path"], f["line"]) for f in failures] == [
            ("INDEX", "docs/probe-spec.md", None), ("LINK", "docs/probe-spec.md", 3)]
    assert probe.read_bytes() == before
    path = project / "repository.json"
    data = json.loads(path.read_text())
    data["records"].append("docs/probe-spec.md")
    path.write_text(json.dumps(data))
    probe.write_text("# Probe\n\n[contract](shipping.md)\n\n`[example](absent.md)`\n")
    assert not findings(project)


@pytest.mark.parametrize("dest", ["../absent.md", "../%2e%2e/escape", "/etc/hosts", "dispatch.md#obsolete"])
def test_local_references(project, dest):
    Path("docs/dispatch.md").write_text(f"# Contract\n\n[missing]({dest})")
    assert "LINK" in findings(project)


def test_real_anchors_and_fenced_counterexample(project):
    path = Path("docs/dispatch.md")
    path.write_text('# Contract\n\n<a id="demo"></a>\n\n[one](#demo) [two](#contract)\n')
    assert not findings(project)
    path.write_text('# Contract\n\n```\n<a id="demo"></a>\n```\n\n[one](#demo)\n')
    assert "LINK" in findings(project)


def test_missing_draft_and_conflicting_owner(project):
    Path("docs/dispatch.md").unlink()
    Path("ARCHITECTURE.md").write_text("{{draft}}")
    Path("docs/shipping.md").write_text("# Shipping\n\nID shipping · Owner Another · Revision 1")
    assert findings(project) == {"RECORD", "DRAFT", "CONFLICT", "LINK"}


def test_registered_surface_independent_of_descriptions(tmp_path, monkeypatch):
    path = ROOT / "docs/command-reference.md"
    assert json.loads((ROOT / "repository.json").read_text())["karakana_reference"] == "docs/command-reference.md"
    assert not list(reference.reference_errors(path))
    copy = tmp_path / "reference.md"
    copy.write_text(path.read_text().replace("karakana project adopt\n", ""))
    assert "stale" in next(reference.reference_errors(copy))
    monkeypatch.setattr(reference, "COMMAND_GROUPS", {k: v for k, v in reference.COMMAND_GROUPS.items() if k != "harness"})
    copy.write_text(reference.render_command_reference())
    assert "harness" in next(reference.reference_errors(copy))


@pytest.mark.parametrize("extension", [".MD", ".markdown"])
def test_uppercase_markdown_and_duplicate_contract(project, extension):
    Path("docs/A" + extension).write_text("[absent](bad.md)")
    mapping = json.loads(Path("repository.json").read_text())
    mapping["records"].append("docs/shipping.md")
    Path("repository.json").write_text(json.dumps(mapping))
    assert findings(project) == {"INDEX", "LINK", "CONFLICT"}


def test_removed_subcommand_in_generated_examples(tmp_path, monkeypatch):
    definition = list(reference.COMMAND_GROUPS["github"])
    definition[1] = "karakana github issue-draft"
    monkeypatch.setitem(reference.COMMAND_GROUPS, "github", tuple(definition))
    copy = tmp_path / "reference.md"
    copy.write_text(reference.render_command_reference())
    assert "Unknown command" in next(reference.reference_errors(copy))


def test_unavailable_optional_parser_holds(project, monkeypatch):
    from karakana.content_profiles import reader
    monkeypatch.setattr(reader, "version", lambda _: "unavailable")
    failure, = audit(project, "repository.json")["failures"]
    assert "content extra" in failure["reason"]
