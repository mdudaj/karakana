import errno
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from karakana.cli import app
from karakana.tools import local_capacity


@pytest.fixture
def capacity_fixture(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    artifact_root = workspace / ".karakana"
    artifact_root.mkdir(parents=True)
    temporary = tmp_path / "temporary"
    temporary.mkdir()
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemAvailable: 4194304 kB\nSwapTotal: 1024 kB\nSwapFree: 1024 kB\n")
    monkeypatch.setattr(local_capacity, "MEMINFO", meminfo)
    monkeypatch.setattr(local_capacity, "SELF_CGROUP", tmp_path / "missing-cgroup")
    monkeypatch.setattr(local_capacity.os, "getloadavg", lambda: (0.1, 0.2, 0.3), raising=False)
    disk_free = {artifact_root: 4096, temporary: 4096}
    monkeypatch.setattr(
        local_capacity.shutil, "disk_usage",
        lambda path: SimpleNamespace(free=disk_free[path] * local_capacity.MIB),
    )
    return workspace, temporary, meminfo, disk_free


def test_capacity_passes_and_leaves_no_persistent_probe(capacity_fixture):
    workspace, temporary, _, _ = capacity_fixture
    report = local_capacity.check_local_capacity(workspace, temp_dir=temporary)

    assert report.status == "ready"
    assert not list(temporary.iterdir())
    assert not list((workspace / ".karakana").iterdir())


@pytest.mark.parametrize("name", ["workspace-storage", "temp-storage"])
def test_capacity_holds_for_each_low_storage_destination(capacity_fixture, name):
    workspace, temporary, _, disk_free = capacity_fixture
    disk_free[workspace / ".karakana" if name == "workspace-storage" else temporary] = 100

    report = local_capacity.check_local_capacity(workspace, temp_dir=temporary)

    assert report.status == "hold"
    assert [check.name for check in report.checks if check.status == "fail"] == [name]


def test_capacity_checks_writes_even_when_filesystem_reports_free_space(capacity_fixture, monkeypatch):
    workspace, temporary, _, _ = capacity_fixture
    original = local_capacity.tempfile.TemporaryFile

    def temporary_file(*, dir):
        if dir == temporary:
            raise OSError(errno.EDQUOT, "Disk quota exceeded")
        return original(dir=dir)

    monkeypatch.setattr(local_capacity.tempfile, "TemporaryFile", temporary_file)
    report = local_capacity.check_local_capacity(workspace, temp_dir=temporary)
    failed = [check for check in report.checks if check.status == "fail"]

    assert report.status == "hold"
    assert [check.name for check in failed] == ["temp-storage"]
    assert failed[0].available_mib == 4096
    assert "Disk quota exceeded" in failed[0].message


def test_capacity_uses_a_smaller_ancestor_cgroup_limit(capacity_fixture, tmp_path, monkeypatch):
    workspace, temporary, _, _ = capacity_fixture
    root = tmp_path / "groups"
    parent = root / "team"
    group = parent / "session"
    group.mkdir(parents=True)
    (group / "memory.max").write_text("max\n")
    (parent / "memory.max").write_text(str(4096 * local_capacity.MIB))
    (parent / "memory.current").write_text(str(3072 * local_capacity.MIB))
    membership = tmp_path / "membership"
    membership.write_text("0::/team/session\n")
    monkeypatch.setattr(local_capacity, "CGROUP_ROOT", root)
    monkeypatch.setattr(local_capacity, "SELF_CGROUP", membership)

    report = local_capacity.check_local_capacity(workspace, temp_dir=temporary)

    assert report.status == "hold"
    assert report.checks[0].available_mib == 1024
    assert "cgroup" in report.checks[0].message


def test_capacity_warns_when_available_memory_is_unknown(capacity_fixture):
    workspace, temporary, meminfo, _ = capacity_fixture
    meminfo.write_text("MemAvailable: unparseable\n")

    report = local_capacity.check_local_capacity(workspace, temp_dir=temporary)

    assert report.status == "warning"
    assert report.checks[0].name == "memory"
    assert report.checks[0].available_mib is None


def test_capacity_cli_reports_a_hold_in_json(capacity_fixture, monkeypatch):
    workspace, temporary, meminfo, _ = capacity_fixture
    meminfo.write_text("MemAvailable: 1048576 kB\n")
    monkeypatch.chdir(workspace)

    result = CliRunner().invoke(app, ["capacity", "check", "--temp-dir", str(temporary), "--json"])

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["status"] == "hold"
    assert payload["checks"][0]["available_mib"] == 1024
    assert not list(Path(".karakana").iterdir())
