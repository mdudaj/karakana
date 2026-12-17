"""Deterministic context and work selection. Never acquire actual resource locks."""


def context_report(context, project):
    required = set(context["required"])
    tags = set(context["keywords"])
    permitted = {}
    omitted = {}
    for section in context["sections"]:
        if section["project"] != project or not section["allowed"]:
            continue  # Don't even expose foreign or private names in the report.
        name = section["id"]
        if name in permitted:
            raise ValueError("Ambiguous context section")
        permitted[name] = section

    selected = {}
    used = 0
    for name in sorted(permitted, key=lambda n: (n not in required, n)):
        section = permitted[name]
        if not section["active"]:
            omitted[name] = "inactive"
        elif name not in required and not tags.intersection(section["tags"]):
            omitted[name] = "unrelated"
        elif name not in required and used + section["chars"] > context["limit"]:
            omitted[name] = "limit"
        else:
            used += section["chars"]
            selected[name] = {"revision": section["revision"],
                              "reason": "required" if name in required else "topic"}
    missing = sorted(required - selected.keys())
    return {"selected": selected, "omitted": omitted, "missing": missing,
            "available_chars": sum(s["chars"] for s in permitted.values()), "selected_chars": used,
            "over_limit": used > context["limit"], "ready": not missing and used <= context["limit"]}


def _locks(task):
    return {"repo:" + task["repo"], *("shared:" + key for key in task["resources"])}


def _dependencies(tasks):
    """Compute ancestors even for broken graphs so unrelated tasks can still progress."""
    result = {}
    for name in tasks:
        seen = set()
        pending = [name]
        while pending:
            current = pending.pop()
            for dep in tasks.get(current, {}).get("depends_on", []):
                if dep not in seen:
                    seen.add(dep)
                    pending.append(dep)
        result[name] = seen
    return result


def target_conflict(plan, action):
    """Check shared host and writer exclusions when advancing beyond preparation."""
    capacity = plan["capacity"]
    if not capacity["risk_limit"]:
        return "risk"
    if len(capacity["busy"]) >= capacity["slots"]:
        return "capacity"
    held = {lock for claim in capacity["busy"] for lock in _locks(claim)}
    needed = {lock for task in plan["tasks"] for lock in _locks(task)}
    if action == "merge":
        needed.add("shared:integration")
    conflict = held & needed
    return "conflict:" + min(conflict) if conflict else None


def schedule(plan, proof, hold):
    tasks = {task["id"]: task for task in plan["tasks"]}
    strategy = plan.get("strategy", "adaptive")
    capacity = plan["capacity"]
    active = [t for t in tasks.values() if t.get("active")]
    claims = capacity["busy"] + active
    locks = set()
    for claim in claims:
        if locks.intersection(_locks(claim)):
            hold = "active-conflict"
        locks.update(_locks(claim))
    slots = max(0, capacity["slots"] - len(claims))
    risk = max(0, capacity["risk_limit"] - len(active))
    budget = min(capacity["budget"], capacity["shared_budget"])
    selected, deferred = [], {}
    dependencies = _dependencies(tasks)
    cyclic = {name for name, deps in dependencies.items() if name in deps}
    priority = {name: sum(name in deps for deps in dependencies.values()) for name in tasks}
    done = set()
    for name in sorted(tasks, key=lambda n: (len(dependencies[n]), n)):
        task = tasks[name]
        status = proof["task." + name]["status"]
        ancestors = dependencies[name]
        if ancestors - tasks.keys():
            deferred[name] = "unknown:" + min(ancestors - tasks.keys())
        elif cyclic.intersection(ancestors):
            deferred[name] = "cycle"
        elif task.get("active"):
            deferred[name] = "running"
        elif status == "uncertain":
            deferred[name] = "reconcile"
        elif status == "pending":
            deferred[name] = "pending"
        elif not ancestors <= done:
            deferred[name] = "dependency:" + min(ancestors - done)
        elif status == "pass":
            if any(proof["task." + dep]["seq"] >= proof["task." + name]["seq"] for dep in ancestors):
                deferred[name] = "reconcile"
            else:
                done.add(name)
        elif status == "fail" and not plan.get("repairs_left", 0):
            deferred[name] = "repair-budget"
        elif task.get("blocked"):
            deferred[name] = "blocked:" + task["blocked"]
        elif not task.get("isolated"):
            deferred[name] = "isolation"
        elif task["location"] == "cloud" and "cloud" not in plan["ready"]:
            deferred[name] = "cloud"
        elif hold:
            deferred[name] = hold

    for name in sorted(tasks.keys() - deferred.keys() - done, key=lambda n: (-priority[n], n)):
        task = tasks[name]
        conflict = locks.intersection(_locks(task))
        if strategy == "sequential" and (active or selected):
            deferred[name] = "sequential"
        elif conflict:
            deferred[name] = "conflict:" + min(conflict)
        elif not slots:
            deferred[name] = "capacity"
        elif not risk:
            deferred[name] = "risk"
        elif budget < task["cost"]:
            deferred[name] = "budget"
        else:
            selected.append(name)
            locks.update(_locks(task))
            slots -= 1
            risk -= 1
            budget -= task["cost"]
    return {"strategy": strategy, "selected": selected, "deferred": deferred,
            "completed": sorted(done), "remaining_slots": slots, "remaining_budget": budget,
            "active_conflict": hold == "active-conflict"}
