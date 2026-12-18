"""Bind an external qualification report to the exact mapped files in a stable checkout."""

from hashlib import sha256
import shlex

from .audit import audit
from .files import require
from .policy import read, regular, strings
from .quality import digest

OUTCOMES = ("change", "denial", "recovery", "review")


def candidate(policy, manifest, guide, architecture):
    project = policy.project
    records = set(project["records"])
    require(guide != architecture and {guide, architecture} <= records,
            "Index the entry guide and architecture record before onboarding")
    tests = set()
    paths = {manifest, *records, *project["components"]}
    for c in policy.components.values():
        paths.add(c["record"])
        tests.update(c["tests"])
    paths.update(project["source_root"] + "/" + file for file in policy.owned)
    files = {name: sha256(regular(policy.root, name).read_bytes()).hexdigest()
             for name in sorted(paths | tests)}
    return digest(dict(files=files, guide=guide, architecture=architecture)), sorted(tests), files


def verify(root, evidence, expected, tests, inputs):
    proof = read(root, evidence, "version candidate author reviewer tests outcomes")
    require(type(proof["version"]) is int and proof["version"] == 1 and proof["candidate"] == expected,
            "Collect fresh evidence for this mapped candidate")
    for field in ("author", "reviewer"):
        name = proof[field]
        require(isinstance(name, str) and name.isprintable() and name.strip(), f"Identify the {field}")
    require(proof["author"].strip().casefold() != proof["reviewer"].strip().casefold(),
            "Obtain independent review of this candidate")
    require(strings(proof["tests"]) and sorted(proof["tests"]) == tests,
            "Report results for all mapped test files")
    outcomes = proof["outcomes"]
    require(isinstance(outcomes, dict) and outcomes.keys() == set(OUTCOMES),
            "Supply change, denial, recovery and review outcomes")
    hashes = {}
    for key in OUTCOMES:
        item = outcomes[key]
        require(isinstance(item, dict) and item.keys() == {"status", "artifact", "sha256"}
                and item["status"] == "passed", f"Missing or failed {key} evidence")
        path = item["artifact"]
        require(isinstance(path, str) and path != evidence and path not in inputs,
                f"Provide a separate {key} result artifact")
        data = regular(root, path).read_bytes()
        hashes[key] = sha256(data).hexdigest()
        require(data.strip() and hashes[key] == item["sha256"], f"Restore the verified {key} artifact")
    require(hashes["review"] not in {hashes[k] for k in ("change", "denial", "recovery")},
            "Provide the independent review separately from test output")


def doctor(root, manifest, *, guide="AGENTS.md", architecture="ARCHITECTURE.md", static=False, evidence=None):
    def qualify(policy, result, report):
        if result["failures"]:
            return
        fingerprint, tests, files = candidate(policy, manifest, guide, architecture)
        result.update(candidate=fingerprint, tests=tests, outcomes=list(OUTCOMES), guide=guide,
                      architecture=architecture, mapped_files=len(files))
        if static:
            require(evidence is None, "Choose either --static or --evidence")
            result["evidence_template"] = dict(
                version=1, candidate=fingerprint, tests=tests, author="", reviewer="",
                outcomes={key: dict(status="pending", artifact="", sha256="") for key in OUTCOMES})
            return
        try:
            require(evidence is not None, "Qualification requires trusted --evidence or use --static for discovery")
            verify(root, evidence, fingerprint, tests, files)
        except (ValueError, OSError, RuntimeError, TypeError, OverflowError) as exc:
            report("EVIDENCE", evidence or manifest, str(exc), "Recheck all journeys and independent review.")

    result = audit(root, manifest, summarize=qualify)
    result["status"] = "held" if result["failures"] else "static-only" if static else "evidence-complete"
    args = ["karakana", "harness", "doctor", "--map", manifest, "--guide", guide, "--architecture", architecture]
    args += ["--static"] if static else ["--evidence", evidence or "REPORT.json"]
    for failure in result["failures"]:
        failure["rerun"] = shlex.join(args)
    result["authority"] = "none"
    result["verification"] = "Static and artifact integrity only. The host must authenticate observations and reviewers."
    return result
