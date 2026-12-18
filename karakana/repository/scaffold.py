"""Prepare a complete file plan before making any exclusive-create writes."""

import json
from pathlib import Path
import re

from .files import encode, identifier, inventory, local, require

TEMPLATES = Path(__file__).with_name("templates")


def templates(folder):
    base = TEMPLATES / folder
    result = {p.relative_to(base).as_posix().removesuffix(".tmpl"): p.read_text(encoding="utf-8")
              for p in sorted(base.rglob("*.tmpl"))}
    require(result, "Install the packaged repository templates")
    return result


def label(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,79}", value)
            and value == value.strip(), "Use a short, single-line project or team name")
    return value


def fill(text, **values):
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", value)
    return text


def component_files(key, owner):
    directory = f"docs/components/{identifier(key)}"
    return {directory + "/" + name: fill(text, component=key, component_id=key, component_name=key,
                                          team=label(owner), policy_path=directory + "/component.json")
            for name, text in templates("component").items()}


def new_project(root, name, owner, key, example):
    require(not root.exists() or (root.is_dir() and all(p.name == ".git" for p in root.iterdir())),
            "Use an empty directory or project adopt for an existing project")
    if example:
        require(name is None and owner is None and key is None, "The example has its own name, owner and component")
        return templates("example")
    require(name and owner, "Specify --name and --owner or use --example")
    key = identifier(key or "core")
    files = templates("new-project")
    records = templates("records")
    files.update({"docs/product-specs/S1.md": records["spec.md"], "docs/design-docs/D1.md": records["decision.md"],
                  "docs/exec-plans/active/P1.md": records["plan.md"], "docs/design-docs/rule.md": records["rule.md"]})
    for path in files:
        files[path] = fill(files[path], project=label(name), team=label(owner), owner=owner, component=key,
                           spec_id="S1", decision_id="D1", plan_id="P1", id="P1")
    mapping = json.loads(files["repository.json"])
    mapping["records"].append("docs/design-docs/rule.md")
    files["repository.json"] = encode(mapping)
    return files | component_files(key, owner)


def adoption(root, name, owner, key, source, records, tests):
    identifier(key)
    modules = inventory(local(root, source), ".py")
    require(modules, "Select a Python import root with at least one module")
    for group in (records, tests):
        require(len(set(group)) == len(group), "Each reference must be unique")
        for path in group:
            require(local(root, path).is_file(), f"Missing project file {path}")
    base = "karakana-adoption"
    require(not (root / base).exists(), "An adoption directory already exists. Inspect the earlier pilot.")
    # Never infer that an observed dependency, an entry point or a test is approved.
    policy = dict(id=key, owner=label(owner), record=base + "/COMPONENT.md", tests=tests,
                  modules=dict.fromkeys(modules, "unclassified"), public=[], allow={}, external={}, uses=[])
    mapping = dict(version=1, project=label(name), source_root=source, document_root=base,
                   records=[*records, base + "/ADOPTION.md"], components=[base + "/component.json"])
    texts = templates("existing-project")
    texts.pop("repository.pilot.json")
    texts["COMPONENT.md"] = templates("component")["COMPONENT.md"]
    files = {base + "/" + (path + ".txt" if ".fragment." in path else path):
             fill(text, project=name, team=owner, component=key, component_id=key, component_name=key,
                  source_root=source, policy_path=base + "/component.json") for path, text in texts.items()}
    return files | {base + "/repository.json": encode(mapping), base + "/component.json": encode(policy)}


def generate(root, operation, write, **options):
    root = Path(root).absolute()
    require(root.resolve() == root, "Use a real project directory without links or traversal")
    if operation == "init":
        files = new_project(root, **options)
    elif operation == "adopt":
        files = adoption(root, **options)
    else:
        require(operation == "component" and root.is_dir(), "Select the existing project directory")
        files = component_files(**options)
        require(not local(root, "docs/components/" + options["key"]).exists(), "Component directory already exists")
    for name in files:
        path = local(root, name)
        require(not path.exists(), f"Refusing to replace {name}")
    if write:
        # Limit writes to a private, trusted checkout with one writer. Never
        # roll back a partial write by deleting files another process could own.
        for name, text in files.items():
            path = local(root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(text)
    if operation == "adopt":
        step = "Review every unclassified module, public entry, test and draft before enforcement."
    elif operation == "component":
        step = "Review paths and register the new component.json in your project map."
    elif options["example"]:
        step = "Run python3 -IB tests/test_shipping.py in the example."
    else:
        step = "Complete draft fields, source paths and tests before checking the project."
    return dict(operation=operation, status="created" if write else "preview", files=sorted(files),
                maps={k: json.loads(v) for k, v in files.items() if k.endswith(".json")}, next_step=step)
