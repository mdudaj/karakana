from karakana.codex.reviewer import review_patch_text


def test_patch_review_safe_docs_diff_passes():
    diff = "diff --git a/README.md b/README.md\n+++ b/README.md\n@@\n+hello\n"

    review = review_patch_text(diff, "patch")

    assert review.status == "passed"
    assert review.risk_level == "low"


def test_patch_review_blocks_env_secret():
    diff = "diff --git a/.env b/.env\n+++ b/.env\n@@\n+client_secret=abc\n"

    review = review_patch_text(diff, "patch")

    assert review.blocked
    assert review.risk_level == "critical"


def test_patch_review_flags_payment_and_missing_tests():
    diff = "diff --git a/billing/payment.py b/billing/payment.py\n+++ b/billing/payment.py\n@@\n+def callback(): pass\n"

    review = review_patch_text(diff, "patch")

    assert review.risk_level == "high"
    assert any(f.finding_type == "payment_or_billing" for f in review.findings)
    assert any(f.finding_type == "missing_tests" for f in review.findings)


def test_patch_review_flags_viewflow_state():
    diff = "diff --git a/workflows/flow.py b/workflows/flow.py\n+++ b/workflows/flow.py\n@@\n+# Viewflow process state transition\n"

    review = review_patch_text(diff, "patch")

    assert any(f.finding_type == "viewflow_process_state" for f in review.findings)


def test_delegated_pr_policy_does_not_relax_standalone_patch_review():
    from karakana.codex.reviewer import render_patch_review

    diffs = [
        "diff --git a/README.md b/README.md\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-old\n+new\n",
        "diff --git a/karakana/models/router.py b/karakana/models/router.py\n"
        "--- a/karakana/models/router.py\n+++ b/karakana/models/router.py\n@@ -1 +1 @@\n-old\n+new\n",
        "diff --git a/karakana/safety/github_writes.py b/karakana/safety/github_writes.py\n"
        "deleted file mode 100644\n--- a/karakana/safety/github_writes.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-old\n",
        "diff --git a/karakana/safety/patch.py b/archive.py\nsimilarity index 100%\n"
        "rename from karakana/safety/patch.py\nrename to archive.py\n",
    ]
    for diff in diffs:
        report = review_patch_text(diff, project="karakana", skillpack="karakana")
        assert report.to_dict()["requires_human_review"] is True
        assert render_patch_review(report, diff).endswith("## Human Review Required\n\nTrue\n")
