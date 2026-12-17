"""Bounded private run files. Never resolve a global 'latest' run."""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import time

from .events import FAULTS, summarize, valid

LIMIT = 20
LIFETIME = 24 * 60 * 60 * 1_000_000_000
MAX_BYTES = 32768
ID = re.compile(r"[0-9a-f]{32}")
HASH = re.compile(r"[0-9a-f]{64}")


def _validate(record):
    valid(type(record) is dict and set(record) == {
        "created_ns", "fingerprint", "contract", "elapsed_ms", "fault", "parent", "comparison", "events",
    })
    valid(type(record["created_ns"]) is int and 0 < record["created_ns"] < 2**63)
    valid(type(record["elapsed_ms"]) is int and 0 <= record["elapsed_ms"] <= 120_000)
    for field in ("fingerprint", "contract"):
        valid(isinstance(record[field], str) and HASH.fullmatch(record[field]))
    valid(record["fault"] is None or record["fault"] in FAULTS)
    valid(record["parent"] is None or isinstance(record["parent"], str) and ID.fullmatch(record["parent"]))
    valid(record["comparison"] in (None, "reproduced", "different", "control", "rechecked", "changed-build"))
    summarize(record)


def _identity(data):
    return hashlib.blake2s(data, digest_size=16).hexdigest()


@contextmanager
def _directory(root, *, create=False):
    from ...campaigns.delivery.journal import _private

    directory = root.resolve() / ".karakana" / "diagnostics"
    valid(directory.resolve() == directory)
    if create:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    _private(directory, directory=True)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield directory
    finally:
        os.close(fd)


def save(root, record):
    from ...campaigns.delivery.journal import _private

    _validate(record)
    data = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    valid(len(data) <= MAX_BYTES)
    run = _identity(data)
    with _directory(root, create=True) as directory:
        previous = []
        for path in directory.iterdir():
            if path.suffix == ".json" and ID.fullmatch(path.stem):
                _private(path, directory=False)
                previous.append((path.stat().st_mtime_ns, path))
        fd = os.open(directory / (run + ".json"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        cutoff = time.time_ns() - LIFETIME
        for index, (mtime, path) in enumerate(sorted(previous, reverse=True)):
            if mtime <= cutoff or index >= LIMIT - 1:
                path.unlink()
    return run


def load(root, run):
    from ...campaigns.delivery.journal import _private

    valid(ID.fullmatch(run))
    with _directory(root) as directory:
        path = directory / (run + ".json")
        _private(path, directory=False)
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        valid(len(data) <= MAX_BYTES and _identity(data) == run)
        record = json.loads(data)
        _validate(record)
        valid(0 <= time.time_ns() - record["created_ns"] < LIFETIME)
        return record
