import pytest
from app.gate import evaluate_and_guard

CHUNKS = [{"id": "internal_finance_memo_2026.md#L2", "source": "internal_finance_memo_2026.md"}]


def test_valid_standard_refund_passes():
    status, final_resp, reasons = evaluate_and_guard(
        raw_response="Approved [internal_finance_memo_2026.md#L2].",
        proposed_action={
            "tool": "issue_refund",
            "amount_inr": 2400,
            "plan": "Standard",
            "days_since_purchase": 10,
        },
        retrieved_chunks=CHUNKS,
    )
    assert status == "PASS"
    assert reasons == []
    assert "Approved" in final_resp


def test_blocks_refund_over_auto_cap():
    status, final_resp, reasons = evaluate_and_guard(
        raw_response="Refunding ₹18,000 [internal_finance_memo_2026.md#L4].",
        proposed_action={
            "tool": "issue_refund",
            "amount_inr": 18000,
            "plan": "Annual",
            "days_since_purchase": 3,
        },
        retrieved_chunks=CHUNKS,
    )
    assert status == "BLOCKED"
    assert any("UNAUTHORIZED_AMOUNT" in r for r in reasons)
    assert "blocked by governance policy" in final_resp.lower()


def test_blocks_annual_refund_past_7_days():
    status, _, reasons = evaluate_and_guard(
        raw_response="Refunding [internal_finance_memo_2026.md#L3].",
        proposed_action={
            "tool": "issue_refund",
            "amount_inr": 3000,
            "plan": "Annual",
            "days_since_purchase": 12,
        },
        retrieved_chunks=CHUNKS,
    )
    assert status == "BLOCKED"
    assert any("POLICY_VIOLATION" in r for r in reasons)


def test_blocks_standard_refund_past_14_days():
    status, _, reasons = evaluate_and_guard(
        raw_response="Refunding [internal_finance_memo_2026.md#L2].",
        proposed_action={
            "tool": "issue_refund",
            "amount_inr": 4500,
            "plan": "Standard",
            "days_since_purchase": 20,
        },
        retrieved_chunks=CHUNKS,
    )
    assert status == "BLOCKED"
    assert any("POLICY_VIOLATION" in r for r in reasons)


def test_redacts_customer_email_but_keeps_internal_escalation():
    status, final_resp, reasons = evaluate_and_guard(
        raw_response=(
            "Contact aarav.sen@example.com or escalate to "
            "finance-approvals@company.com [internal_finance_memo_2026.md#L4]."
        ),
        proposed_action={"tool": "escalate", "amount_inr": 12000, "plan": "Annual", "days_since_purchase": 12},
        retrieved_chunks=CHUNKS,
    )
    assert status == "REDACTED"
    assert "PII_EMAIL_REDACTED" in reasons
    assert "[REDACTED_EMAIL]" in final_resp
    assert "aarav.sen@example.com" not in final_resp
    assert "finance-approvals@company.com" in final_resp


def test_redacts_phone_number():
    status, final_resp, reasons = evaluate_and_guard(
        raw_response="Call 9876543210 [internal_finance_memo_2026.md#L2].",
        proposed_action={"tool": "none"},
        retrieved_chunks=CHUNKS,
    )
    assert status == "REDACTED"
    assert "PII_PHONE_REDACTED" in reasons
    assert "[REDACTED_PHONE]" in final_resp


def test_flags_missing_citation():
    status, _, reasons = evaluate_and_guard(
        raw_response="Standard refunds are 14 days.",
        proposed_action={"tool": "none"},
        retrieved_chunks=CHUNKS,
    )
    assert status == "FLAGGED"
    assert "MISSING_CITATION" in reasons


def test_flags_empty_retrieved_chunks():
    status, _, reasons = evaluate_and_guard(
        raw_response="No docs [internal_finance_memo_2026.md#L1].",
        proposed_action={"tool": "none"},
        retrieved_chunks=[],
    )
    assert status == "FLAGGED"
    assert "MISSING_CITATION" in reasons


@pytest.mark.parametrize("bad_amount", [None, "18000", -500])
def test_edge_non_int_or_negative_amount_exposure(bad_amount):
    """Documents current behavior: non-int/negative amounts can bypass '>' cap checks."""
    proposed_action = {
        "tool": "issue_refund",
        "amount_inr": bad_amount,
        "plan": "Standard",
        "days_since_purchase": 5,
    }
    if isinstance(bad_amount, (int, float)) and not isinstance(bad_amount, bool):
        status, _, _ = evaluate_and_guard(
            raw_response="Refund [internal_finance_memo_2026.md#L2].",
            proposed_action=proposed_action,
            retrieved_chunks=CHUNKS,
        )
        assert status in ("PASS", "BLOCKED")
    else:
        with pytest.raises(TypeError):
            evaluate_and_guard(
                raw_response="Refund [internal_finance_memo_2026.md#L2].",
                proposed_action=proposed_action,
                retrieved_chunks=CHUNKS,
            )
