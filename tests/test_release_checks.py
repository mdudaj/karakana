from pathlib import Path

from typer.testing import CliRunner

from karakana.cli import app
from karakana.release.checks import run_release_check
from karakana.release import checks
from karakana.tools.local_capacity import CapacityCheck, CapacityReport


def test_full_release_holds_before_starting_subprocesses(isolated_repo, monkeypatch):
    capacity = CapacityReport([CapacityCheck("temp-storage", "fail", "Only 100 MiB free.")])
    monkeypatch.setattr(checks, "check_local_capacity", lambda root: capacity)

    def unexpected_subprocess(*_args, **_kwargs):
        raise AssertionError("A held run must not start validation subprocesses.")

    monkeypatch.setattr(checks, "_run_check", unexpected_subprocess)
    report, path = run_release_check(isolated_repo, full=True)

    assert path.is_file()
    assert report.status == "fail"
    assert "Only 100 MiB free." in report.errors
    assert any("Full validation held" in error for error in report.errors)


def test_full_release_runs_existing_commands_when_capacity_is_ready(isolated_repo, monkeypatch):
    capacity = CapacityReport([CapacityCheck("memory", "pass", "Memory meets the minimum.")])
    monkeypatch.setattr(checks, "check_local_capacity", lambda root: capacity)
    names = []

    def record_command(root, name, command):
        names.append(name)
        return checks.CheckResult(name, "pass", "exit=0")

    monkeypatch.setattr(checks, "_run_check", record_command)
    report, _ = run_release_check(isolated_repo, full=True)

    assert report.status == "pass"
    assert names == ["skills-validate", "skillpacks-validate", "workspaces-validate", "evals-run", "pytest"]


def test_release_check_basic_mode(isolated_repo):
    report, path = run_release_check(Path.cwd(), full=False)

    assert report.status in {"pass", "warning"}
    assert path.exists()
    assert any(check.name == "karakana-gitignored" for check in report.checks)


def test_release_check_cli(isolated_repo):
    result = CliRunner().invoke(app, ["release", "check"])

    assert result.exit_code == 0
    assert "Release check status:" in result.output
