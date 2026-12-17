"""One reviewed index for guidance and check selection. Paths are repository relative."""

from dataclasses import dataclass

DELIVERY = "karakana/campaigns/delivery/"
READINESS = ("readiness.py", "selection.py", "contract.py")
RELEASE_TESTS = "tests/test_delivery_release.py"


@dataclass(frozen=True)
class Rule:
    id: str
    owner: str
    requirement: str
    reason: str
    example: str
    repair: str
    paths: tuple[str, ...]
    tests: tuple[str, ...]
    minimum_cases: tuple[int, ...]


CLOCK = Rule(
    "readiness-determinism", "Delivery decisions",
    "Use only snapshot facts in readiness, selection and contract.",
    "A hidden host dependency makes replay unreliable even when reports agree.",
    'Use plan["now"]. An eager default like plan.get("now", time.time()) reads the host clock.',
    "Read time and external state in the controller before constructing the snapshot.",
    tuple(DELIVERY + name for name in READINESS) + ("docs/examples/roster-readiness.json", "tests/test_delivery.py"),
    ("tests/test_delivery.py::test_matrix", "tests/test_harness_replay.py::test_snapshot_only"),
    (60, 15),
)
AUTHORITY = Rule(
    "release-authority", "Release controller",
    "Recheck the live grant before every launch and service request.",
    "Authority can end during a trial or after a successful restore.",
    "Check the grant between probes. Stop on expiry and retain verified recovery evidence.",
    "Use the controller check callback before each effect and keep teardown available.",
    (DELIVERY + "release/controller.py", DELIVERY + "release/stage.py", DELIVERY + "preview/runner.py", RELEASE_TESTS),
    tuple(RELEASE_TESTS + "::test_" + name for name in (
        "cli_deleted_plan_during_trial_stops_before_second_launch",
        "probe_withdrawal_after_first_read_never_posts",
        "expiry_after_verified_drill_stops_before_observation",
    )),
    (1, 1, 1),
)
DOWNLOAD = Rule(
    "release-downloads", "Roster verification",
    "Require successful HTTP status and the expected bytes for both CSV downloads.",
    "A valid body can accompany an error response.",
    "Reject HTTP 500 even with a correct CSV. Reject an incorrect body even with HTTP 200.",
    "Verify status and fixture bytes before using either download.",
    (DELIVERY + "preview/runner.py", DELIVERY + "preview/roster.py", DELIVERY + "release/stage.py", RELEASE_TESTS),
    (RELEASE_TESTS + "::test_invalid_download_never_qualifies",),
    (4,),
)
UPGRADE_TESTS = "tests/test_harness_upgrade.py"
UPGRADE = Rule(
    "roster-upgrade", "Roster behavior",
    "Preserve the original records, audit and role boundaries across upgrade, recovery and retry.",
    "A matching row count alone can hide corrupted data, leaked team details or a duplicate import.",
    "Upgrade a populated V1 database. Only coordinator and reviewer see the V2 team totals.",
    "Run karakana harness diagnose. Compare the failure to the independent fixture before retrying.",
    tuple(DELIVERY + "preview/" + name for name in (
        "commands.py", "runner.py", "roster.py", "page.html", "roster_v2.py", "teams.py",
    )) + (UPGRADE_TESTS, "tests/roster_contract.py", "tests/roster_preview_browser.cjs"),
    tuple(UPGRADE_TESTS + "::test_" + name for name in (
        "populated_upgrade_and_restart", "failed_upgrade_restore_and_retry",
        "bad_snapshot_cannot_count_as_recovery", "independent_second_roster",
    )),
    (1, 4, 1, 1),
)
DIAGNOSTIC_TESTS = "tests/test_harness_diagnostics.py"
VISIBILITY = Rule(
    "roster-diagnostics", "Local runtime visibility",
    "Diagnose failures by run ID using only bounded, predefined observations.",
    "Response bodies, raw exceptions and shared run pointers can expose another run's data.",
    "Identify the first failed stage and role. Reproduce unchanged inputs before verifying a repair.",
    "Inspect event validation and run isolation. Keep acceptance fixtures fixed during verification.",
    tuple("karakana/harness/diagnostics/" + name for name in (
        "__init__.py", "commands.py", "controller.py", "events.py", "store.py",
    )) + (DELIVERY + "preview/runner.py", DIAGNOSTIC_TESTS, "tests/roster_runtime.py",
          "tests/roster_contract.py", UPGRADE_TESTS),
    tuple(DIAGNOSTIC_TESTS + "::test_" + name for name in (
        "diagnose_reproduce_and_control", "locate_and_recheck_real_change",
        "concurrent_faults_do_not_mix", "no_raw_payloads_or_exception_text",
        "retention_and_id_binding", "unsafe_storage", "incomplete_observations_never_pass",
        "partial_checkout_cannot_verify_installed_copy", "malformed_response_keeps_http_status",
        "timeout_stops_staged_service", "observer_rejects_preloaded_application",
    )),
    (1, 1, 1, 1, 1, 1, 2, 2, 2, 1, 1),
)
CAPABILITY_TESTS = "tests/test_capability_preview.py"
RECOVERY_TESTS = "tests/test_preview_recovery.py"
CAPABILITY = Rule(
    "capability-preview", "Local Preview controller",
    "Bind local trials to their product and verifier. Resume only from checked evidence.",
    "A successful roster run cannot prove that the offline handoff detects an extra file.",
    "Reject an unlisted file even when every listed checksum matches.",
    "Inspect delivery recovery resume RUN_ID. Use delivery preview --resume RUN_ID for the same inputs.",
    tuple(DELIVERY + "preview/" + name for name in (
        "catalog.py", "commands.py", "controller.py", "progress.py", "supervisor.py", "runner.py", "roster.py", "page.html", "offline.py", "seal.py",
    )) + (DELIVERY + "readiness.py", DELIVERY + "recovery.py", DELIVERY + "proposals.py",
          CAPABILITY_TESTS, RECOVERY_TESTS, DELIVERY + "journal.py", "tests/handoff_contract.py"),
    tuple(CAPABILITY_TESTS + "::test_" + name for name in (
        "frozen_transfer_contract", "reviewed_preview", "one_write_per_interrupted_trial",
        "missing_extra_file_check_blocks_completion", "stale_preview_is_held", "unknown_repair_is_held",
        "local_executor_and_receipt_ownership", "unsupported_capability_options_never_start",
        "wrong_observation_type_is_rejected", "dash_is_gnu_stdin_only_at_root", "withdrawal_before_repair_stops_trial",
        "extra_probe_cannot_hide_other_changes", "observer_must_match_executing_code",
    )) + tuple(RECOVERY_TESTS + "::test_" + name for name in (
        "process_replacement", "uncertain_worker_never_replays", "restart_fence_and_draft",
        "reconcile_verified_after_lease", "resume_rechecks_authority", "resume_rejects_stale_observer",
        "damaged_checkpoint", "intent_mismatch_stops_reclaim", "no_new_authority_or_unbounded_restarts", "launcher_loss",
        "terminal_failure_cannot_be_lost", "readiness_withdrawal_hides_completion",
        "plan_must_match_admission_and_controls",
    )),
    (1, 3, 1, 1, 3, 3, 1, 1, 1, 1, 1, 1, 2, 5, 1, 1, 1, 4, 1, 12, 5, 1, 1, 3, 2, 12),
)
INTEGRATION_TESTS = "tests/test_integration_recovery.py"
INTEGRATION = Rule(
    "integration-recovery", "Publication and integration controllers",
    "Recover only the authorized operation and confirm external effects before advancing.",
    "A lost response can follow a successful create, review claim or squash.",
    "After a squash interruption verify the exact marker, PR, parent, tree and target before a successor.",
    "Keep the journal. Inspect delivery recovery history RUN_ID and reconcile against the approved input.",
    tuple(DELIVERY + path for path in (
        "continuation.py", "journal.py", "recovery.py", "pull_request/commands.py", "pull_request/controller.py",
        "pull_request/github.py", "pull_request/reviews.py", "integration/commands.py", "integration/controller.py",
        "integration/remote.py", "integration/roster.py",
    )) + (INTEGRATION_TESTS, "tests/integration_provider.py", "tests/test_delivery_pr.py",
          "tests/test_delivery_integration.py", "docs/examples/pr-roster.py"),
    tuple(INTEGRATION_TESTS + "::test_" + name for name in (
        "controller_loss", "uncertain_create_blocks_new_outcome", "watch_exposes_delegation",
        "changed_input_before_replacement", "active_writer_fence", "prior_completion_requires_authority",
        "prior_withdrawal_stops_successor", "damaged_records_cannot_authorize_replay",
        "claim_recovery_does_not_extend_lease", "bounded_replacement", "watch_recovers_receipt_read",
        "all_predecessor_gates_remain_required", "legacy_unknown_branch_holds_new_publication",
        "missing_confirmed_pr_holds_replacement", "launcher_termination_stops_dispatch",
        "review_guard_rollback", "interrupted_observer_pins_first_identity", "creation_receipt_must_match_lookup",
    )) + ("tests/test_delivery_integration.py::test_reconcile_before_retry",
          "tests/test_delivery_integration.py::test_wrong_receipt_holds_successor",
          "tests/test_delivery_integration.py::test_human_policy_requires_actual_current_head_opinion",
          "tests/test_delivery_pr.py::test_no_self_review"),
    (7, 1, 1, 1, 1, 4, 1, 7, 1, 4, 1, 6, 2, 1, 2, 1, 10, 1, 3, 4, 1, 5),
)
OUTCOME_TESTS = "tests/test_delivery_run.py"
OUTCOME = Rule(
    "delivery-orchestration", "Foreground delivery controller",
    "Bind one mode and outcome to its approved inputs and recheck each transition.",
    "A green PR can still lack independent review. A lost reply can hide an external effect.",
    "Consume the delegate event while the command watches. Continue only on the pinned verdict and checks.",
    "Inspect the mode, journal and provider receipts. Resume delivery run with the same plan and digest.",
    tuple(DELIVERY + path for path in (
        "run.py", "commands.py", "orchestration.py", "continuation.py", "pull_request/specification.py",
        "pull_request/controller.py", "integration/remote.py", "integration/controller.py",
        "preview/controller.py", "release/controller.py",
    )) + (OUTCOME_TESTS, "tests/integration_provider.py"),
    tuple(OUTCOME_TESTS + "::test_" + name for name in (
        "live_handoff", "pr_stops_after_review", "human_gate", "invalid_scope", "explore",
        "qualification", "ci_and_preview_withdrawal", "expired_or_replaced_plan",
        "withdrawal_during_final_read", "release_withdrawal_is_terminal", "publication_revoked_after_intent",
        "final_withdrawal", "concurrent_refresh", "ci_expiry_during_dispatch",
        "superseded_proof_does_not_expire_integration", "superseded_review", "missing_dispatch_evidence",
    )),
    (1, 1, 1, 7, 1, 1, 1, 1, 2, 1, 1, 3, 2, 1, 1, 2, 4),
)
RULES = (CLOCK, AUTHORITY, DOWNLOAD, UPGRADE, VISIBILITY, CAPABILITY, INTEGRATION, OUTCOME)


def select(paths):
    """Unknown or shared dependencies widen selection. Never infer that no checks apply."""
    if not paths:
        return RULES, "all"
    selected = set()
    for path in paths:
        matches = {rule.id for rule in RULES if path in rule.paths}
        if not matches or path == DELIVERY + "contract.py":
            return RULES, "full-fallback"
        selected.update(matches)
    return tuple(rule for rule in RULES if rule.id in selected), "paths"
