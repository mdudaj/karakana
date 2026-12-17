"""Independent H3 acceptance data and external observations. No application imports."""

from contextlib import closing
import hashlib
from http.client import HTTPConnection, IncompleteRead
import json
import sqlite3


# Different names, input order, IDs, teams and distribution from Preview.
CSV = b"""id,name,team
K011,Lucy,Field
K003,Ali,Support
K001,Mo,Field
K002,Lily,Field
K004,Tim,Support
K005,Ida,Field
K006,Ada,Field
K007,Tom,Sales
K008,Ivy,Support
K009,Max,Sales
K010,Jo,Field
"""
ROWS = [
    ("K001", "Mo", "Field"), ("K002", "Lily", "Field"), ("K003", "Ali", "Support"),
    ("K004", "Tim", "Support"), ("K005", "Ida", "Field"), ("K006", "Ada", "Field"),
    ("K007", "Tom", "Sales"), ("K008", "Ivy", "Support"), ("K009", "Max", "Sales"),
    ("K010", "Jo", "Field"), ("K011", "Lucy", "Field"),
]
TEAMS = {"Field": 6, "Sales": 2, "Support": 3}
KEY = "upgrade-receipt"
AUDIT = [(KEY, hashlib.sha256(CSV).hexdigest(), 11, "coordinator")]


class Mismatch(AssertionError):
    """The service ran, but a named acceptance observation was wrong."""


class MalformedResponse(Mismatch):
    def __init__(self, status):
        super().__init__("malformed response")
        self.status = status


def expect(observed, expected, label):
    if observed != expected:
        raise Mismatch(label)


def fetch(port, path, data=None):
    with closing(HTTPConnection("127.0.0.1", port, timeout=5)) as client:
        if data is None:
            client.request("GET", path)
        else:
            client.request("POST", path, data, {"Content-Type": "text/csv", "Idempotency-Key": KEY})
        response = client.getresponse()
        try:
            body = response.read()
            return response.status, body if path == "/" else json.loads(body)
        except (ValueError, RecursionError, IncompleteRead):
            raise MalformedResponse(response.status) from None


def database(root):
    with closing(sqlite3.connect((root / "roster.db").as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        expect(db.execute("SELECT id,name,team FROM people ORDER BY id").fetchall(), ROWS, "stored people")
        expect(db.execute("SELECT request,checksum,total,actor FROM imports").fetchall(), AUDIT, "audit history")


def observe(root, ports, *, upgraded, fetch=fetch, database=database):
    database(root)
    for role in ("coordinator", "reviewer", "viewer"):
        status, page = fetch(ports[role], "/")
        expect(status, 200, "page status")
        expect(b"People by team" in page, upgraded, "page version")
        status, view = fetch(ports[role], "/roster")
        expect(status, 200, "roster status")
        if role == "viewer":
            expect(view, {"count": 11}, "viewer privacy")
        else:
            expected = {"count": 11, "people": [list(row) for row in ROWS], "audit": [["coordinator", 11]]}
            if upgraded:
                expected["teams"] = TEAMS
            expect(view, expected, role + " roster")
    for role in ("viewer", "reviewer"):
        expect(fetch(ports[role], "/imports", CSV)[0], 403, role + " write")
    expect(fetch(ports["coordinator"], "/imports", CSV), (200, {"count": 11, "replayed": True}), "retry receipt")
    expect(fetch(ports["coordinator"], "/imports", CSV + b"\n")[0], 409, "conflict")
    database(root)
