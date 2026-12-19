import pytest
from typer.testing import CliRunner

from karakana.cli import app
from karakana.protocols.checks import check_trace_protocol_artifacts
from karakana.traces.schemas import TraceArtifact
from karakana.traces.store import TraceStore


def make_trace(root, required):
    store = TraceStore(root)
    trace = store.create_run(
        command="test", project="example", protocol_id="python-code-change",
        work_category="implementation", risk_level="low", required_artifacts=required,
    )
    store.save(trace)
    return trace


@pytest.mark.parametrize("kind", ["missing", "empty", "directory"])
def test_unusable_file_is_not_artifact_evidence(tmp_path, kind):
    trace = make_trace(tmp_path, ["requirements_note"])
    evidence = tmp_path / "evidence"
    if kind == "empty":
        evidence.touch()
    elif kind == "directory":
        evidence.mkdir()
    trace.artifacts.append(TraceArtifact(path=str(evidence), kind="requirements_note"))
    result = check_trace_protocol_artifacts(tmp_path, trace)
    assert not result.ok
    assert result.missing_artifacts == ["requirements_note"]


@pytest.mark.parametrize("value", ["passed", "missing.md", "", None, {}, []])
def test_output_claim_is_not_file_evidence(tmp_path, value):
    trace = make_trace(tmp_path, ["verification_summary"])
    trace.outputs["verification_summary"] = value
    assert not check_trace_protocol_artifacts(tmp_path, trace).ok


def test_existing_legacy_output_file_remains_supported(tmp_path):
    trace = make_trace(tmp_path, ["verification_summary"])
    (tmp_path / "verified.md").write_text("Focused tests passed; reviewed against criteria.")
    trace.outputs["verification_summary"] = "verified.md"
    assert check_trace_protocol_artifacts(tmp_path, trace).ok


def test_preimplementation_defers_outputs_not_requirements(tmp_path):
    trace = make_trace(tmp_path, ["trace", "task_classification", "requirements_note",
                                  "verification_summary", "handoff"])
    assert not check_trace_protocol_artifacts(tmp_path, trace, stage="pre-implementation").ok
    evidence = tmp_path / "requirements.md"
    evidence.write_text("Bounded change and observable acceptance criteria.")
    trace.artifacts.append(TraceArtifact(path=str(evidence), kind="requirements_note"))
    ready = check_trace_protocol_artifacts(tmp_path, trace, stage="pre-implementation")
    assert ready.ok
    assert ready.metadata["stage"] == "pre-implementation"
    assert ready.metadata["evidence_scope"] == "artifact_presence_only"
    assert ready.metadata["deferred_artifacts"] == ["verification_summary", "handoff"]
    done = check_trace_protocol_artifacts(tmp_path, trace)
    assert not done.ok
    assert done.missing_artifacts == ["verification_summary", "handoff"]


def test_unknown_stage_fails_closed(tmp_path):
    trace = make_trace(tmp_path, ["trace"])
    with pytest.raises(ValueError, match="stage"):
        check_trace_protocol_artifacts(tmp_path, trace, stage="skip-everything")


def test_cli_stage_is_explicit_and_completion_still_default(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    trace = make_trace(tmp_path, ["trace", "handoff"])
    runner = CliRunner()
    pre = runner.invoke(app, ["protocol", "check", "--trace", trace.run_id,
                              "--stage", "pre-implementation", "--json"])
    assert pre.exit_code == 0, pre.output
    assert '"stage": "pre-implementation"' in pre.output
    complete = runner.invoke(app, ["protocol", "check", "--trace", trace.run_id])
    assert complete.exit_code == 1


def test_valid_file_does_not_claim_semantic_verification(tmp_path):
    trace = make_trace(tmp_path, ["verification_summary"])
    evidence = tmp_path / "result.md"
    evidence.write_text("Tests failed; needs correction.")
    trace.artifacts.append(TraceArtifact(path=str(evidence), kind="verification_summary"))
    result = check_trace_protocol_artifacts(tmp_path, trace)
    assert result.ok  # Presence is deliberately separate from outcome review.
    assert result.metadata["evidence_scope"] == "artifact_presence_only"


def test_shared_guidance_reaches_protocol_and_coding_handoff():
    from karakana.codex.handoff import render_codex_handoff_task
    from karakana.codex.schemas import CodexHandoffTask
    from karakana.protocols.classifier import ProtocolClassification
    from karakana.protocols.lifecycle import render_engineering_process
    from karakana.protocols.start import ProtocolStartArtifact, render_protocol_start

    classification = ProtocolClassification(
        task="Review current behavior", project="example", skillpack=None,
        protocol_id="assessment-review", work_category="assessment", risk_level="low",
    )
    start = ProtocolStartArtifact(start_id="test", task=classification.task, classification=classification)
    task = CodexHandoffTask(task_id="test", source_action_run_id=None, source_action_id=None,
                           title="Bounded change", description="Acceptance-backed change")
    for output in (render_protocol_start(start), render_codex_handoff_task(task)):
        assert render_engineering_process() in output
        for requirement in (
            "one active milestone, one branch and one coherent PR",
            "half to one day of implementation, then verification/review",
            "Finish the squash merge and release checks before starting the next milestone",
            "Record implemented, verified, merged, deployed and accepted separately",
            "shared workbook while configurable implementation continues",
            "Workbook comments do not authorize external actions",
            "present a preferred proposal",
            "meaningful alternatives with trade-offs",
            "conditional recommendation and a bounded verification step",
            "Record agreement and later revisions",
            "User silence is not agreement",
            "A recommendation is not authorization for external actions",
            "self-contained review brief",
            "user-facing completion and handoff",
            "exact decision and next action",
            "Technical review still requires inspecting relevant code and evidence",
        ):
            assert requirement in " ".join(output.split())


@pytest.mark.parametrize("details", [True, False])
def test_group_authority_and_individual_merge_gates_survive_handoff(details):
    from karakana.handoffs.continuation import render_continuation
    from karakana.protocols.lifecycle import render_delivery_guidance, render_engineering_process

    rule = " ".join(render_delivery_guidance().split())
    for output in (render_engineering_process(), render_continuation({}, details=details)):
        assert rule in " ".join(output.split())
    assert "Implementation alone does not authorize GitHub writes" not in rule
    for safeguard in (
        "Record explicit group approval once with its source, named changes, repositories, targets and allowed actions",
        "Reuse it without asking again for covered steps",
        "User approval of a named implementation group includes publishing its task branches, opening PRs and squash merging after review and passing checks",
        "Local-only approval excludes GitHub writes",
        "Planning, assessment and standalone implementation requests grant no GitHub authority",
        "Respect narrower instructions",
        "PR-only approval stops before merge",
        "revoked authority",
        "For each PR, inspect the diff",
        "Delegate independent technical review to a separate reviewer agent while CI runs",
        "supervise karakana github watch-ci in the background per run with the expected SHA, event and a fixed timeout",
        "A passing run alone cannot authorize integration",
        "Preserve mandatory human review and branch rules",
        "Reuse a verdict only for unchanged inputs",
        "passing checks on the current candidate",
        "pending required checks",
        "repeat affected review and checks after changes",
        "pin the expected head and verify the merged revision",
        "Deployment requires separate approval",
    ):
        assert safeguard in rule
