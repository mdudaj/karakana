"""Run a reversible, short-lived roster qualification on loopback only."""

import http.client
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import time

from ..preview import runner
from ..preview.controller import GUIDANCE, JOURNEYS

_FAILURES = (OSError, sqlite3.Error, http.client.HTTPException, subprocess.SubprocessError,
             runner.PreviewError, ValueError, KeyError, TypeError)
_CONTEXT = {key: GUIDANCE[key][1] for key in ("policy", "import")}


class Withdrawn(Exception):
    """Authority expired or the host withdrew the plan."""


def _intact(root, files):
    runner.require(all((root / name).read_bytes() == data for name, data in files.items()),
                   "Staged assets changed")


def _probe(root, ports, files, check):
    _intact(root, files)
    expected = dict(people=[list(row) for row in runner.PEOPLE], count=11, audit=[["coordinator", 11]])
    for role in ("coordinator", "reviewer", "viewer"):
        check()
        status, body = runner.request(ports[role], "/roster")
        view = dict(count=11) if role == "viewer" else expected
        runner.require(status == 200 and json.loads(body) == view, "Unexpected roster response")
    for role in ("reviewer", "viewer"):
        check()
        status, _ = runner.request(ports[role], "/imports", files["corrected.csv"])
        runner.require(status == 403, "Unexpected write access")
    runner.inspect_database(root, runner.PEOPLE)


def _restore(work, source, files, check):
    check()
    with TemporaryDirectory(dir=work) as directory:
        root = Path(directory)
        runner.stage(root, files)
        shutil.copyfile(source / "roster.db", root / "roster.db")
        _intact(root, files)
        check()
        with runner.server(root) as ports:
            _probe(root, ports, files, check)
            check()


def _observe(root, files, window, check):
    _intact(root, files)
    check()
    with runner.server(root) as ports:
        previous = time.monotonic()
        samples = 0
        while True:
            check()
            _probe(root, ports, files, check)
            check()
            now = time.monotonic()
            runner.require(now - previous <= 2, "Missed the health probe deadline")
            if not samples:
                start = now
            samples += 1
            if now - start >= window:
                return dict(samples=samples, elapsed_ms=int((now - start) * 1000))
            previous = now
            time.sleep(0.5)


def _trial(root, files, check):
    check()
    root.mkdir()
    journey = runner.exercise(root, files, _CONTEXT, check=check)
    runner.require(all(journey[k] == v for k, v in JOURNEYS.items()), "Roster journey failed")
    return journey


def qualify(builds, window, check):
    with TemporaryDirectory(prefix="karakana-release-") as directory:
        work = Path(directory)
        baseline, candidate = work / "baseline", work / "candidate"
        stage = "baseline"
        try:
            _trial(baseline, builds["rollback"], check)
            stage = "candidate"
            journey = _trial(candidate, builds["candidate"], check)
            # Both processes are stopped. Restore the known good, closed database
            # into a new slot before allowing the final candidate restart.
            stage = "restore"
            _restore(work, baseline, builds["rollback"], check)
            stage = "observation"
            try:
                health = _observe(candidate, builds["candidate"], window, check)
            except Withdrawn:
                # The drill finished before authority to observe was lost.
                return dict(status="stopped", stage="authority", recovery="verified")
            return dict(status="qualified", recovery="verified", journey=journey, health=health)
        except _FAILURES:
            recovery = "unavailable" if stage == "baseline" else "failed"
            if stage in ("candidate", "observation"):
                try:
                    _restore(work, baseline, builds["rollback"], check)
                    recovery = "restored"
                except _FAILURES:
                    pass
            return dict(status="stopped", stage=stage, recovery=recovery)
