from karakana.improvement.analyzer import TraceAnalyzer
from karakana.traces.store import TraceStore


def save_trace(tmp_path, command="plan", status="failed", project="karakana", skill="missing"):
    store = TraceStore(tmp_path)
    trace = store.create_run(command=command, project=project, skill=skill, task_type="planning")
    trace.errors.append("Skill not found: skills/missing/SKILL.md")
    trace.finish(status)
    store.save(trace)
    return trace


def test_analyze_no_traces(tmp_path):
    result = TraceAnalyzer(tmp_path).analyze(project="karakana")

    assert result.findings == []
    assert result.warnings


def test_analyze_failed_trace_generates_findings(tmp_path):
    trace = save_trace(tmp_path)

    result = TraceAnalyzer(tmp_path).analyze(project="karakana")

    assert trace.run_id in result.source_run_ids
    assert any(finding.finding_type == "missing_skill" for finding in result.findings)
    assert any(finding.finding_type == "missing_eval" for finding in result.findings)


def test_analyze_warning_trace_generates_documentation_gap(tmp_path):
    store = TraceStore(tmp_path)
    trace = store.create_run(command="memory validate", project="karakana")
    trace.warnings.append("Something needs documentation")
    trace.finish("success")
    store.save(trace)

    result = TraceAnalyzer(tmp_path).analyze(project="karakana")

    assert any(finding.finding_type == "documentation_gap" for finding in result.findings)


def test_analyze_repeated_failure(tmp_path):
    save_trace(tmp_path, command="plan")
    save_trace(tmp_path, command="plan")

    result = TraceAnalyzer(tmp_path).analyze(project="karakana")

    assert any(finding.title == "Repeated failures in plan" for finding in result.findings)


def test_project_isolation_precedes_limit(tmp_path):
    alpha = save_trace(tmp_path, project="alpha")
    save_trace(tmp_path, project="beta")
    save_trace(tmp_path, project=None)
    analyzer = TraceAnalyzer(tmp_path)
    for limit in (1, 2, 3):
        assert analyzer.analyze(project="alpha", limit=limit).source_run_ids == [alpha.run_id]


def test_scope_remedy_on_held_out_trace_windows(tmp_path):
    """One training window, then unseen limits and a success as a counterexample."""
    first = save_trace(tmp_path, project="alpha")
    second = save_trace(tmp_path, project="alpha")
    success = save_trace(tmp_path, project="alpha", status="success")
    save_trace(tmp_path, project="beta")
    save_trace(tmp_path, project=None)
    analyzer = TraceAnalyzer(tmp_path)
    result = analyzer.analyze(project="alpha", limit=3)
    assert set(result.source_run_ids) == {first.run_id, second.run_id, success.run_id}
    repeated = next(f for f in result.findings if f.title == "Repeated failures in plan")
    assert {e.run_id for e in repeated.evidence} == {first.run_id, second.run_id}
    assert not analyzer.analyze(project="gamma", limit=2).source_run_ids
    assert not list(tmp_path.glob("ubongo/**"))
