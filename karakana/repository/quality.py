"""Compare static observations with a separately reviewed, exact debt register."""

from datetime import date, datetime, timezone
import hashlib
import json
import re
import shlex

from .audit import audit
from .files import require
from .policy import read


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def register(root, name, expected, today):
    data = read(root, name, "version policy debt")
    require(type(data["version"]) is int and data["version"] == 1 and isinstance(data["debt"], list),
            "Supply a version 1 quality register with a debt list")
    require(data["policy"] == expected, "Protected scope or policy changed. Review the boundary diff independently.")
    result = {}
    for item in data["debt"]:
        require(isinstance(item, dict) and item.keys() == {"fingerprint", "owner", "expires", "reason", "remedy"}
                and all(isinstance(v, str) and v.strip() for v in item.values()),
                "Each debt entry needs a fingerprint, owner, expiry, reason and remedy")
        key = item["fingerprint"]
        require(re.fullmatch("[0-9a-f]{64}", key) and key not in result, "Invalid or duplicate debt fingerprint")
        expiry = date.fromisoformat(item["expires"])
        require(expiry.isoformat() == item["expires"], "Use YYYY-MM-DD for debt expiry")
        require(expiry > today, f"Debt {key} expired on {expiry}. {item['owner']} should {item['remedy']}")
        result[key] = item
    return result


def quality(root, manifest, baseline=None, *, today=None):
    today = today or datetime.now(timezone.utc).date()
    rerun = "karakana harness quality --map " + shlex.quote(manifest)
    if baseline is not None:
        rerun += " --baseline " + shlex.quote(baseline)

    def summarize(policy, result, report):
        signature = digest(dict(project=policy.project, components=policy.components))
        rows = {key: dict(owner=c["owner"], record=c["record"], modules=len(c["modules"]), tests=c["tests"],
                          behavior="unverified", new=0, known=0, status="clean")
                for key, c in sorted(policy.components.items())}
        result.update(policy=signature, as_of=today.isoformat(), by_component=rows, debt=[], baseline=baseline)
        known = {}
        if baseline is not None:
            try:
                known = register(root, baseline, signature, today)
            except (OSError, ValueError, RuntimeError, OverflowError) as exc:
                report("BASELINE", baseline, str(exc), "Restore the reviewed register or retire the exception.")
        blocking = []
        for f in result["failures"]:
            if f["id"] == "EDGE":
                fingerprint = digest({k: f[k] for k in ("component", "layer", "path", "source", "line", "target")})
                f["fingerprint"] = fingerprint
                if fingerprint in known:
                    result["debt"].append(dict(f, **known.pop(fingerprint)))
                    rows[f["component"]]["known"] += 1
                    continue
            blocking.append(f)
        result["failures"][:] = blocking
        for key in sorted(known):
            report("STALE", baseline, f"Unmatched exception {key} for {known[key]['owner']}.",
                   "Confirm the repair or change and remove the obsolete debt entry.")
        for f in result["failures"]:
            affected = [k for k, row in rows.items()
                        if k == f.get("component") or row["record"] == f["path"]]
            for key in affected or rows:
                rows[key]["new"] += 1
        for row in rows.values():
            row["status"] = "failed" if row["new"] else "debt" if row["known"] else "clean"

    result = audit(root, manifest, summarize=summarize)
    for f in result["failures"]:
        f["rerun"] = rerun
    if not result["failures"]:
        result["status"] = "debt" if result["debt"] else "clean"
    return result
