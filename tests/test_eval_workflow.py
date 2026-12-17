from pathlib import Path


def test_skill_eval_workflow_runs_eval_command():
    workflow = Path(".github/workflows/skill-eval.yml").read_text(encoding="utf-8")

    assert "karakana eval run" in workflow
    assert "on: pull_request" in workflow
    assert "paths:" not in workflow and "paths-ignore:" not in workflow
    assert "github.event.pull_request.base.sha" in workflow
    assert 'git archive "$BASE" karakana/harness tests docs/examples pyproject.toml' in workflow
    assert "python -m karakana.harness.commands check --json" in workflow
    assert "python -m karakana harness check --json" in workflow
    assert "pytest" in workflow
