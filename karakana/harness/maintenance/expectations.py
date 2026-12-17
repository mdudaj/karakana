"""Reviewed minimum guarantees. Change deliberately alongside the independent tests."""

# Each rule owns a set of paths and a minimum number of cases per selector.
EXPECTED = {
    "readiness-determinism": ({
        "karakana/campaigns/delivery/readiness.py",
        "karakana/campaigns/delivery/selection.py",
        "karakana/campaigns/delivery/contract.py",
        "docs/examples/roster-readiness.json",
        "tests/test_delivery.py",
    }, {
        "tests/test_delivery.py::test_matrix": 60,
        "tests/test_harness_replay.py::test_snapshot_only": 15,
    }),
    "release-authority": ({
        "karakana/campaigns/delivery/release/controller.py",
        "karakana/campaigns/delivery/release/stage.py",
        "karakana/campaigns/delivery/preview/runner.py",
        "tests/test_delivery_release.py",
    }, {
        "tests/test_delivery_release.py::test_cli_deleted_plan_during_trial_stops_before_second_launch": 1,
        "tests/test_delivery_release.py::test_probe_withdrawal_after_first_read_never_posts": 1,
        "tests/test_delivery_release.py::test_expiry_after_verified_drill_stops_before_observation": 1,
    }),
    "release-downloads": ({
        "karakana/campaigns/delivery/preview/runner.py",
        "karakana/campaigns/delivery/preview/roster.py",
        "karakana/campaigns/delivery/release/stage.py",
        "tests/test_delivery_release.py",
    }, {
        "tests/test_delivery_release.py::test_invalid_download_never_qualifies": 4,
    }),
    "roster-upgrade": ({
        "karakana/campaigns/delivery/preview/commands.py",
        "karakana/campaigns/delivery/preview/runner.py",
        "karakana/campaigns/delivery/preview/roster.py",
        "karakana/campaigns/delivery/preview/page.html",
        "karakana/campaigns/delivery/preview/roster_v2.py",
        "karakana/campaigns/delivery/preview/teams.py",
        "tests/test_harness_upgrade.py",
        "tests/roster_contract.py",
        "tests/roster_preview_browser.cjs",
    }, {
        "tests/test_harness_upgrade.py::test_populated_upgrade_and_restart": 1,
        "tests/test_harness_upgrade.py::test_failed_upgrade_restore_and_retry": 4,
        "tests/test_harness_upgrade.py::test_bad_snapshot_cannot_count_as_recovery": 1,
        "tests/test_harness_upgrade.py::test_independent_second_roster": 1,
    }),
    "roster-diagnostics": ({
        "karakana/harness/diagnostics/__init__.py",
        "karakana/harness/diagnostics/commands.py",
        "karakana/harness/diagnostics/controller.py",
        "karakana/harness/diagnostics/events.py",
        "karakana/harness/diagnostics/store.py",
        "karakana/campaigns/delivery/preview/runner.py",
        "tests/test_harness_diagnostics.py",
        "tests/roster_runtime.py",
        "tests/roster_contract.py",
        "tests/test_harness_upgrade.py",
    }, {
        "tests/test_harness_diagnostics.py::test_diagnose_reproduce_and_control": 1,
        "tests/test_harness_diagnostics.py::test_locate_and_recheck_real_change": 1,
        "tests/test_harness_diagnostics.py::test_concurrent_faults_do_not_mix": 1,
        "tests/test_harness_diagnostics.py::test_no_raw_payloads_or_exception_text": 1,
        "tests/test_harness_diagnostics.py::test_retention_and_id_binding": 1,
        "tests/test_harness_diagnostics.py::test_unsafe_storage": 1,
        "tests/test_harness_diagnostics.py::test_incomplete_observations_never_pass": 2,
        "tests/test_harness_diagnostics.py::test_partial_checkout_cannot_verify_installed_copy": 2,
        "tests/test_harness_diagnostics.py::test_malformed_response_keeps_http_status": 2,
        "tests/test_harness_diagnostics.py::test_timeout_stops_staged_service": 1,
        "tests/test_harness_diagnostics.py::test_observer_rejects_preloaded_application": 1,
    }),
}
