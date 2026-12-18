"""Resolve a v1 map into the single owner and layer of each Python module."""

from dataclasses import dataclass
import json
from pathlib import Path

from .files import identifier, inventory, local, relative, require


def unique(entries):
    result = {}
    for key, value in entries:
        require(key not in result, f"Duplicate field {key}")
        result[key] = value
    return result


def regular(root, name):
    path = local(root, name)
    require(path.is_file(), f"Restore {name} or correct the mapping")
    return path


def read(root, name, fields, optional=""):
    text = regular(root, name).read_text(encoding="utf-8")
    try:
        data = json.loads(text, object_pairs_hook=unique)
    except ValueError as exc:
        raise ValueError(f"Repair JSON in {name}. {exc}") from exc
    require(isinstance(data, dict) and set(fields.split()) <= data.keys() <= set((fields+" "+optional).split()),
            f"Check fields in {name}. Expected {fields}")
    require("{{" not in text, f"Complete draft values in {name}")
    return data


def strings(items):
    return (isinstance(items, list) and all(isinstance(s, str) and s.strip() for s in items)
            and len(items) == len(set(items)))


def dotted(name):
    return isinstance(name, str) and all(x.isidentifier() for x in name.split("."))


def component(root, name):
    c = read(root, name, "id owner record tests modules public allow external uses")
    identifier(c["id"])
    require(isinstance(c["owner"], str) and c["owner"].strip(), f"Assign an owner in {name}")
    regular(root, c["record"])
    require(strings(c["tests"]) and c["tests"] and strings(c["public"]) and c["public"]
            and strings(c["uses"]), f"List tests, public entries and uses in {name}")
    for test in c["tests"]:
        require(regular(root, test).read_bytes().strip(), f"Supply test cases in {test}")
    allowed = c["allow"]
    require(isinstance(allowed, dict) and allowed and isinstance(c["external"], dict)
            and set(c["external"]) == set(allowed), f"Align layers and external policy in {name}")
    for layer, edges in allowed.items():
        external = c["external"][layer]
        require(layer.strip() and layer != "unclassified" and strings(edges) and set(edges) <= set(allowed)
                and strings(external) and all(map(dotted, external)), f"Invalid policy for {layer} in {name}")
    require(isinstance(c["modules"], dict) and set(c["public"]) <= set(c["modules"]),
            f"Public entries must be owned in {name}")
    return c


@dataclass(frozen=True)
class Policy:
    root: Path
    project: dict
    components: dict
    owned: dict
    modules: dict

    def describe(self, path):
        file = relative(path).relative_to(self.project["source_root"]).as_posix()
        require(file in self.owned, f"Map {path} to its owning component")
        c, layer, module = self.owned[file]
        return dict(component=c["id"], owner=c["owner"], module=module, layer=layer, record=c["record"],
                    tests=c["tests"], public=c["public"], allowed_layers=c["allow"][layer],
                    external=c["external"][layer], uses={k: self.components[k]["public"] for k in c["uses"]})


def load(root, manifest):
    project = read(root, manifest, "version project source_root document_root records components", "package karakana_reference")
    require(type(project["version"]) is int and project["version"] == 1 and
            isinstance(project["project"], str) and project["project"].strip(), "Name a version 1 project")
    for key in ("records", "components"):
        require(project[key] and strings(project[key]), f"Supply unique project {key}")
    source = local(root, project["source_root"])
    require(local(root, project["document_root"]).is_dir(), "Restore the document root")
    prefix = project.get("package", "")
    require(prefix == "" or dotted(prefix), "Use a dotted package name")
    owned, modules, components = {}, {}, {}
    for name in project["components"]:
        c = component(root, name)
        require(c["id"] not in components, f"Duplicate component in {name}")
        components[c["id"]] = c
        for file, layer in c["modules"].items():
            require(file.endswith(".py") and isinstance(layer, str) and layer in c["allow"] and file not in owned,
                    f"Check owner and layer of {file} in {name}")
            parts = list(relative(file).with_suffix("").parts)
            if parts[-1] == "__init__":
                parts.pop()
            module = ".".join(([prefix] if prefix else []) + parts)
            require(all(x.isidentifier() for x in parts) and dotted(module) and module not in modules,
                    f"Ambiguous module {file}")
            owned[file] = (c, layer, module)
            modules[module] = file
    for key, c in components.items():
        require(set(c["uses"]) <= components.keys() - {key}, f"Unknown or self dependency for {key}")
    mismatch = sorted(set(inventory(source, ".py")) ^ owned.keys())
    require(not mismatch, f"Map every protected Python file once. Check {mismatch[:10]}")
    return Policy(root, project, components, owned, modules)
