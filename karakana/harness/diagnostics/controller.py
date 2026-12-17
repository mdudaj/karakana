"""Run only the checkout's fixed, disposable H3 observer."""

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from ..checks import fingerprint
from . import store
from .events import FAULTS, full_journey, signature, summarize, valid, validate

TIMEOUT = 45


def _inputs(root):
    for package in ("karakana", "tests"):
        marker = root / package / "__init__.py"
        if not marker.is_file() or marker.resolve() != marker:
            raise ValueError("Use a complete checkout with local application and test packages.")
    build = fingerprint(root)
    observer = hashlib.sha256()
    for name in ("tests/roster_contract.py", "tests/roster_runtime.py", "tests/test_harness_upgrade.py"):
        observer.update(hashlib.sha256((root / name).read_bytes()).digest())
    return build, observer.hexdigest()


def _failure(reason):
    return dict(phase="runner", step="process", role=None, http=0, ms=0, finding=reason)


def _execute(root, fault):
    with TemporaryDirectory(prefix="karakana-observe-") as scratch:
        output = Path(scratch) / "events.json"
        env = dict(PYTHONPATH=str(root), PYTHONPYCACHEPREFIX=scratch + "/cache",
                   TMPDIR=scratch, KARAKANA_LIVE_MODE="false")
        try:
            with subprocess.Popen(
                [sys.executable, "-m", "tests.roster_runtime", str(output), fault or ""],
                cwd=root, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ) as observer:
                try:
                    code = observer.wait(timeout=TIMEOUT)
                except BaseException:
                    # A stuck startup can leave the service blocked before it reads stdin.
                    os.killpg(observer.pid, signal.SIGKILL)
                    raise
            valid(output.is_file() and not output.is_symlink() and output.stat().st_size <= store.MAX_BYTES)
            events = validate(json.loads(output.read_bytes()))
            if code or (not signature(events) and (fault or not full_journey(events))):
                return [_failure("incomplete")]
            return events
        except subprocess.TimeoutExpired:
            return [_failure("timeout")]
        except (ValueError, RecursionError, OSError):
            return [_failure("incomplete")]


def diagnose(root, *, fault=None, reproduce=None, verify=None):
    valid(sum(arg is not None for arg in (fault, reproduce, verify)) <= 1)
    valid(fault is None or fault in FAULTS)
    parent = reproduce if reproduce is not None else verify
    previous = store.load(root, parent) if parent is not None else None
    build, contract = _inputs(root)
    if previous:
        if previous["contract"] != contract:
            raise ValueError("The acceptance fixture changed. Start a new diagnostic.")
        if reproduce is not None:
            if previous["fingerprint"] != build:
                raise ValueError("The checkout changed. Reproduce on the original revision or verify the repair.")
            fault = previous["fault"]
        elif not signature(previous["events"]):
            raise ValueError("Choose a failed run for verification.")
    start = time.monotonic_ns()
    events = _execute(root, fault)
    elapsed = (time.monotonic_ns() - start) // 1_000_000
    if (build, contract) != _inputs(root):
        events = [_failure("inputs changed")]
    comparison = None
    if previous:
        if reproduce is not None:
            comparison = "reproduced" if signature(events) == signature(previous["events"]) else "different"
        elif previous["fault"]:
            comparison = "control"
        else:
            comparison = "changed-build" if previous["fingerprint"] != build else "rechecked"
    record = dict(created_ns=time.time_ns(), elapsed_ms=elapsed, events=events, fault=fault,
                  parent=parent, comparison=comparison, fingerprint=build, contract=contract)
    run = store.save(root, record)
    return dict(run=run, **summarize(record))
