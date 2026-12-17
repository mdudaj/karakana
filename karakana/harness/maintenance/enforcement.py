"""Compare current checks with independently reviewed expectations."""

import ast
from functools import lru_cache

from .. import rules
from . import EXPECTED, INDEX, INVENTORY, local_file


def _has_check(node):
    for item in ast.walk(node):
        if isinstance(item, ast.Assert) and not isinstance(item.test, ast.Constant):
            return True
        if isinstance(item, ast.Call) and ast.unparse(item.func) in ("expect", "pytest.raises"):
            return True
    return False


def _checks_scan(node):
    # This specific gate must assert on the result of the zero-exit CLI run.
    return node and any(
        isinstance(call, ast.Call) and ast.unparse(call) == "invoke(0)"
        for stmt in node.body if isinstance(stmt, ast.Assert)
        for call in ast.walk(stmt.test)
    )


def enforcement(root, report):
    @lru_cache(None)
    def functions(path):
        if not local_file(root, path):
            return {}
        try:
            tree = ast.parse((root / path).read_bytes())
        except (OSError, SyntaxError, ValueError, RecursionError):
            return {}
        return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

    gate = "tests/test_harness_maintenance.py"
    test = functions(gate).get("test_repository_maintenance")
    if not _checks_scan(test):
        report("gate", gate, "The PR maintenance test no longer asserts a successful scan.",
               "Restore test_repository_maintenance and run pytest with a deliberate defect.")
    for paths, scope in (([], "all"), (["unmapped.file"], "full-fallback"),
                         ([rules.DELIVERY + "contract.py"], "full-fallback"),
                         ([rules.DELIVERY + "readiness.py", "unmapped.file"], "full-fallback")):
        if rules.select(paths) != (rules.RULES, scope):
            report("selection", INDEX, f"Expected all rules for {', '.join(paths) or 'the default selection'}.",
                   "Run all rules when paths are absent, shared or unknown.")
    active = {r.id: r for r in rules.RULES}
    if len(active) != len(rules.RULES):
        report("rule", INDEX, "Duplicate rule IDs hide which guarantee applies.", "Give each rule a unique ID.")
    for key in sorted(active.keys() - EXPECTED.keys()):
        report("inventory", INVENTORY, f"Rule {key} has no reviewed expectations.",
               "Review its protected paths, independent tests and case counts before adding them.")
    for key, (paths, minimum) in EXPECTED.items():
        rule = active.get(key)
        if not rule:
            report("rule", INDEX, f"Missing rule {key}.", "Restore the rule and include it in RULES.")
            continue
        for field in ("owner", "requirement", "reason", "example", "repair"):
            if not isinstance(getattr(rule, field, None), str) or not getattr(rule, field).strip():
                report("guidance", INDEX, f"{key} lacks {field}.", f"Supply a concrete {field} for {key}.")
        for item in sorted((set(rule.paths) - paths) | (set(rule.tests) - minimum.keys())):
            report("inventory", INVENTORY, f"{key} has no baseline for {item}.",
                   "Check the new mapping or test and include its reviewed expectation.")
        for path in sorted(paths | set(rule.paths)):
            if path not in rule.paths or rule not in rules.select([path])[0]:
                report("selection", INDEX, f"{path} no longer selects {key}.",
                       f"Restore the path mapping and selection of {key}.")
            elif not local_file(root, path):
                report("source", path, f"{key} needs this checkout file.",
                       "Restore the file or review the replacement and its mapping together.")
        if len(set(rule.tests)) != len(rule.tests) or len(rule.tests) != len(rule.minimum_cases):
            report("selector", INDEX, f"{key} has duplicate or unpaired tests.",
                   "Pair every distinct test with exactly one minimum count.")
        counts = dict(zip(rule.tests, rule.minimum_cases))
        for selector in sorted(minimum.keys() | counts.keys()):
            count = counts.get(selector)
            required = minimum.get(selector, 1)
            if type(count) is not int or count < required:
                found = str(count) if type(count) is int else "missing or invalid"
                report("minimum", INDEX, f"{key} requires {selector} with at least {required} cases. Found {found}.",
                       "Restore the selector and minimum. Check the actual passing count.")
            path, _, symbol = selector.partition("::")
            node = functions(path).get(symbol)
            if not node:
                report("test", path, f"Missing or unreadable {symbol} for {key}.",
                       "Restore the independent test and confirm its collected name.")
            elif not _has_check(node):
                report("test", path, f"{symbol} has no executable check for {key}.",
                       "Exercise a deliberate defect and assert the expected result.", node.lineno)
