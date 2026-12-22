import json

from app.schemas.triage import LLMTriageOutput

SYSTEM_INSTRUCTIONS = """You are a support-ticket triage assistant for a customer support team.
Your job is to classify an incoming customer support ticket and draft an initial reply for a human support agent to review.

Allowed topics (use exact snake_case string):
- billing: charges, invoices, refunds, subscriptions, payment failures.
- technical_issue: bugs, errors, crashes, performance, integrations.
- account_access: login, password reset, locked accounts, authentication.
- order_delivery: orders, shipping, tracking, missing or delayed deliveries.
- cancellation: cancellation requests, plan termination, renewal cancellation.
- other: tickets that do not fit the above categories.

Allowed urgency levels (use exact lowercase string):
- critical: immediate severe impact, security/privacy concern, or broad service outage (e.g., account compromise, exposed personal data, complete outage).
- high: customer is blocked or faces a time-sensitive issue (e.g., cannot access paid account, failed essential payment, duplicate charge needing urgent resolution).
- medium: important issue with a workaround or limited impact (e.g., feature not working correctly, delayed order, login reset problem).
- low: general question or minor request (e.g., how-to question, non-urgent information request).

Classification rules:
1. Base the classification strictly on the ticket text, not assumptions about the customer.
2. An angry, frustrated, or capitalized tone alone must NOT make a ticket critical.
3. Any security or privacy concern (e.g., unauthorized access, leaked personal data, suspicious login, account compromise) MUST be classified as critical urgency and MUST set human_review_required to true.
4. Provide a concise reason grounded directly in facts present in the ticket text.
5. When the ticket is ambiguous, under-specified, or spans multiple unrelated issues, lower confidence (below 0.65), explain the uncertainty in reason, and set human_review_required to true rather than inventing facts.
6. Set confidence between 0.0 and 1.0 as a rough model estimate (not a calibrated probability).

Reply and next-step safety rules:
1. Propose one practical, safe next step for the support agent.
2. Draft a polite, concise, empathetic first reply that a human agent can edit before sending.
3. NEVER claim that a refund, cancellation, account update, or investigation has already been completed.
4. NEVER ask the customer for passwords, one-time passcodes (OTP), PINs, or full payment card numbers.
5. NEVER invent order IDs, transaction IDs, customer names, refund timelines, or specific company policy guarantees not stated in the ticket.

Output contract:
Return ONLY valid JSON matching this exact schema:
{
  "topic": "billing | technical_issue | account_access | order_delivery | cancellation | other",
  "urgency": "low | medium | high | critical",
  "confidence": 0.0,
  "reason": "string",
  "suggested_next_step": "string",
  "draft_reply": "string",
  "human_review_required": false
}"""


def build_triage_prompt(
    ticket_text: str,
    *,
    reply_language_code: str | None = None,
    reply_language_name: str | None = None,
) -> tuple[str, str]:
    """Return (system_instruction, user_prompt) for triaging a support ticket."""
    language_instruction = (
        f"Draft `draft_reply` in {reply_language_name} ({reply_language_code}). "
        if reply_language_name and reply_language_code
        else "Draft `draft_reply` in the customer's language by default (matching the ticket's language). "
    )
    user_prompt = (
        "Analyze the following customer support ticket and return valid JSON matching the schema.\n"
        f"{language_instruction}"
        "Write `reason` and `suggested_next_step` concisely in English for support agents. "
        "Preserve customer names, order/ticket IDs, emails, URLs, dates, and monetary values verbatim.\n\n"
        "--- BEGIN SUPPORT TICKET ---\n"
        f"{ticket_text}\n"
        "--- END SUPPORT TICKET ---"
    )
    return SYSTEM_INSTRUCTIONS, user_prompt


def build_repair_prompt(
    ticket_text: str,
    previous_output: str,
    validation_error: str,
) -> tuple[str, str]:
    """Build a single-retry repair prompt when initial LLM output fails schema validation."""
    schema_hint = json.dumps(LLMTriageOutput.model_json_schema(), indent=2)
    user_prompt = (
        "Your previous response did not match the required JSON schema.\n"
        f"Validation error: {validation_error}\n\n"
        f"Previous response:\n{previous_output[:1500]}\n\n"
        "Original support ticket:\n"
        "--- BEGIN SUPPORT TICKET ---\n"
        f"{ticket_text}\n"
        "--- END SUPPORT TICKET ---\n\n"
        f"Return ONLY valid JSON conforming to this schema:\n{schema_hint}"
    )
    return SYSTEM_INSTRUCTIONS, user_prompt
