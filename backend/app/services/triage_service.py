import json
import re
from typing import Any

from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.schemas.triage import (
    LLMTriageOutput,
    TicketTopic,
    TicketUrgency,
    TriageAnalysis,
    URGENCY_TO_PRIORITY_SCORE,
)
from app.services.llm_provider import (
    LLMProvider,
    LLMProviderError,
    ProviderConfigError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    create_llm_provider,
)
from app.services.prompt_builder import build_repair_prompt, build_triage_prompt

SECURITY_PRIVACY_PATTERNS = [
    r"\bunauthorized\b",
    r"\bcompromised\b",
    r"\bhacked\b",
    r"\bdata\s+breach\b",
    r"\bsecurity\s+(?:issue|incident|breach|concern|vulnerability)\b",
    r"\bprivacy\s+(?:issue|breach|concern|violation)\b",
    r"\bleaked\b",
    r"\bexposed\b",
    r"\bsuspicious\s+(?:login|activity|access)\b",
    r"\bunknown\s+(?:device|location|login)\b",
    r"\bphishing\b",
    r"\banother\s+(?:user|customer)(?:'s)?\s+(?:data|account|invoice|details|email)\b",
    r"\bstolen\b",
]

BROAD_OUTAGE_PATTERNS = [
    r"\bcomplete\s+outage\b",
    r"\bsite\s+is\s+down\b",
    r"\bservice\s+is\s+down\b",
    r"\bplatform\s+is\s+down\b",
    r"\bproduction\s+(?:is\s+)?down\b",
    r"\bentire\s+(?:team|company|org|organization)\s+(?:is\s+)?(?:blocked|down|locked\s+out)\b",
    r"\ball\s+users\b",
    r"\beveryone\s+on\s+our\s+team\b",
    r"\b50[023]\s+errors?\s+for\s+everyone\b",
]

TOPIC_KEYWORDS: dict[TicketTopic, list[tuple[str, float]]] = {
    TicketTopic.CANCELLATION: [
        (r"\bcancel(?:lation|ling|ed)?\b", 2.4),
        (r"\bterminate\b", 2.2),
        (r"\bclose\s+(?:my|our)\s+account\b", 2.6),
        (r"\bdelete\s+(?:my|our)\s+account\b", 2.2),
        (r"\bstop\s+(?:my\s+)?renewal\b", 2.5),
        (r"\bauto[- ]?renew\b", 1.8),
        (r"\bend\s+(?:my|our)\s+subscription\b", 2.6),
        (r"\bunsubscribe\b", 1.6),
    ],
    TicketTopic.BILLING: [
        (r"\bcharged\s+twice\b", 3.2),
        (r"\bdouble[- ]?(?:charged|billed)\b", 3.2),
        (r"\bduplicate\s+(?:charge|payment|transaction)\b", 3.2),
        (r"\brefund\b", 2.5),
        (r"\binvoice\b", 2.3),
        (r"\breceipt\b", 2.0),
        (r"\bbilling\b", 2.4),
        (r"\bpayment\b", 2.0),
        (r"\bcharged\b", 2.0),
        (r"\bovercharged\b", 2.6),
        (r"\bcredit\s+card\b", 2.0),
        (r"\bcard\s+declined\b", 2.4),
        (r"\bvat\b|\btax\s+id\b", 2.0),
        (r"\bsubscription\b", 1.1),
        (r"\btransaction\s+id\b", 1.6),
    ],
    TicketTopic.ACCOUNT_ACCESS: [
        (r"\bsign\s+in\b|\blog\s*in\b|\blogin\b", 2.4),
        (r"\bpassword\b", 2.3),
        (r"\breset(?:ting)?\s+(?:my\s+)?password\b", 2.8),
        (r"\blocked\s+out\b|\baccount\s+locked\b", 2.7),
        (r"\b2fa\b|\bmfa\b|\btwo[- ]?factor\b|\bauthenticator\b", 2.6),
        (r"\bsso\b|\bsaml\b", 2.3),
        (r"\bverification\s+(?:code|email|link)\b", 2.2),
        (r"\bsuspended\b", 1.8),
        (r"\baccess\s+(?:to\s+)?(?:my|our)\s+account\b", 2.0),
    ],
    TicketTopic.ORDER_DELIVERY: [
        (r"\border\b", 1.8),
        (r"\bshipped\b|\bshipping\b|\bshipment\b", 2.5),
        (r"\btracking\b", 2.5),
        (r"\bdeliver(?:y|ed)\b", 2.5),
        (r"\bpackage\b|\bparcel\b|\bcourier\b", 2.5),
        (r"\bmissing\s+item\b|\bwrong\s+item\b", 2.6),
        (r"\bdamaged\b", 2.0),
        (r"\bnever\s+arrived\b|\bhasn't\s+arrived\b|\bnot\s+arrived\b", 2.4),
        (r"\bshipping\s+address\b|\bdelivery\s+address\b", 2.6),
    ],
    TicketTopic.TECHNICAL_ISSUE: [
        (r"\bbug\b", 2.4),
        (r"\berror\b|\b50[023]\b|\b404\b", 2.3),
        (r"\bcrash(?:es|ing|ed)?\b", 2.6),
        (r"\btimeout\b|\btiming\s+out\b", 2.4),
        (r"\bwebhook\b|\bapi\b|\bintegration\b", 2.3),
        (r"\bsync(?:ing)?\b", 1.9),
        (r"\bnot\s+loading\b|\bblank\s+screen\b|\bfreez(?:e|ing|es)\b", 2.4),
        (r"\bexport\b|\bupload\b", 1.5),
        (r"\boutage\b|\bdown\b", 2.1),
        (r"\bslow\b|\blatency\b", 2.0),
    ],
    TicketTopic.OTHER: [
        (r"\bfeature\s+request\b|\bsuggestion\b", 2.6),
        (r"\bfeedback\b", 2.2),
        (r"\bpartnership\b|\bpress\b|\bmedia\b", 2.6),
        (r"\bhow\s+(?:do|can)\s+i\b", 1.6),
        (r"\bpricing\b|\benterprise\s+plan\b|\bdemo\b", 1.7),
        (r"\bsupport\s+hours\b|\bbusiness\s+hours\b", 2.4),
        (r"\bprivacy\s+policy\b|\bterms\s+of\s+service\b|\bcompliance\b", 2.0),
    ],
}

