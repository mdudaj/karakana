"""Disposable loopback application. Runs as a standalone isolated Python process."""

from contextlib import closing
import csv
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from threading import Thread

DB = "roster.db"
ROLES = ("coordinator", "reviewer", "viewer")


def parse(data):
    try:
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
    except (UnicodeError, csv.Error):
        raise ValueError("Choose a UTF-8 CSV file with complete rows.") from None
    if not rows or rows[0] != ["id", "name", "team"]:
        raise ValueError("Use id,name,team as the first row.")
    if not 1 <= len(rows) - 1 <= 100:
        raise ValueError("Include between 1 and 100 people.")
    seen = set()
    for line, row in enumerate(rows[1:], 2):
        if len(row) != 3:
            raise ValueError(f"Row {line} needs three fields.")
        identifier, name, team = row
        if not re.fullmatch(r"[A-Z][0-9]{3}", identifier) or identifier in seen:
            raise ValueError(f"Row {line} needs a unique ID such as R011.")
        seen.add(identifier)
        for label, value in (("name", name), ("team", team)):
            if not value.strip():
                raise ValueError(f"Row {line} is missing a {label}. Add it and try again.")
            if len(value) > 60 or not any(c.isalpha() for c in value) or not all(
                c.isalpha() or c in " -'." for c in value
            ):
                raise ValueError(f"Check the {label} in row {line}. Use up to 60 letters and spaces.")
    return rows[1:]


def save(key, data):
    checksum = hashlib.sha256(data).hexdigest()
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT request, checksum, total FROM imports").fetchone()
        if previous:
            if (key, checksum) == previous[:2]:
                return 200, {"count": previous[2], "replayed": True}
            return 409, {"error": "This preview already has a roster. Start a new preview to import another."}
        rows = parse(data)
        db.executemany("INSERT INTO people VALUES (?,?,?)", rows)
        db.execute("INSERT INTO imports VALUES (?,?,?,?)", (key, checksum, len(rows), "coordinator"))
    return 201, {"count": len(rows), "replayed": False}


def read(role):
    with closing(sqlite3.connect(DB)) as db:
        db.execute("BEGIN")
        result = {"count": db.execute("SELECT count(*) FROM people").fetchone()[0]}
        if role != "viewer":
            result["people"] = db.execute("SELECT id,name,team FROM people ORDER BY id").fetchall()
            result["audit"] = db.execute("SELECT actor,total FROM imports").fetchall()
        return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, value, kind="application/json"):
        if kind == "application/json":
            value = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(value)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                         "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(value)

    def valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error": "Local preview only."})
        if self.path == "/":
            html = Path("page.html").read_text(encoding="utf-8")
            html = html.replace("@role@", self.server.role)
            for role, port in self.server.ports.items():
                html = html.replace(f"@{role}-port@", str(port))
            return self.reply(200, html.encode(), "text/html; charset=utf-8")
        if self.path == "/roster":
            return self.reply(200, read(self.server.role))
        if self.path in ("/invalid.csv", "/corrected.csv") and self.server.role == "coordinator":
            return self.reply(200, Path(self.path[1:]).read_bytes(), "text/csv; charset=utf-8")
        self.reply(404, {"error": "Unknown preview resource."})

    def do_POST(self):
        self.connection.settimeout(5)
        if not self.valid_host() or self.server.role != "coordinator":
            return self.reply(403, {"error": "Only the coordinator can import a roster."})
        if self.path != "/imports":
            return self.reply(404, {"error": "Unknown preview resource."})
        if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{self.server.server_port}"):
            return self.reply(403, {"error": "Use the coordinator page."})
        if self.headers.get_content_type() != "text/csv":
            return self.reply(415, {"error": "Choose a CSV file."})
        key = self.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[a-zA-Z0-9-]{1,64}", key):
            return self.reply(400, {"error": "Missing import identifier."})
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,5}", length) or int(length) > 65536:
            return self.reply(413, {"error": "Choose a CSV no larger than 64 KB."})
        data = self.rfile.read(int(length))
        if len(data) != int(length):
            return self.reply(400, {"error": "The upload was interrupted. Retry the same file."})
        try:
            status, result = save(key, data)
        except ValueError as exc:
            return self.reply(422, {"error": str(exc) + " No rows were saved."})
        if status == 201 and self.server.interrupt:
            os._exit(71)  # Test fault after commit, before sending a single response byte.
        self.reply(status, result)


def serve():
    os.umask(0o077)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS people(id TEXT PRIMARY KEY, name TEXT, team TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS imports(request TEXT PRIMARY KEY, checksum TEXT, total INTEGER, actor TEXT)")
    servers = {role: ThreadingHTTPServer(("127.0.0.1", 0), Handler) for role in ROLES}
    ports = {role: server.server_port for role, server in servers.items()}
    for role, server in servers.items():
        server.role = role
        server.ports = ports
        server.interrupt = "--interrupt" in sys.argv
        Thread(target=server.serve_forever, daemon=True).start()
    print(json.dumps(ports), flush=True)
    sys.stdin.buffer.read(1)  # Parent exit closes the pipe, including an unexpected exit.


if __name__ == "__main__":
    serve()
