"""Read-only drift checks for the Karakana development checkout."""

from pathlib import Path

from .. import rules
from ..boundaries import violations
from .expectations import EXPECTED

INDEX = "karakana/harness/rules.py"
INVENTORY = "karakana/harness/maintenance/expectations.py"
VERIFY = ["karakana harness maintain", "karakana harness check", "python -m pytest -q"]


def local_file(root, name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        return False
    path = root / relative
    try:
        return path.resolve() == path and path.is_file()
    except (OSError, RuntimeError, ValueError):
        return False


def scan(root: Path, commands):
    from .documents import documents
    from .enforcement import enforcement

    findings = []

    def report(kind, path, reason, repair, line=None):
        findings.append(dict(kind=kind, path=path, line=line, reason=reason, repair=repair))

    # An installed CLI can inspect a matching archive. Never silently check the
    # installed index or command definitions in place of a changed checkout.
    source = Path(__file__).resolve().parents[3]
    for name in ("karakana/__init__.py", INDEX, INVENTORY, "karakana/harness/commands.py",
                 "karakana/harness/boundaries.py", "karakana/harness/diagnostics/commands.py",
                 "karakana/harness/diagnostics/events.py", "karakana/harness/maintenance/__init__.py",
                 "karakana/harness/maintenance/documents.py", "karakana/harness/maintenance/enforcement.py"):
        if not local_file(root, name) or (source / name).read_bytes() != (root / name).read_bytes():
            report("checkout", name, "The running harness does not match this checkout.",
                   "Restore the local source or run python -m karakana harness maintain from its root.")
    if not findings:
        documents(root, commands, report)
        if (root / "repository.json").exists() or (root / "repository.json").is_symlink():
            from ...repository.audit import audit
            for f in audit(root, "repository.json")["failures"]:
                report(f["id"], f["path"], f["reason"], f["repair"], f["line"])
        enforcement(root, report)
        if all(local_file(root, rules.DELIVERY + name) for name in rules.READINESS):
            for where, reason in violations(root):
                path, _, line = where.partition(":")
                report("boundary", path, reason, rules.CLOCK.repair, int(line) if line else None)

    findings.sort(key=lambda f: (f["path"], f["line"] or 0, f["kind"], f["reason"]))
    proposal = None
    if findings:
        proposal = dict(files=sorted({f["path"] for f in findings}), verify=VERIFY,
                        review="Request independent review of the repair and any change to expectations.")
    return dict(status="drift" if findings else "clean", findings=findings, proposal=proposal,
                rules=len(EXPECTED), minimum_cases=sum(sum(t.values()) for _, t in EXPECTED.values()))
