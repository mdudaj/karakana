from pathlib import Path
import json
from types import SimpleNamespace

import pytest

from karakana.codex.executor import CodexExecution
from karakana.safety.codex import detect_destructive_command, validate_test_command


def test_codex_execution_requires_explicit_flag(tmp_path):
    task = tmp_path / ".karakana" / "codex" / "task" / "codex-task.md"
    task.parent.mkdir(parents=True)
    task.write_text("# Task\n", encoding="utf-8")

    with pytest.raises(ValueError, match="explicit --execute"):
        CodexExecution(tmp_path).execute(task, explicit=False)


def test_destructive_command_detection():
    assert detect_destructive_command("rm -rf /tmp/app")
    assert validate_test_command("kubectl delete pod")


def test_explicit_execution_passes_structured_model_without_shell(tmp_path, monkeypatch):
    task = tmp_path / ".karakana" / "codex-task.md"
    task.parent.mkdir()
    task.write_text("Write an export test")
    task.with_suffix(".json").write_text(json.dumps({
        "recommended_provider": "openai_codex", "recommended_model": "test-model",
    }))
    monkeypatch.setattr("karakana.codex.executor._git_branch", lambda root: "feature/test")
    monkeypatch.setattr("karakana.codex.executor.shutil.which", lambda binary: "/bin/codex")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert not kwargs.get("shell")
        return SimpleNamespace(returncode=0, stdout="done", stderr="")

    monkeypatch.setattr("karakana.codex.executor.subprocess.run", run)
    CodexExecution(tmp_path).execute(task, explicit=True)
    assert calls == [["/bin/codex", "exec", "--model", "test-model", "-"]]
    task.with_suffix(".json").unlink()
    with pytest.raises(ValueError, match="codex-task.json"):
        CodexExecution(tmp_path).execute(task, explicit=True)
    assert len(calls) == 1


@pytest.mark.parametrize("case", ["safe", "deployment", "edited", "runner_error"])
def test_generated_task_validation_and_execution_status(tmp_path, monkeypatch, case):
    from typer.testing import CliRunner

    from karakana.actions.extractor import ActionExtractor
    from karakana.actions.store import ActionStore
    from karakana.cli import app
    from karakana.codex.handoff import CodexHandoffBuilder
    from karakana.traces.store import TraceStore
    from tests.test_action_extractor import write_response

    monkeypatch.chdir(tmp_path)
    instruction = "Deploy the application." if case == "deployment" else "Improve documentation."
    response = write_response(tmp_path, f"Codex task: {instruction}\n", {"status": "passed", "blocked": False})
    bundle = ActionExtractor(tmp_path).extract_from_response(response, project="karakana")
    ActionStore(tmp_path).save(bundle)
    monkeypatch.setattr("karakana.codex.executor._git_branch", lambda root: "feature/test")
    monkeypatch.setattr("karakana.codex.executor.shutil.which", lambda binary: "/mock/codex")
    calls = []

    def run(command, **kwargs):
        calls.append(kwargs["input"])
        return SimpleNamespace(returncode=int(case == "runner_error"), stdout="", stderr="")

    monkeypatch.setattr("karakana.codex.executor.subprocess.run", run)
    if case == "edited":
        path = CodexHandoffBuilder(tmp_path).build_from_action_bundle(bundle.action_run_id)[0]
        path.write_text(path.read_text() + "Different task.")
        with pytest.raises(ValueError, match="differs from its metadata"):
            CodexExecution(tmp_path).execute(path, explicit=True)
        assert not calls
        return
    result = CliRunner().invoke(app, ["codex", "handoff", bundle.action_run_id, "--execute"])
    assert result.exit_code == (0 if case == "safe" else 1), result.output
    trace = TraceStore(tmp_path).latest()
    assert trace.status == ("success" if case == "safe" else "failed")
    assert trace.outputs["execution_performed"] == (case == "safe")
    if case == "deployment":
        assert not calls and "request deployment" in result.output
    else:
        assert len(calls) == 1 and "Do not deploy." in calls[0]
