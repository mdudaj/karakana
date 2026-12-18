"""Run focused regression checks and reject incomplete evidence."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from .boundaries import violations
from .rules import CLOCK


def fingerprint(root):
    paths = [root / "pyproject.toml", root / "karakana/campaigns/delivery/preview/page.html"]
    for name in ("karakana", "tests", "docs/examples"):
        paths.extend((root / name).rglob("*.py"))
    paths.append(root / "docs/examples/roster-readiness.json")
    entries = []
    for path in sorted(paths):
        if path.resolve() != path or not path.is_file():
            raise OSError("Expected regular checkout files")
        entries.append((path.relative_to(root).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()))
    return hashlib.sha256(json.dumps(entries).encode()).hexdigest()


def _run(root, selectors, report):
    # Run with the development interpreter, importing the checkout under test.
    env = dict(os.environ, PYTEST_ADDOPTS="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               PYTHONPATH=str(root), PYTHONPYCACHEPREFIX=str(report.parent / "cache"))
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
           "--junitxml", str(report), *selectors]
    return subprocess.run(cmd, cwd=root, env=env, timeout=240, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode


def _results(root, selectors):
    with TemporaryDirectory(prefix="karakana-check-") as work:
        report = Path(work) / "results.xml"
        code = _run(root, selectors, report)
        rows = ElementTree.parse(report).findall(".//testcase")
    counts = dict.fromkeys(selectors, 0)
    incomplete = set()
    for case in rows:
        name = case.get("name", "").partition("[")[0]
        module = case.get("classname", "").replace(".", "/")
        selector = f"{module}.py::{name}"
        if selector in counts and not any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
            counts[selector] += 1
        elif selector in counts:
            incomplete.add(selector)
    return code, counts, incomplete


def check(root, rules, scope):
    failures = []

    def fail(rule, location, reason, rerun="python -m karakana harness check"):
        failures.append(dict(id=rule.id, location=location, reason=reason, repair=rule.repair,
                             rerun=rerun))

    before = fingerprint(root)
    if CLOCK in rules:
        for location, reason in violations(root):
            fail(CLOCK, location, reason)
    if (root / "repository.json").exists() or (root / "repository.json").is_symlink():
        from ..repository.audit import audit
        failures.extend(audit(root, "repository.json")["failures"])
    counts = {}
    incomplete = set()
    # Avoid importing a candidate with an already invalid decision boundary.
    if not failures:
        selectors = [test for rule in rules for test in rule.tests]
        try:
            code, counts, incomplete = _results(root, selectors)
        except (OSError, subprocess.SubprocessError, ElementTree.ParseError):
            code = 1
        for rule in rules:
            for test, minimum in zip(rule.tests, rule.minimum_cases, strict=True):
                if test in incomplete or counts.get(test, 0) < minimum:
                    fail(rule, test, f"Expected at least {minimum} passing cases with no skips. Inspect this test.",
                         "python -m pytest -q " + test)
        if code and not failures:
            fail(rules[0], "pytest", "The test process failed. Check the development environment.")
    if before != fingerprint(root):
        fail(rules[0], "checkout", "Inputs changed during verification. Run the checks again.")
    return dict(status="failed" if failures else "passed", scope=scope, fingerprint=before,
                rules=[rule.id for rule in rules], failures=failures,
                passed=sum(counts.values()))
