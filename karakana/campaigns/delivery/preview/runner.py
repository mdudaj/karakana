"""Run a fixed, packaged fixture and verify its behavior from outside the server."""

from contextlib import closing, contextmanager
import hashlib
import http.client
import json
from pathlib import Path
import selectors
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory


_MODULE_CODE = sys._getframe().f_code


class PreviewError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise PreviewError(message)


TEAMS = ("Operations", "Research", "Design")
PEOPLE = [(f"R{i:03d}", name, TEAMS[(i - 1) % 3]) for i, name in enumerate((
    "Amina K.", "Jonas M.", "Neema S.", "Daniel T.", "Farida P.", "Peter A.",
    "Grace J.", "Isaac L.", "Zara N.", "Maria B.", "Noah R."), 1)]


def sample(invalid):
    rows = list(PEOPLE)
    if invalid:
        rows[-1] = (*rows[-1][:2], "")
    return ("id,name,team\n" + "".join(",".join(row) + "\n" for row in rows)).encode()


def assets():
    source = Path(__file__).parent
    return {"roster.py": (source / "roster.py").read_bytes(),
            "page.html": (source / "page.html").read_bytes(),
            "invalid.csv": sample(True), "corrected.csv": sample(False)}


def fingerprint(files):
    return hashlib.sha256(b"".join(hashlib.sha256(files[k]).digest() for k in sorted(files))).hexdigest()


def stage(root, files=None):
    for name, content in (files or assets()).items():
        with (root / name).open("xb") as output:
            output.write(content)


@contextmanager
def server(root, *, interrupt=False, start_new_session=True):
    args = [sys.executable, "-I", "-B", "roster.py"]
    if interrupt:
        args.append("--interrupt")
    with subprocess.Popen(args, cwd=root, env={}, start_new_session=start_new_session,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                require(selector.select(timeout=8), "Roster process did not start in time")
                raw = process.stdout.readline(1024)
            require(raw, "Roster process failed to start")
            ports = json.loads(raw)
            yield ports
            if interrupt:
                require(process.wait(timeout=5) == 71, "Expected interruption after commit")
            else:
                require(process.poll() is None, "Roster process exited unexpectedly")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def request(port, path, data=None, *, key="roster-1"):
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as client:
        if data is None:
            client.request("GET", path)
        else:
            client.request("POST", path, data, {"Content-Type": "text/csv", "Idempotency-Key": key})
        response = client.getresponse()
        return response.status, response.read()


def inspect_database(root, expected):
    """Inspect both tables independently. Fail even if a wrong roster has the right size."""
    uri = (root / "roster.db").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        records = db.execute("SELECT id,name,team FROM people ORDER BY id").fetchall()
        imports = db.execute("SELECT request,checksum,total,actor FROM imports").fetchall()
    require(records == expected, "Stored roster differs from the expected people")
    audit = [("roster-1", hashlib.sha256(sample(False)).hexdigest(), 11, "coordinator")] if expected else []
    require(imports == audit, "Unexpected audit history or duplicate import")
    return len(records), len(imports)


def exercise(root, files, context, *, check=lambda: None):
    def fetch(*args):
        check()
        return request(*args)

    def view(ports, role):
        status, body = fetch(ports[role], "/roster")
        require(status == 200, f"{role} could not open the roster")
        return json.loads(body)

    stage(root, files)
    require("policy" in context and "import" in context, "Required guidance is unavailable")
    paths = json.loads(context["import"])
    check()
    with server(root, interrupt=True) as ports:
        status, valid = fetch(ports["coordinator"], paths["valid"])
        require(status == 200 and valid == sample(False), "Incorrect corrected roster download")
        status, invalid = fetch(ports["coordinator"], paths["invalid"])
        require(status == 200 and invalid == sample(True), "Incorrect invalid roster download")
        status, page = fetch(ports["coordinator"], "/")
        require(status == 200 and b'for="file"' in page, "Missing coordinator form")
        require(view(ports, "reviewer")["people"] == [], "Expected a clean roster")
        inspect_database(root, [])
        for role in ("reviewer", "viewer"):
            require(fetch(ports[role], "/imports", valid)[0] == 403, f"{role} could import")
        status, error = fetch(ports["coordinator"], "/imports", invalid)
        require(status == 422 and "Row 12" in json.loads(error)["error"], "Missing row correction")
        rejected, _ = inspect_database(root, [])
        try:
            fetch(ports["coordinator"], "/imports", valid)
        except http.client.RemoteDisconnected:
            pass
        else:
            raise PreviewError("The deliberate response loss did not occur")
    corrected, _ = inspect_database(root, PEOPLE)
    check()
    with server(root) as ports:
        restored, _ = inspect_database(root, PEOPLE)
        reviewer = view(ports, "reviewer")
        require(reviewer == {"people": [list(p) for p in PEOPLE], "count": 11,
                             "audit": [["coordinator", 11]]}, "Reviewer handoff failed")
        require(view(ports, "viewer") == {"count": 11}, "Viewer received restricted fields")
        status, reply = fetch(ports["coordinator"], "/imports", valid)
        require(status == 200 and json.loads(reply) == {"count": 11, "replayed": True},
                "Retry did not return the original receipt")
        require(fetch(ports["coordinator"], "/imports", invalid)[0] == 409, "Request key was rebound")
        require(view(ports, "reviewer") == reviewer, "Retry changed visible records")
        retried, audits = inspect_database(root, PEOPLE)
    require(all((root / name).read_bytes() == data for name, data in files.items()), "Candidate changed")
    return {"invalid": rejected, "corrected": corrected, "restart": restored, "retry": retried,
            "audit": audits, "lost_response": True, "conflict": True, "handoff": True,
            "denial": True, "clean-start": True, "launch": True, "recovery": True, "persistence": True}


@contextmanager
def interactive(*, team_summary=False):
    with TemporaryDirectory(prefix="karakana-roster-") as directory:
        root = Path(directory)
        from . import teams

        stage(root, teams.assets() if team_summary else assets())
        with server(root) as ports:
            yield ports


def wait_for_exit(ports):
    """Keep interactive mode alive only while the app remains reachable."""
    import time

    while True:
        time.sleep(5)
        require(request(ports["viewer"], "/roster")[0] == 200, "Preview stopped")
