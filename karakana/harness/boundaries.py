"""Local dependency rules for the pure decision modules, independent of live controllers."""

import ast

from .rules import DELIVERY, READINESS

# Allow specific helpers from the mixed manifest module. Its operational
# functions and other delivery layers are outside the projection boundary.
_IMPORTS = {
    "contract.py": {"re", "..manifest.RESOURCE", "..manifest.SLUG", "..manifest.digest"},
    "selection.py": set(),
    "readiness.py": {"..manifest.packed", ".contract.binding", ".contract.validate",
                     ".selection.context_report", ".selection.schedule", ".selection.target_conflict"},
}


def violations(root):
    for name in READINESS:
        path = DELIVERY + name
        try:
            module = ast.parse((root / path).read_bytes())
        except (OSError, SyntaxError, ValueError, UnicodeError):
            yield path, "Restore the readable Python module."
            continue
        for node in ast.walk(module):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                prefix = ""
                if isinstance(node, ast.ImportFrom):
                    prefix = "." * node.level + ((node.module + ".") if node.module else "")
                for alias in node.names:
                    target = prefix + alias.name
                    if target not in _IMPORTS[name]:
                        yield f"{path}:{node.lineno}", f"Dependency {target} crosses the decision boundary."
            elif isinstance(node, ast.Name) and node.id in {"open", "__import__", "exec", "eval", "__builtins__"}:
                yield f"{path}:{node.lineno}", f"Use of {node.id} crosses the decision boundary."
