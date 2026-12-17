"""Observe replay separately from output comparisons, including indirect helper calls."""

from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from karakana.campaigns.delivery import readiness
from tests.test_delivery import MODES, SCOPES, proved

FIXTURE = Path(__file__).parents[1] / "docs/examples/roster-readiness.json"


@contextmanager
def prohibit_host_access():
    # Resolve patch targets before disabling I/O. Restore each one before
    # pytest does timing, introspection or any failure reporting.
    targets = (
        "time.time", "time.time_ns", "time.monotonic", "time.monotonic_ns",
        "time.perf_counter", "os.getenv", "subprocess.Popen", "sqlite3.connect",
        "socket.socket.connect", "fcntl.flock", "os.open", "io.open", "builtins.open",
    )
    with ExitStack() as stack:
        for target in targets:
            failure = AssertionError(f"Readiness consulted {target}. Use snapshot facts only.")
            stack.enter_context(patch(target, side_effect=failure))
        yield


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("scope", SCOPES)
def test_snapshot_only(mode, scope):
    plan = json.loads(FIXTURE.read_text())
    with prohibit_host_access():
        readiness.replay(plan)
        proved(plan, mode, scope)
        result = readiness.replay(plan)
    assert result["ready_to_finish"] and result["effects"] == []


def test_guard_catches_eager_default(monkeypatch):
    import time

    plan = json.loads(FIXTURE.read_text())
    validate = readiness.validate

    def indirect(snapshot):
        snapshot.get("now", int(time.time()))
        return validate(snapshot)

    monkeypatch.setattr(readiness, "validate", indirect)
    with pytest.raises(AssertionError, match="consulted time.time"):
        with prohibit_host_access():
            readiness.replay(plan)
