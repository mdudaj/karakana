"""Read-only project checks. Never import or run the inspected project."""

import ast
import hashlib
from importlib.util import resolve_name
from pathlib import Path
import shlex

from .policy import load


def imports(tree, package, modules):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            try:
                base = resolve_name("." * node.level + (node.module or ""), package)
            except ImportError as exc:
                raise ValueError(f"Invalid relative import on line {node.lineno}") from exc
            for alias in node.names:
                child = f"{base}.{alias.name}"
                yield node.lineno, child if child in modules else base


def boundaries(policy, report):
    prefix = policy.project.get("package")
    packages = {prefix} if prefix else {m.partition(".")[0] for m in policy.modules}
    for file, (c, layer, module) in sorted(policy.owned.items()):
        path = policy.project["source_root"] + "/" + file
        package = module if Path(file).name == "__init__.py" else module.rpartition(".")[0]
        try:
            source = (policy.root / path).read_bytes()
            tree = ast.parse(source, filename=path)
            edges = sorted(set(imports(tree, package, policy.modules)))
        except (ValueError, SyntaxError) as exc:
            report("SOURCE", path, str(exc), "Repair the Python module.", getattr(exc, "lineno", None),
                   component=c["id"])
            continue
        for line, target in edges:
            if target in policy.modules:
                dep = policy.modules[target]
                other, role, _ = policy.owned[dep]
                if c is other:
                    permitted = role in c["allow"][layer]
                else:
                    permitted = other["id"] in c["uses"] and dep in other["public"]
                kind = other["id"] + "/" + role
            else:
                internal = any(target == p or target.startswith(p + ".") for p in packages)
                permitted = not internal and target in c["external"][layer]
                kind = "unmapped" if internal else "external"
            if not permitted:
                report("EDGE", path, f"{c['id']}/{layer} cannot import {target} ({kind}).",
                       f"Move the dependency to a permitted layer or use a declared public entry. "
                       f"Allowed layers {c['allow'][layer]}. See {c['record']}.", line,
                       component=c["id"], layer=layer, target=target, source=hashlib.sha256(source).hexdigest())


def audit(root, manifest, focus=None, *, summarize=None):
    failures = []
    result = dict(scope="repository", failures=failures)
    rerun = "karakana harness check --map " + shlex.quote(manifest)

    def report(code, path, reason, repair, line=None, **context):
        location = path + (f":{line}" if line else "")
        failures.append(dict(id=code, location=location, path=path, line=line, reason=reason,
                             repair=repair, rerun=rerun, **context))

    try:
        policy = load(root, manifest)
        result.update(project=policy.project["project"], components=len(policy.components), modules=len(policy.owned))
        if focus is not None:
            result.update(policy.describe(focus), rerun=rerun)
        else:
            from .knowledge import knowledge
            boundaries(policy, report)
            result["records"] = knowledge(policy, report)
            if summarize:
                summarize(policy, result, report)
    except (OSError, ValueError, RuntimeError, TypeError, OverflowError) as exc:
        report("MAP", manifest, str(exc), "Restore the referenced files and complete the version 1 map.")
    result["status"] = "failed" if failures else "passed"
    return result
