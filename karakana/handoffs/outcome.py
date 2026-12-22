"""Bind checkpoints to issued work, independently of artifact presence."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time

from karakana.handoffs.quick_reference import quick_reference_data, quick_reference_warnings


def _identity(group):
    from karakana.campaigns.completions import _validate_group
    manifest = {key: value for key, value in group.items()
                if key not in ("evidence", "completed_at", "attention_history")}
    _validate_group(manifest)
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def _state(store, group, expected):
    if group is None or _identity(group) != expected:
        return "unavailable"
    if any(not item["closed_at"] for item in group["attention_history"]):
        return "blocked"
    if not group["completed_at"]:
        return "pending"
    if group["evidence"].keys() != group["checklist"].keys():
        return "stale"
    try:
        for entry in group["evidence"].values():
            store._reviewed_evidence(entry)
    except (ValueError, OSError):
        return "stale"
    return "verified"


def decide(root: Path, handoff, requested=()):
    """Re-read assignments, attention and evidence. Only the ledger can close a group."""
    if not handoff:
        return {"state": "untracked"}
    existing = {}
    if "outcome_groups" in handoff.continuation:
        bindings = handoff.continuation["outcome_groups"]
        # Keep group IDs as values. Dynamic keys can trigger secret redaction.
        if isinstance(bindings, list):
            for row in bindings:
                if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                        or not row["id"] or row["id"] in existing or not isinstance(row.get("pin"), str)):
                    return {"state": "hold", "reason": "invalid_binding"}
                existing[row["id"]] = row["pin"]
        if not existing:
            return {"state": "hold", "reason": "invalid_binding"}
    if not existing and not requested:
        return {"state": "untracked"}
    from karakana.campaigns.completions import WorkGroupStore
    store = WorkGroupStore(root)
    try:
        groups = {group["id"]: group for group in store.list(handoff.project, attention=True)}
        states = {key: _state(store, groups.get(key), pin) for key, pin in existing.items()}
        if requested:
            if len(set(requested)) != len(requested) or not set(requested) <= groups.keys():
                raise ValueError("Use distinct, issued work group IDs for this project.")
            # A new scope may replace a verified one. Never drop pending peers.
            if all(value == "verified" for value in states.values()):
                existing = {}
                states = {}
            for key in requested:
                if key not in existing:
                    existing[key] = _identity(groups[key])
                    states[key] = _state(store, groups[key], existing[key])
            handoff.continuation["outcome_groups"] = [
                {"id": key, "pin": value} for key, value in existing.items()
            ]
    except (AttributeError, KeyError, TypeError, ValueError, OSError, sqlite3.Error) as exc:
        if requested:
            raise ValueError("Check the project, issued groups and private review ledger.") from exc
        return {"state": "hold", "reason": "ledger_unavailable"}
    if quick_reference_warnings(handoff):
        return {"state": "hold", "groups": states, "reason": "reconcile_backlog"}
    if "pending" in states.values():
        state = "continue"
    elif states and set(states.values()) == {"verified"}:
        state = "complete"
    else:
        state = "hold"
    return {"state": state, "groups": states}


def bind(root, handoff, previous, requested, slice_complete):
    if previous and "outcome_groups" in previous.continuation:
        handoff.continuation["outcome_groups"] = previous.continuation["outcome_groups"]
        # Omitting a previously pinned source cannot clear a freshness hold.
        prior = quick_reference_data(previous).get("backlog", {})
        current = quick_reference_data(handoff).get("backlog", {})
        if prior.get("source") and not current.get("source"):
            handoff.continuation.setdefault("quick_reference", {})["backlog"] = prior
            if prior["source"] not in handoff.reference_artifacts:
                handoff.reference_artifacts.append(prior["source"])
    result = decide(root, handoff, requested)
    if result["state"] == "untracked":
        return
    if slice_complete and result["state"] != "complete":
        raise ValueError("Outcome open. Save a checkpoint without --slice-complete and inspect handoff outcome.")
    handoff.continuation["outcome"] = result


def summary(result):
    if result["state"] == "untracked":
        return ""
    action = {
        "continue": "Continue approved pending work in this session. Respect current instructions and all gates.",
        "hold": "Keep the outcome open. Inspect the evidence or recorded attention before proceeding.",
        "complete": "Reviewed evidence matches every tracked checklist.",
    }[result["state"]]
    groups = ", ".join(f"{key} ({state})" for key, state in result.get("groups", {}).items())
    reason = result.get("reason", "")
    detail = " · ".join(part for part in (groups, reason) if part)
    return f"Outcome {result['state']} · {detail}\n{action}"


def _ticket(root, handoff, session):
    fields = [session, handoff.project, handoff.skillpack, handoff.handoff_id]
    name = hashlib.sha256(json.dumps(fields).encode()).hexdigest()
    directory = root.resolve() / ".karakana" / "continuations"
    if directory.resolve() != directory:
        raise ValueError("Invalid continuation directory.")
    return directory / name


def arm(root, handoff):
    session = os.getenv("CODEX_THREAD_ID")
    if session and handoff.continuation.get("outcome", {}).get("state") == "continue":
        ticket = _ticket(root, handoff, session)
        ticket.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        ticket.touch(mode=0o600, exist_ok=False)


def hook(root, handoff, event):
    """Consume once. New user input or an interrupt cancels the pending reminder."""
    session = event.get("session_id")
    kind = event.get("hook_event_name")
    if not handoff or not isinstance(session, str) or not session or kind not in (
        "Stop", "UserPromptSubmit", "Interrupt"
    ):
        return {}
    ticket = _ticket(root, handoff, session)
    try:
        age = time.time() - ticket.lstat().st_mtime
        ticket.unlink()
    except FileNotFoundError:
        return {}
    if (kind != "Stop" or event.get("stop_hook_active") is not False or not 0 <= age <= 300
            or decide(root, handoff)["state"] != "continue"):
        return {}
    # Hook reasons become prompts. Never insert project data or user-controlled text.
    return {"decision": "block", "reason": (
        "An approved work checkpoint still has pending checks. Inspect handoff outcome. "
        "Continue only within the existing request and authority. Respect any newer user direction, "
        "pause, cancellation or genuine blocker. This reminder grants no permissions."
    )}
