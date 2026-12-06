"""A lightweight preflight for disk- and memory-intensive local work."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import os
from pathlib import Path
import shutil
import tempfile

MIB = 1024 ** 2
DEFAULT_MEMORY_MIB = 2048
DEFAULT_TEMP_MIB = 2048
DEFAULT_WORKSPACE_MIB = 1024
MEMINFO = Path("/proc/meminfo")
SELF_CGROUP = Path("/proc/self/cgroup")
CGROUP_ROOT = Path("/sys/fs/cgroup")
HOLD_GUIDANCE = "Use an approved cloud or CI run, or resolve the local capacity checks before retrying."


@dataclass(frozen=True)
class CapacityCheck:
    name: str
    status: str
    message: str
    available_mib: int | None = None
    minimum_mib: int | None = None


@dataclass(frozen=True)
class CapacityReport:
    checks: list[CapacityCheck]

    @property
    def status(self) -> str:
        if any(check.status == "fail" for check in self.checks):
            return "hold"
        if any(check.status == "warning" for check in self.checks):
            return "warning"
        return "ready"

    def to_dict(self) -> dict:
        return {"status": self.status, "checks": [asdict(check) for check in self.checks]}


def check_local_capacity(
    workspace: Path,
    *,
    temp_dir: Path | None = None,
    memory_mib: int = DEFAULT_MEMORY_MIB,
    temp_mib: int = DEFAULT_TEMP_MIB,
    workspace_mib: int = DEFAULT_WORKSPACE_MIB,
) -> CapacityReport:
    """Take a point-in-time reading using the intended storage destinations."""
    checks = _memory_checks(memory_mib)
    artifact_root = workspace / ".karakana"
    workspace_destination = artifact_root if artifact_root.is_dir() else workspace
    checks.append(_storage_check("workspace-storage", workspace_destination, workspace_mib))
    try:
        temporary = temp_dir if temp_dir is not None else Path(tempfile.gettempdir())
        checks.append(_storage_check("temp-storage", temporary, temp_mib))
    except OSError as error:
        checks.append(CapacityCheck("temp-storage", "fail", f"No usable temporary directory. {error}"))
    checks.append(_cpu_check())
    return CapacityReport(checks)


def _storage_check(name: str, directory: Path, minimum_mib: int) -> CapacityCheck:
    try:
        free_mib = shutil.disk_usage(directory).free // MIB
    except OSError as error:
        return CapacityCheck(name, "fail", f"{directory}: cannot measure available space. {error}", minimum_mib=minimum_mib)
    detail = f"{directory}: {free_mib} MiB free; needs {minimum_mib} MiB."
    try:
        with tempfile.TemporaryFile(dir=directory) as probe:
            probe.write(b"\0" * 4096)
            probe.flush()
    except OSError as error:
        detail += f" A small write failed. {error.strerror or error}"
        return CapacityCheck(name, "fail", detail, free_mib, minimum_mib)
    status = "pass" if free_mib >= minimum_mib else "fail"
    return CapacityCheck(name, status, detail, free_mib, minimum_mib)


def _memory_checks(minimum_mib: int) -> list[CapacityCheck]:
    memory = {}
    try:
        for line in MEMINFO.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition(":")
            if name in {"MemAvailable", "SwapTotal", "SwapFree"}:
                memory[name] = int(value.split()[0]) * 1024
    except (OSError, ValueError, IndexError):
        memory = {}
    host = memory.get("MemAvailable")
    cgroup = _cgroup_memory_headroom()
    if cgroup is not None and (host is None or cgroup < host):
        available, source = cgroup, "Linux cgroup limit"
    else:
        available, source = host, "Linux available memory"
    if available is None:
        checks = [CapacityCheck("memory", "warning", "Available memory could not be measured on this host.", minimum_mib=minimum_mib)]
    else:
        available_mib = available // MIB
        status = "pass" if available_mib >= minimum_mib else "fail"
        message = f"{source}: {available_mib} MiB available; needs {minimum_mib} MiB."
        checks = [CapacityCheck("memory", status, message, available_mib, minimum_mib)]
    if memory.get("SwapTotal", 0) > 0 and "SwapFree" in memory:
        swap_free = memory["SwapFree"] // MIB
        swap_total = memory["SwapTotal"] // MIB
        status = "warning" if swap_free == 0 else "pass"
        checks.append(CapacityCheck("swap", status, f"{swap_free} MiB of {swap_total} MiB swap free.", swap_free))
    return checks


def _cgroup_memory_headroom() -> int | None:
    try:
        cgroup = next(
            line.removeprefix("0::/") for line in SELF_CGROUP.read_text(encoding="utf-8").splitlines()
            if line.startswith("0::/")
        )
    except (OSError, StopIteration):
        return None
    mount = CGROUP_ROOT.resolve()
    group = (mount / cgroup).resolve()
    headroom = []
    for directory in (group, *group.parents):
        if not directory.is_relative_to(mount):
            break
        try:
            limit = int((directory / "memory.max").read_text(encoding="utf-8"))
            used = int((directory / "memory.current").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        headroom.append(max(0, limit - used))
    return min(headroom, default=None)


def _cpu_check() -> CapacityCheck:
    try:
        load = os.getloadavg()[0]
    except (AttributeError, OSError):
        return CapacityCheck("cpu", "warning", "CPU load could not be measured on this host.")
    cpus = os.cpu_count() or 1
    status = "warning" if load >= cpus else "pass"
    return CapacityCheck("cpu", status, f"One-minute load {load:.2f} across {cpus} logical CPUs.")
