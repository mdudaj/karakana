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
RULES = (CLOCK, AUTHORITY, DOWNLOAD)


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