HIGH_URGENCY_PATTERNS = [
    r"\bcharged\s+twice\b",
    r"\bduplicate\s+(?:charge|payment)\b",
    r"\bdouble[- ]?(?:charged|billed)\b",
    r"\bcard\s+declined\b",
    r"\bpayment\s+failed\b",
    r"\blocked\s+out\b",
    r"\bblocked\b",
    r"\bdeadline\b",
    r"\brenews?\s+tomorrow\b",
    r"\bnever\s+arrived\b",
    r"\bmissing\b",
    r"\bwrong\s+item\b",
    r"\burgent(?:ly)?\b",
    r"\bpayroll\b|\bpresentation\b|\bflight\b|\bonboarding\b",
]

LOW_URGENCY_PATTERNS = [
    r"\bhow\s+(?:do|can|would)\s+i\b",
    r"\bwondering\b",
    r"\bfeature\s+request\b",
    r"\bsuggestion\b",
    r"\bno\s+rush\b",
    r"\bwhenever\s+you\s+get\s+a\s+chance\b",
    r"\bgeneral\s+question\b",
    r"\bjust\s+asking\b",
    r"\bsupport\s+hours\b",
    r"\bcan\s+you\s+share\b",
    r"\bcurious\b",
]


def has_security_or_privacy_signal(ticket_text: str) -> bool:
    """Return True if the ticket explicitly indicates a security or privacy concern."""
    lowered = ticket_text.lower()
    return any(re.search(pattern, lowered) for pattern in SECURITY_PRIVACY_PATTERNS)


