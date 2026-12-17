"""Run the independent upgrade contract in a disposable process with bounded observations."""

import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time

from karakana.campaigns.delivery.preview import runner, teams
from karakana.harness.diagnostics.events import FINDINGS
from tests.roster_contract import CSV, MalformedResponse, Mismatch, database, expect, fetch, observe
from tests.test_harness_upgrade import MUTATIONS, V1, sha, stage


class Journey:
    def __init__(self, output):
        self.output = output
        self.events = []

    def start(self, step, role=None):
        self.step, self.role, self.start_ns = step, role, time.monotonic_ns()

    def end(self, status=0, finding=None):
        elapsed = round((time.monotonic_ns() - self.start_ns) / 1_000_000, 3)
        self.events.append(dict(phase=self.phase, step=self.step, role=self.role,
                                http=status, ms=elapsed, finding=finding))
        self.output.write_text(json.dumps(self.events))
        self.step = None

    def inspect(self, root):
        self.start("database")
        database(root)
        self.end()

    def request(self, port, path, data=None):
        role = self.roles[port]
        if path == "/imports":
            step = ("deny" if role != "coordinator" else "conflict" if data != CSV else
                    "import" if self.seeding else "replay")
        else:
            step = "page" if path == "/" else "roster"
        self.start(step, role)
        try:
            status, body = fetch(port, path, data)
        except MalformedResponse as error:
            self.end(error.status, "malformed response")
            raise
        self.end(status)
        return status, body

    def run(self, phase, root, files, source=None):
        self.phase = phase
        self.start("stage")
        try:
            stage(root, files, source)
            self.end()
            self.start("launch")
            # Stay in the observer's private process group for timeout cleanup.
            with runner.server(root, start_new_session=False) as ports:
                self.end()
                self.roles = {port: role for role, port in ports.items()}
                self.seeding = phase == "baseline"
                if self.seeding:
                    reply = self.request(ports["coordinator"], "/imports", CSV)
                    expect(reply, (201, {"count": 11, "replayed": False}), "seed")
                    self.seeding = False
                observe(root, ports, upgraded=phase in ("upgrade", "retry"),
                        fetch=self.request, database=self.inspect)
                self.start("finish")
            database(root)
            self.end()
            return True
        except Exception as error:
            self.failure(error)
            return False

    def failure(self, error):
        label = error.args[0] if isinstance(error, Mismatch) and error.args else None
        finding = label if label in FINDINGS else "runtime"
        if self.step is not None:
            self.end(finding=finding)
        else:
            # HTTP transport may succeed immediately before a semantic mismatch.
            self.events[-1]["finding"] = finding
            self.output.write_text(json.dumps(self.events))

    def exercise(self, work, fault):
        self.phase = "baseline"
        self.start("stage")
        old, new = runner.assets(), teams.assets()
        for name, checksum in V1.items():
            expect(sha(old[name]), checksum, "build")
            expect(new[name] != old[name], True, "build")
        expect(new["roster_v1.py"], old["roster.py"], "build")
        candidate = new
        if fault:
            name, source, replacement, _ = MUTATIONS[fault]
            expect(new[name].count(source), 1, "mutation")
            candidate = new | {name: new[name].replace(source, replacement)}
        if not self.run("baseline", work / "v1", old):
            return
        self.start("snapshot")
        snapshot = work / "backup.db"
        shutil.copyfile(work / "v1/roster.db", snapshot)
        original = sha(snapshot.read_bytes())
        self.end()
        healthy = self.run("upgrade", work / "v2", candidate, snapshot)
        self.phase = "restore"
        self.start("snapshot")
        expect(sha(snapshot.read_bytes()), original, "snapshot")
        self.end()
        if self.run("restore", work / "restored", old, snapshot) and (healthy or fault):
            self.run("retry", work / "retry", new, work / "restored/roster.db")


if __name__ == "__main__":
    for name in (__spec__.name, runner.__name__, teams.__name__, "tests.roster_contract",
                 "tests.test_harness_upgrade", "karakana.harness.diagnostics.events"):
        origin = __file__ if name == __spec__.name else sys.modules[name].__file__
        if Path(origin).resolve() != Path.cwd().joinpath(*name.split(".")).with_suffix(".py"):
            sys.exit(1)
    journey = Journey(Path(sys.argv[1]))
    with TemporaryDirectory(prefix="roster-") as directory:
        try:
            journey.exercise(Path(directory), sys.argv[2] or None)
        except Exception as exc:
            journey.failure(exc)
