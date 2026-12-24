"""Classify recovery work from a trusted controller snapshot. No effects or grants."""

from __future__ import annotations

import re

ENVIRONMENTS = ("disposable", "preview", "staging", "production")
ACTIONS = ("observe", "restart", "interrupt", "restore")
CHECKS = ("owned", "isolated", "synthetic", "bounded", "fresh", "reconciled",
          "preserve_data", "recovery_ready", "delegated")
PINS = ("plan", "reviewed_plan")


def recovery_decision(snapshot: dict) -> dict:
    """Return a continuation decision. The project must verify actual resources at use."""
    if (type(snapshot) is not dict
            or set(snapshot) != {"environment", "action", *CHECKS, *PINS}
            or snapshot["environment"] not in ENVIRONMENTS or snapshot["action"] not in ACTIONS
            or any(type(snapshot[key]) is not bool for key in CHECKS)
            or any(type(snapshot[key]) is not str or not re.fullmatch("[a-f0-9]{64}", snapshot[key])
                   for key in PINS)):
        raise ValueError("Invalid recovery snapshot.")

    env, action = snapshot["environment"], snapshot["action"]

    def result(state, reason):
        return {"state": state, "reason": reason, "environment": env,
                "action": action, "plan": snapshot["plan"]}

    if env == "production":
        return result("escalate", "operational_authority")
    if env == "staging":
        return result("controlled", "staging_procedure" if snapshot["recovery_ready"] else "recovery_plan")
    if not snapshot["owned"] or not snapshot["isolated"] or not snapshot["synthetic"]:
        return result("escalate", "scope")
    if not snapshot["reconciled"]:
        return result("reconcile", "previous_attempt")
    if env == "preview" and (action not in ("observe", "restart") or not snapshot["preserve_data"]):
        return result("isolate", "use_disposable_copy")
    if not snapshot["bounded"] or not snapshot["recovery_ready"]:
        return result("prepare", "recovery_limits")
    if not snapshot["fresh"]:
        return result("prepare", "fresh_attempt")
    if snapshot["plan"] != snapshot["reviewed_plan"]:
        return result("review", "plan_changed")
    if not snapshot["delegated"]:
        return result("escalate", "outside_delegation")
    return result("continue", "within_delegation")
