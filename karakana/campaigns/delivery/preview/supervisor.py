"""Foreground recovery for a single named local Preview. Never scan for work."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import time

from ..journal import _private
from . import controller, runner

_MODULE_CODE = sys._getframe().f_code
_BOOT = """import sys
sys.path.insert(0, sys.argv[1])
from karakana.campaigns.delivery.preview.supervisor import child
child(*sys.argv[2:])
"""


@contextmanager
def fence(root, run):
    runner.require(re.fullmatch("[0-9a-f]{24}", run), "Expected a Preview run ID")
    journal = controller.PreviewJournal(root)
    journal.history(run)  # Check the private directory and run before creating a lock.
    path = journal.path.with_name("preview-" + run + ".lock")
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CREAT, 0o600)
    try:
        _private(path, directory=False)
        deadline = time.monotonic() + 120
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                runner.require(time.monotonic() < deadline, "Preview still has an active owner")
                time.sleep(0.1)
        yield fd
    finally:
        # No LOCK_UN. A surviving worker keeps this open file description locked.
        os.close(fd)


def _launch(root, run, *, attempt=None, fd=None):
    args = [sys.executable, "-I", "-B", "-c", _BOOT, str(Path(__file__).resolve().parents[4]), run]
    if attempt:
        args.append(attempt)
    return subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, capture_output=True,
                          pass_fds=() if fd is None else (fd,), timeout=125 if attempt else 310)


def child(run, attempt=None):
    root = Path.cwd()

    def dispatch(ticket):
        result = _launch(root, run, attempt=ticket, fd=fd)
        if interrupted(result):
            raise controller.WorkerInterrupted("Worker interrupted")
        runner.require(result.returncode == 0, result.stderr.decode(errors="replace").strip() or "Worker stopped")

    try:
        if attempt:
            controller.worker(root, run, attempt)
            return
        with fence(root, run) as fd:
            report = controller.drive(root, run, dispatch)
        print(json.dumps(report))
    except controller.WorkerInterrupted as exc:
        raise SystemExit(75) from exc
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, runner.PreviewError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc


def interrupted(result):
    return result.returncode not in (0, 1, -signal.SIGINT, -signal.SIGTERM, 130)


def supervise(root, run):
    runner.require(re.fullmatch("[0-9a-f]{24}", run), "Expected a Preview run ID")
    for index in range(3):
        result = _launch(root, run)
        if result.returncode == 0:
            return json.loads(result.stdout)
        if not interrupted(result):
            raise runner.PreviewError(result.stderr.decode(errors="replace").strip() or "Preview stopped")
        if index < 2:
            print(f"Replacing interrupted Preview controller for {run}", file=sys.stderr, flush=True)
    raise runner.PreviewError(f"Controller restart limit reached for {run}. Inspect delivery recovery resume.")
