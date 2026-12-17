"""Compare current checks with independently reviewed expectations."""

import ast
from functools import lru_cache

from .. import rules
from . import EXPECTED, INDEX, INVENTORY, local_file


def _has_check(node):
    for stmt in node.body:
        for item in ast.walk(stmt):
            if isinstance(item, (ast.Call, ast.Raise)):
                return True
            if isinstance(item, ast.Assert) and not isinstance(item.test, ast.Constant):
                return True
    return False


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
    if not test or not _has_check(test):
        report("gate", gate, "The PR maintenance test is missing or empty.",
               "Restore test_repository_maintenance and run pytest with a deliberate defect.")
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