def _strip_json_fences(raw_text: str) -> str:
    """Remove optional markdown code fences surrounding JSON output."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_and_validate_llm_output(raw_text: str) -> LLMTriageOutput:
    """Parse JSON string, normalize enum casing/whitespace, and validate with Pydantic."""
    cleaned = _strip_json_fences(raw_text)
    payload: Any = json.loads(cleaned)
    if not isinstance(payload, dict):
        raise ValueError("Model output JSON must be an object.")

    if isinstance(payload.get("topic"), str):
        payload["topic"] = payload["topic"].strip().lower().replace(" ", "_")
    if isinstance(payload.get("urgency"), str):
        payload["urgency"] = payload["urgency"].strip().lower()

    return LLMTriageOutput.model_validate(payload)


def deterministic_fallback_triage(
    ticket_text: str,
    fallback_reason: str,
    reply_language_code: str | None = None,
) -> TriageAnalysis:
    """Produce a transparent, deterministic triage result when an LLM is unavailable."""
    lowered = ticket_text.lower()
    word_count = len(ticket_text.split())
    security_flag = has_security_or_privacy_signal(ticket_text)
    broad_outage = any(re.search(pattern, lowered) for pattern in BROAD_OUTAGE_PATTERNS)

    scores: dict[TicketTopic, float] = {topic: 0.0 for topic in TicketTopic}
    matched_terms: dict[TicketTopic, list[str]] = {topic: [] for topic in TicketTopic}

    for topic, patterns in TOPIC_KEYWORDS.items():
        for pattern, weight in patterns:
            match = re.search(pattern, lowered)
            if match:
                scores[topic] += weight
                matched_terms[topic].append(match.group(0))

    multilingual_cues: list[tuple[TicketTopic, str, float]] = [
        (TicketTopic.BILLING, "भुगतान", 2.6),
        (TicketTopic.BILLING, "पेमेंट", 2.5),
        (TicketTopic.BILLING, "रिफंड", 2.6),
        (TicketTopic.BILLING, "पैसे कट", 2.6),
        (TicketTopic.ORDER_DELIVERY, "ऑर्डर", 1.8),
        (TicketTopic.ORDER_DELIVERY, "डिलीवरी", 2.5),
        (TicketTopic.ACCOUNT_ACCESS, "लॉगिन", 2.5),
        (TicketTopic.ACCOUNT_ACCESS, "पासवर्ड", 2.5),
        (TicketTopic.CANCELLATION, "रद्द", 2.5),
        (TicketTopic.BILLING, "পেমেন্ট", 2.6),
        (TicketTopic.BILLING, "রিফান্ড", 2.6),
        (TicketTopic.BILLING, "টাকা", 2.1),
        (TicketTopic.ORDER_DELIVERY, "অর্ডার", 1.8),
        (TicketTopic.ORDER_DELIVERY, "ডেলিভারি", 2.5),
        (TicketTopic.ACCOUNT_ACCESS, "লগইন", 2.5),
        (TicketTopic.ACCOUNT_ACCESS, "পাসওয়ার্ড", 2.5),
        (TicketTopic.CANCELLATION, "বাতিল", 2.5),
        (TicketTopic.BILLING, "reembolso", 2.5),
        (TicketTopic.BILLING, "factura", 2.3),
        (TicketTopic.BILLING, "cobro", 2.2),
        (TicketTopic.BILLING, "remboursement", 2.5),
        (TicketTopic.BILLING, "paiement", 2.2),
        (TicketTopic.BILLING, "zahlung", 2.2),
        (TicketTopic.BILLING, "rückerstattung", 2.5),
    ]
    for topic, token, weight in multilingual_cues:
        if token in lowered:
            scores[topic] += weight
            matched_terms[topic].append(token)

    # Avoid misclassifying cancellation requests that mention "subscription" as billing
    if scores[TicketTopic.CANCELLATION] >= 2.0 and scores[TicketTopic.BILLING] < 2.0:
        scores[TicketTopic.BILLING] = max(0.0, scores[TicketTopic.BILLING] - 1.1)

    ranked_topics = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    top_topic, top_score = ranked_topics[0]
    second_topic, second_score = ranked_topics[1]

    if top_score == 0.0:
        selected_topic = TicketTopic.OTHER
    else:
        selected_topic = top_topic

    ambiguous = False
    if word_count < 6 or len(ticket_text.strip()) < 25:
        ambiguous = True
    elif top_score > 0 and second_score > 0 and (top_score - second_score) <= 0.6 and second_score >= 1.8:
        ambiguous = True
    elif top_score == 0.0:
        ambiguous = True

    # Determine urgency without letting tone alone escalate to critical
    if security_flag or broad_outage:
        selected_urgency = TicketUrgency.CRITICAL
    elif any(re.search(pattern, lowered) for pattern in HIGH_URGENCY_PATTERNS):
        selected_urgency = TicketUrgency.HIGH
    elif any(re.search(pattern, lowered) for pattern in LOW_URGENCY_PATTERNS) and top_score <= 2.8:
        selected_urgency = TicketUrgency.LOW
    elif selected_topic == TicketTopic.OTHER and top_score <= 2.6:
        selected_urgency = TicketUrgency.LOW
    else:
        selected_urgency = TicketUrgency.MEDIUM

    if security_flag and selected_topic == TicketTopic.OTHER:
        selected_topic = TicketTopic.ACCOUNT_ACCESS

    # Compute rough non-calibrated confidence estimate
    if security_flag or broad_outage:
        confidence = 0.86
    elif ambiguous:
        confidence = 0.52
    elif top_score >= 4.5:
        confidence = 0.88
    elif top_score >= 2.4:
        confidence = 0.78
    else:
        confidence = 0.68

    human_review_required = security_flag or ambiguous or confidence < 0.65

    # Build grounded reason, next step, and safe draft reply
    if security_flag:
        reason = (
            "The ticket describes a potential security or privacy concern, which requires "
            "critical priority and human review. (Deterministic demo fallback)"
        )
    elif broad_outage:
        reason = (
            "The ticket reports a broad service outage affecting multiple users or production "
            "workflows, indicating critical urgency. (Deterministic demo fallback)"
        )
    elif ambiguous:
        if top_score > 0 and second_score >= 1.8:
            reason = (
                f"The ticket contains signals for both {top_topic.value} and {second_topic.value}, "
                "so confidence is lowered and human review is recommended. (Deterministic demo fallback)"
            )
        else:
            reason = (
                "The ticket text is brief or lacks clear category details, so confidence is lowered "
                "and human review is recommended. (Deterministic demo fallback)"
            )
    else:
        cues = ", ".join(f"'{term}'" for term in matched_terms[selected_topic][:3])
        reason = (
            f"Classified as {selected_topic.value} with {selected_urgency.value} urgency based on "
            f"ticket signals ({cues}). (Deterministic demo fallback)"
        )

    next_steps = {
        TicketTopic.BILLING: (
            "Check the billing ledger and transaction records in the payment system, then verify "
            "applicable billing or refund eligibility before replying."
        ),
        TicketTopic.TECHNICAL_ISSUE: (
            "Review service logs and recent error reports matching the described symptoms, and "
            "check the status page or engineering escalation queue."
        ),
        TicketTopic.ACCOUNT_ACCESS: (
            "Verify account status and authentication logs using standard identity-verification "
            "procedures without requesting passwords or passcodes."
        ),
        TicketTopic.ORDER_DELIVERY: (
            "Look up the order and carrier tracking status in the fulfillment system to confirm "
            "current location or exception details."
        ),
        TicketTopic.CANCELLATION: (
            "Review the active subscription status and renewal date, and follow the standard "
            "cancellation confirmation checklist."
        ),
        TicketTopic.OTHER: (
            "Review the inquiry details and route or respond with the relevant documentation or "
            "team contact."
        ),
    }

    if security_flag:
        suggested_next_step = (
            "Escalate immediately to the security and account-safety queue for human review, "
            "session audit, and protective containment."
        )
    else:
        suggested_next_step = next_steps[selected_topic]

    draft_replies = {
        TicketTopic.BILLING: (
            "Hello,\n\n"
            "Thank you for reaching out about this billing issue. I understand how frustrating "
            "unexpected or duplicate charges can be. We are reviewing the billing details you "
            "shared and will verify the transaction records before confirming the next step.\n\n"
            "If you have any additional receipt or reference numbers you would like us to check "
            "(please do not share full card numbers), feel free to reply here.\n\n"
            "Best regards,\nSupport Team"
        ),
        TicketTopic.TECHNICAL_ISSUE: (
            "Hello,\n\n"
            "Thank you for reporting this technical issue. I am sorry for the disruption this has "
            "caused. Our team needs to review the error details and reproduce the behavior to "
            "identify the right fix.\n\n"
            "If you can share the approximate time the issue occurred and any visible error message "
            "or browser/app version, that will help us investigate promptly.\n\n"
            "Best regards,\nSupport Team"
        ),
        TicketTopic.ACCOUNT_ACCESS: (
            "Hello,\n\n"
            "Thank you for contacting us about accessing your account. We understand how important "
            "it is to get signed back in smoothly. We will review your account access status and "
            "walk you through a safe verification step.\n\n"
            "For your security, please never share your password or one-time passcodes in your reply.\n\n"
            "Best regards,\nSupport Team"
        ),
        TicketTopic.ORDER_DELIVERY: (
            "Hello,\n\n"
            "Thank you for reaching out about your order delivery. I understand it is concerning "
            "when a shipment is delayed or missing. We are checking the order and carrier tracking "
            "details so we can give you an accurate update.\n\n"
            "If you have an order reference number handy and have not included it yet, please feel "
            "free to share it here.\n\n"
            "Best regards,\nSupport Team"
        ),
        TicketTopic.CANCELLATION: (
            "Hello,\n\n"
            "Thank you for reaching out regarding your cancellation request. We can help review "
            "your subscription status and ensure your request is handled accurately before any "
            "upcoming billing cycle.\n\n"
            "We will verify the account details and follow up with confirmation of the next step.\n\n"
            "Best regards,\nSupport Team"
        ),
        TicketTopic.OTHER: (
            "Hello,\n\n"
            "Thank you for reaching out to us. We have received your message and are reviewing your "
            "request so we can provide accurate information or connect you with the right team.\n\n"
            "We will follow up shortly with more details.\n\n"
            "Best regards,\nSupport Team"
        ),
    }

    localized_replies = {
        "hi": (
            "संपर्क करने के लिए धन्यवाद। हमें आपका संदेश प्राप्त हो गया है और हमारी सहायता टीम "
            "संबंधित विवरण की जांच कर रही है। कृपया इस थ्रेड में पासवर्ड या OTP साझा न करें।\n\n"
            "सादर,\nसपोर्ट टीम"
        ),
        "bn": (
            "যোগাযোগ করার জন্য ধন্যবাদ। আমরা আপনার বার্তাটি পেয়েছি এবং আমাদের সাপোর্ট টিম "
            "বিষয়টি যাচাই করছে। নিরাপত্তার জন্য অনুগ্রহ করে এখানে পাসওয়ার্ড বা OTP দেবেন না।\n\n"
            "ধন্যবাদ,\nসাপোর্ট টিম"
        ),
        "es": (
            "Gracias por contactarnos. Hemos recibido su solicitud y nuestro equipo de soporte "
            "está revisando los detalles para ayudarle.\n\nSaludos,\nEquipo de Soporte"
        ),
        "fr": (
            "Merci de nous avoir contactés. Nous avons bien reçu votre demande et notre équipe "
            "examine les détails afin de vous répondre rapidement.\n\nCordialement,\nÉquipe Support"
        ),
        "de": (
            "Vielen Dank für Ihre Nachricht. Wir haben Ihre Anfrage erhalten und unser Support-Team "
            "prüft die Details, um Ihnen weiterzuhelfen.\n\nMit freundlichen Grüßen,\nSupport-Team"
        ),
    }

    if reply_language_code and reply_language_code in localized_replies:
        draft_reply = localized_replies[reply_language_code]
    elif security_flag:
        draft_reply = (
            "Hello,\n\n"
            "Thank you for alerting us right away. We take account security and privacy very "
            "seriously. Our team is escalating this report for immediate human review so we can "
            "check recent access activity and help secure the account.\n\n"
            "For your protection, please do not share passwords, verification codes, or sensitive "
            "payment details in this thread while we review.\n\n"
            "Best regards,\nSupport Team"
        )
    else:
        draft_reply = draft_replies[selected_topic]

    return TriageAnalysis(
        topic=selected_topic,
        urgency=selected_urgency,
        priority_score=URGENCY_TO_PRIORITY_SCORE[selected_urgency],
        confidence=round(confidence, 2),
        reason=reason,
        suggested_next_step=suggested_next_step,
        draft_reply=draft_reply,
        human_review_required=human_review_required,
        provider="deterministic_fallback",
        used_fallback=True,
        fallback_reason=fallback_reason,
    )


class TriageService:
    """Coordinates prompt building, LLM calls, schema validation, and safe fallback."""

    def __init__(
        self,
        settings: Settings | None = None,
        provider: LLMProvider | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._provider = provider if provider is not None else create_llm_provider(self._settings)

    async def triage_ticket(
        self,
        ticket_text: str,
        *,
        reply_language_code: str | None = None,
        reply_language_name: str | None = None,
    ) -> TriageAnalysis:
        """Triage a support ticket using the configured LLM or deterministic fallback."""
        cleaned_ticket = ticket_text.strip()
        if self._provider is None:
            return deterministic_fallback_triage(
                cleaned_ticket,
                fallback_reason=(
                    "No valid LLM API key is configured. Running deterministic demo fallback."
                ),
                reply_language_code=reply_language_code,
            )

        system_instruction, user_prompt = build_triage_prompt(
            cleaned_ticket,
            reply_language_code=reply_language_code,
            reply_language_name=reply_language_name,
        )

        try:
            raw_output = await self._provider.generate_json(system_instruction, user_prompt)
        except ProviderTimeoutError:
            return deterministic_fallback_triage(
                cleaned_ticket,
                fallback_reason="LLM provider timed out. Used deterministic demo fallback.",
                reply_language_code=reply_language_code,
            )
        except ProviderRateLimitError:
            return deterministic_fallback_triage(
                cleaned_ticket,
                fallback_reason="LLM provider rate limit reached. Used deterministic demo fallback.",
                reply_language_code=reply_language_code,
            )
        except ProviderConfigError:
            return deterministic_fallback_triage(
                cleaned_ticket,
                fallback_reason="LLM provider credentials were rejected. Used deterministic demo fallback.",
                reply_language_code=reply_language_code,
            )
        except LLMProviderError:
            return deterministic_fallback_triage(
                cleaned_ticket,
                fallback_reason="LLM provider request failed. Used deterministic demo fallback.",
                reply_language_code=reply_language_code,
            )

        parsed_output: LLMTriageOutput | None = None
        validation_error_message = ""
        try:
            parsed_output = _parse_and_validate_llm_output(raw_output)
        except (ValueError, json.JSONDecodeError, ValidationError) as exc:
            validation_error_message = str(exc)

        # Retry at most once with a repair instruction if schema validation failed
        if parsed_output is None:
            repair_sys, repair_user = build_repair_prompt(
                ticket_text=cleaned_ticket,
                previous_output=raw_output,
                validation_error=validation_error_message,
            )
            try:
                repaired_raw = await self._provider.generate_json(repair_sys, repair_user)
                parsed_output = _parse_and_validate_llm_output(repaired_raw)
            except (LLMProviderError, ValueError, json.JSONDecodeError, ValidationError):
                return deterministic_fallback_triage(
                    cleaned_ticket,
                    fallback_reason=(
                        "LLM output failed schema validation after retry. Used deterministic demo fallback."
                    ),
                    reply_language_code=reply_language_code,
                )

        # Enforce security/privacy and low-confidence human review guardrails
        urgency = parsed_output.urgency
        human_review_required = parsed_output.human_review_required
        if has_security_or_privacy_signal(cleaned_ticket):
            urgency = TicketUrgency.CRITICAL
            human_review_required = True
        elif parsed_output.confidence < 0.65:
            human_review_required = True

        return TriageAnalysis(
            topic=parsed_output.topic,
            urgency=urgency,
            priority_score=URGENCY_TO_PRIORITY_SCORE[urgency],
            confidence=round(parsed_output.confidence, 2),
            reason=parsed_output.reason.strip(),
            suggested_next_step=parsed_output.suggested_next_step.strip(),
            draft_reply=parsed_output.draft_reply.strip(),
            human_review_required=human_review_required,
            provider=self._provider.provider_name,
            used_fallback=False,
            fallback_reason=None,
        )
