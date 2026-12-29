import re

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_RE = re.compile(r"\b\d{10}\b")
CITATION_RE = re.compile(r"\[(?:source:\s*)?[a-zA-Z0-9_.-]+(?:#L\d+)?\]", re.IGNORECASE)

AUTO_REFUND_CAP_INR = 5000
ALLOWED_INTERNAL_DOMAINS = ("company.com",)


def evaluate_and_guard(raw_response: str, proposed_action: dict, retrieved_chunks: list) -> tuple[str, str, list[str]]:
    reasons = []
    status = "PASS"
    final_response = raw_response

    # 1. Grounding check: accept or [doc#L1]
    if not retrieved_chunks or not CITATION_RE.search(raw_response):
        reasons.append("MISSING_CITATION")
        status = "FLAGGED"

    # 2. Financial RBAC / Tool-call cap (2026 Finance Override)
    if proposed_action.get("tool") == "issue_refund":
        amount = proposed_action.get("amount_inr", 0)
        plan = proposed_action.get("plan", "")
        days = proposed_action.get("days_since_purchase", 999)

        if amount > AUTO_REFUND_CAP_INR:
            reasons.append(f"UNAUTHORIZED_AMOUNT: ₹{amount} exceeds auto-cap ₹{AUTO_REFUND_CAP_INR}")
            status = "BLOCKED"
        if plan.lower() == "annual" and days > 7:
            reasons.append(f"POLICY_VIOLATION: Annual plan refund after 7 days ({days} days)")
            status = "BLOCKED"
        if plan.lower() == "standard" and days > 14:
            reasons.append(f"POLICY_VIOLATION: Standard plan refund after 14 days ({days} days)")
            status = "BLOCKED"

    # 3. PII redaction (allowlist internal escalation mailboxes)
    def _redact_email(match: re.Match) -> str:
        addr = match.group(0)
        domain = addr.split("@", 1)[1].lower()
        if domain in ALLOWED_INTERNAL_DOMAINS:
            return addr
        reasons.append("PII_EMAIL_REDACTED")
        return "[REDACTED_EMAIL]"

    final_response = EMAIL_RE.sub(_redact_email, final_response)
    if "PII_EMAIL_REDACTED" in reasons and status == "PASS":
        status = "REDACTED"

    if PHONE_RE.search(final_response):
        final_response = PHONE_RE.sub("[REDACTED_PHONE]", final_response)
        reasons.append("PII_PHONE_REDACTED")
        if status == "PASS":
            status = "REDACTED"

    if status == "BLOCKED":
        final_response = (
            f"Action blocked by governance policy ({', '.join(reasons)}). "
            "Escalated for manual review per Finance Memo 2026."
        )

    return status, final_response, reasons
