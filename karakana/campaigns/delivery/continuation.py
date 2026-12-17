"""Foreground supervision for exact, explicitly invoked delivery operations."""

import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time

from ..manifest import digest
from .contract import _require
from .inputs import load_input
from .integration.controller import integrate
from .preview.runner import PreviewError
from .pull_request.controller import deliver
from .pull_request.github import Unavailable
from .pull_request.reviews import Reviews


_BOOT = """import sys
sys.path.insert(0, sys.argv[1])
from karakana.campaigns.delivery.continuation import child
child()
"""


def _execute(root, action, path, binding, approval, deadline, run, actor, launcher):
    def current():
        try:
            return (path is None or digest(load_input(path)) == binding) and os.getppid() == launcher
        except (OSError, ValueError, RecursionError):
            # A withdrawn or unreadable plan is a stop signal, including during release teardown.
            return False

    _require(os.getppid() == launcher, "Delivery launcher stopped")

    if action == "claim":
        return Reviews(root).claim(run, actor, guard=current)
    data = load_input(path)
    _require(digest(data) == binding, "Delivery input changed. Use the originally approved file.")
    if action == "outcome":
        from .orchestration import advance
        try:
            return advance(root, data, approval, current)
        except Unavailable:
            return dict(status="waiting", reason="Provider unavailable. Resume with the same approved input.")
    if action == "submit":
        return Reviews(root).submit(run, data, guard=current)
    remaining = max(0, deadline - time.monotonic())
    if action in ("publish", "monitor"):
        return deliver(root, data, publish=approval, monitor=action == "monitor", watch=remaining,
                       recover=True, guard=current)
    _require(action == "integrate", "Unknown delivery action")
    return integrate(root, data, apply=approval, watch=remaining, guard=current)


def child():
    try:
        args = json.load(sys.stdin)
        args["path"] = Path(args["path"]) if args["path"] else None
        result = _execute(Path.cwd(), **args)
        print(json.dumps(result))
    except (ValueError, Unavailable, PreviewError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2) from error
    except (OSError, KeyError, TypeError, sqlite3.Error, RecursionError, subprocess.SubprocessError) as error:
        print("Inspect the delivery input, journal and provider access.", file=sys.stderr)
        raise SystemExit(2) from error


def supervise(root, action, *, path=None, approval=None, watch=0, run=None, actor=None):
    """A replacement gets the same command and deadline. Only the controller can admit a write."""
    binding = digest(load_input(path)) if path else None
    if action in ("publish", "integrate"):
        _require(approval and approval == binding, "Use the exact approved delivery digest")
    request = json.dumps(dict(action=action, launcher=os.getpid(), path=str(path.absolute()) if path else None,
                              binding=binding, approval=approval, deadline=time.monotonic() + watch,
                              run=run, actor=actor)).encode()
    command = [sys.executable, "-I", "-B", "-c", _BOOT, str(Path(__file__).resolve().parents[3])]
    for index in range(3):
        result = subprocess.run(command, input=request, cwd=root, capture_output=True)
        if result.returncode == 0:
            return json.loads(result.stdout)
        if result.returncode == 2:
            raise ValueError(result.stderr.decode(errors="replace").strip())
        if result.returncode in (1, 130, -signal.SIGINT, -signal.SIGTERM):
            raise ValueError("Delivery controller stopped. Inspect the journal before continuing.")
        if index < 2:
            print(f"Recovering interrupted {action} controller", file=sys.stderr, flush=True)
    raise ValueError("Delivery restart limit reached. Preserve the journal and inspect the external effect.")
