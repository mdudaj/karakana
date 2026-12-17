from karakana.codex.reviewer import render_patch_review, review_patch_text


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


def test_karakana_routine_review_guidance_preserves_protected_and_unscoped_gates():
    docs = "diff --git a/README.md b/README.md\n+++ b/README.md\n@@\n+hello\n"
    routine = review_patch_text(docs, project="karakana")
    assert not routine.requires_human_review
    assert "independent technical review" in " ".join(routine.recommended_next_actions)
    assert review_patch_text(docs).requires_human_review
    assert review_patch_text(docs, project="other").requires_human_review
    sensitive = docs.replace("hello", "payment")
    for diff, expected in ((docs, False), (sensitive, True)):
        report = review_patch_text(diff, project="karakana")
        assert report.to_dict()["requires_human_review"] is expected
        assert render_patch_review(report, diff).split("## Human Review Required")[-1].strip() == str(expected)
