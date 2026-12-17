"""Exercise a real V1 database, V2 behavior, bounded mutations and recovery."""

from contextlib import closing
import hashlib
import shutil
import sqlite3

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery.commands import app
from karakana.campaigns.delivery.preview import runner, teams
from tests.roster_contract import CSV, Mismatch, database, expect, fetch, observe


# Pin the reviewed M5 application independently of the current build.
V1 = {
    "roster.py": "434f0d7a43fdbf7eb0c34373820ff854cb9019720a59385c95a9e4e783185686",
    "page.html": "4caf9d8a47e60ec759f2658ffd29b7ef0b49f28b2b53e69a925737851ed73c45",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(root, files, snapshot=None):
    root.mkdir()
    runner.stage(root, files)
    if snapshot is not None:
        shutil.copyfile(snapshot, root / "roster.db")
    for name, data in files.items():
        expect((root / name).read_bytes(), data, "staged artifact")


@pytest.fixture
def baseline(tmp_path):
    old, new = runner.assets(), teams.assets()
    for name, checksum in V1.items():
        assert sha(old[name]) == checksum and sha(new[name]) != checksum
    assert new["roster_v1.py"] == old["roster.py"]
    root = tmp_path / "v1"
    stage(root, old)
    with runner.server(root) as ports:
        expect(fetch(ports["coordinator"], "/imports", CSV), (201, {"count": 11, "replayed": False}), "seed")
        observe(root, ports, upgraded=False)
    database(root)
    snapshot = tmp_path / "backup.db"
    shutil.copyfile(root / "roster.db", snapshot)
    return old, new, snapshot, sha(snapshot.read_bytes())


def exercise(root, files, snapshot, *, upgraded):
    stage(root, files, snapshot)
    with runner.server(root) as ports:
        observe(root, ports, upgraded=upgraded)
    database(root)


def test_populated_upgrade_and_restart(tmp_path, baseline):
    _, candidate, snapshot, original = baseline
    root = tmp_path / "v2"
    exercise(root, candidate, snapshot, upgraded=True)
    with runner.server(root) as ports:
        observe(root, ports, upgraded=True)
    assert sha(snapshot.read_bytes()) == original


# A mutant must fail at the named observation. Crashes and unrelated failures
# propagate instead of counting as evidence that the check detected a defect.
MUTATIONS = {
    "wrong-groups": ("roster.py", b"dict(sorted(totals.items()))",
                     b'{"Field": 5, "Sales": 3, "Support": 3}', "coordinator roster"),
    "viewer-leak": ("roster.py", b"self.reply(200, view)",
                    b'view.setdefault("teams", {})\n            self.reply(200, view)', "viewer privacy"),
    "wrong-receipt": ("roster_v1.py", b'"replayed": True', b'"replayed": False', "retry receipt"),
    "changed-row": ("roster_v1.py", b"    servers = {role:",
                    b"""    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("UPDATE people SET name='Wrong' WHERE id='K001'")
    servers = {role:""", "stored people"),
}


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_failed_upgrade_restore_and_retry(tmp_path, baseline, mutation):
    old, candidate, snapshot, original = baseline
    file, source, replacement, observation = MUTATIONS[mutation]
    assert candidate[file].count(source) == 1, "Review the mutation against the new source"
    broken = candidate | {file: candidate[file].replace(source, replacement)}
    failed = tmp_path / "failed"
    with pytest.raises(Mismatch) as caught:
        exercise(failed, broken, snapshot, upgraded=True)
    assert str(caught.value) == observation
    # The failed process has exited. The working data must be dispensable.
    (failed / "roster.db").write_bytes(b"unusable working copy")
    assert sha(snapshot.read_bytes()) == original
    restored = tmp_path / "restored"
    exercise(restored, old, snapshot, upgraded=False)
    # Use the actual restored database for the retry. Never seed fresh data.
    exercise(tmp_path / "retry", candidate, restored / "roster.db", upgraded=True)
    assert sha(snapshot.read_bytes()) == original


def test_bad_snapshot_cannot_count_as_recovery(tmp_path, baseline):
    old, _, snapshot, _ = baseline
    with closing(sqlite3.connect(snapshot)) as db, db:
        db.execute("UPDATE imports SET total=10")
    with pytest.raises(Mismatch, match="audit history"):
        exercise(tmp_path / "invalid-restore", old, snapshot, upgraded=False)


def test_summary_is_interactive_only():
    result = CliRunner().invoke(app, ["preview", "--team-summary"])
    assert result.exit_code != 0 and "--serve" in result.output


def test_independent_second_roster():
    # A different size and a quoted name rule out a hard-coded answer.
    with runner.interactive(team_summary=True) as ports:
        data = b"id,name,team\nX001,\"Asha\",Studio\nX003,Dan,Studio\nX007,Cat,Sales\n"
        expect(fetch(ports["coordinator"], "/imports", data), (201, {"count": 3, "replayed": False}), "seed")
        for role in ("coordinator", "reviewer"):
            status, view = fetch(ports[role], "/roster")
            expect(status, 200, "summary status")
            expect(view["teams"], {"Sales": 1, "Studio": 2}, "second roster")
        expect(fetch(ports["viewer"], "/roster"), (200, {"count": 3}), "second viewer")
