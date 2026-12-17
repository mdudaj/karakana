"""Validate the fixed-clock, caller-supplied M1 snapshot. No implicit host inputs."""

import re

from ..manifest import RESOURCE, SLUG, digest

MODES = ("explore", "preview", "pull-request", "integrate", "release")
SCOPES = ("feature", "capability", "system")
STRATEGIES = ("adaptive", "parallel", "sequential")
SOURCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(row, required, optional=""):
    names = set(required.split())
    _require(isinstance(row, dict) and names <= row.keys() <= names.union(optional.split()),
             f"Expected fields [{required}], optional [{optional}]")


def _number(value, name):
    _require(type(value) is int and value >= 0, f"{name} must be a nonnegative integer")


def _name(value, pattern=SLUG):
    _require(isinstance(value, str) and pattern.fullmatch(value), "Invalid identifier")


def _list(value, name, limit=500):
    _require(isinstance(value, list) and len(value) <= limit, f"Invalid {name} list")
    return value


def _names(values, pattern=SLUG):
    for name in _list(values, "identifier"):
        _name(name, pattern)
    _require(len(values) == len(set(values)), "Duplicate identifier")


def _claim(item):
    _name(item["repo"])
    _names(item["resources"], RESOURCE)


def _tasks(plan):
    capacity = plan["capacity"]
    _fields(capacity, "slots risk_limit budget shared_budget busy")
    for field in ("slots", "risk_limit", "budget", "shared_budget"):
        _number(capacity[field], field)
    for claim in _list(capacity["busy"], "busy"):
        _fields(claim, "repo resources")
        _claim(claim)
    tasks = _list(plan["tasks"], "tasks", 50)
    _require(tasks, "At least one task is required")
    for task in tasks:
        _fields(task, "id repo resources depends_on location cost", "isolated active blocked")
        _claim(task)
        _names(task["depends_on"])
        _number(task["cost"], "cost")
        _require(task["cost"] > 0, "Task cost must be positive")
        _require(task["location"] in ("local", "cloud"), "Invalid execution location")
        for field in ("isolated", "active"):
            _require(type(task.get(field, False)) is bool, f"Invalid {field}")
        if "blocked" in task:
            _name(task["blocked"])
    _names([t["id"] for t in tasks])


def _context(context):
    _fields(context, "required keywords limit sections")
    _number(context["limit"], "context limit")
    _names(context["required"])
    _require(context["required"], "Declare mandatory context")
    _names(context["keywords"])
    for section in _list(context["sections"], "context sections"):
        _fields(section, "id project revision active allowed tags chars")
        for key in ("project", "revision", "id"):
            _name(section[key])
        _number(section["chars"], "section size")
        _require(section["chars"] > 0, "Context section cannot be empty")
        _names(section["tags"])
        for field in ("active", "allowed"):
            _require(type(section[field]) is bool, f"Invalid section {field}")


def _value(value):
    _require(type(value) in (bool, int) or isinstance(value, str) and 0 < len(value) <= 256,
             "Use boolean, integer or short nonempty string observations")


def validate(plan):
    _fields(plan, "version target owner now valid_until state grants ready review checks capacity "
            "tasks journeys context events", "strategy repairs_left")
    _number(plan.get("repairs_left", 0), "repairs_left")
    _require(type(plan["version"]) is int and plan["version"] == 1, "Expected version 1")
    target = plan["target"]
    _fields(target, "project outcome mode scope head base environment policy", "build")
    for value in target.values():
        _name(value)
    _require(target["mode"] in MODES and target["scope"] in SCOPES, "Invalid mode or scope")
    _require("build" not in target or target["mode"] == "release", "Build requires release mode")
    _require(plan.get("strategy", "adaptive") in STRATEGIES, "Unknown strategy")
    _name(plan["owner"])
    for field in ("now", "valid_until"):
        _number(plan[field], field)
    _require(plan["state"] in ("active", "paused", "cancelled", "revoked"), "Unknown state")
    _require(plan["review"] in ("human", "automated"), "Specify review policy")
    _names(plan["checks"])
    _names(plan["grants"])
    _names(plan["ready"])
    _require(set(plan["grants"]) <= {"explore", "preview", "publish", "merge", "release"},
             "Unknown grant")
    _require(set(plan["ready"]) <= {"inputs", "monitor", "recovery", "ci", "review", "cloud", "rollout"},
             "Unknown prerequisite")
    journeys = plan["journeys"]
    _require(isinstance(journeys, dict) and journeys, "Declare at least one mandatory journey")
    _names(list(journeys))
    for value in journeys.values():
        _value(value)
    _tasks(plan)
    _context(plan["context"])
    for event in _list(plan["events"], "events", 4096):
        _fields(event, "seq binding key kind status value until source")
        _number(event["seq"], "sequence")
        _number(event["until"], "expiry")
        _name(event["binding"])
        _require(isinstance(event["key"], str), "Invalid proof key")
        _name(event["source"], SOURCE)
        _require(event["kind"] in ("observed", "simulation", "claim"), "Unknown evidence kind")
        _require(event["status"] in ("pass", "fail", "pending", "uncertain"), "Unknown evidence status")
        _value(event["value"])


def binding(plan, mandatory):
    """Bind observations to stable inputs, never the order of tasks or current capacity."""
    return digest({
        "version": plan["version"], "target": plan["target"], "review": plan["review"],
        "journeys": plan["journeys"], "checks": sorted(plan["checks"]), "mandatory": mandatory,
        "tasks": {t["id"]: [t["repo"], sorted(t["depends_on"]), sorted(t["resources"]), t["location"]]
                  for t in plan["tasks"]},
    })
