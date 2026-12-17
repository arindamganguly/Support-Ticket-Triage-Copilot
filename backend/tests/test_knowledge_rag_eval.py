"""Controlled synthetic Knowledge Base retrieval and abstention evaluation tests.

NOTE: All documents, queries, and policies in this suite are synthetic test fixtures
created strictly for evaluating Day 9 retrieval accuracy (Recall@5) and no-answer abstention.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes.knowledge import knowledge_upload_rate_limiter
from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    create_admin_and_login,
    make_test_db_override,
    make_test_settings,
    register_and_login,
)


SYNTHETIC_KB_DOCS: list[dict[str, str]] = [
    {
        "slug": "duplicate-charge-refund",
        "title": "[Synthetic] Duplicate Card Charge & Refund Timeline",
        "category": "Payments",
        "content": (
            "# Duplicate Card Charge & Refund Timeline\n\n"
            "When a card payment is debited twice due to a checkout retry or network timeout, "
            "the duplicate authorization reverses automatically or is refunded within 5 business days.\n"
            "Agents must verify both settlement IDs in the billing ledger before confirming refund completion."
        ),
    },
    {
        "slug": "annual-invoice-vat",
        "title": "[Synthetic] Annual Subscription Invoicing and Tax Receipts",
        "category": "Payments",
        "content": (
            "# Annual Subscription Invoicing and Tax Receipts\n\n"
            "Enterprise customers on annual billing can download GST and VAT tax invoices from Billing > Invoices.\n"
            "Invoice legal entity edits apply prospectively to future billing cycles only."
        ),
    },
    {
        "slug": "mfa-otp-lockout",
        "title": "[Synthetic] Email OTP Expiration & Login Lockout",
        "category": "Account",
        "content": (
            "# Email OTP Expiration & Login Lockout\n\n"
            "Verification OTP codes expire 10 minutes after issuance. Entering 5 consecutive invalid login attempts "
            "or invalid OTP codes triggers a temporary security lockout cooldown of 15 minutes."
        ),
    },
    {
        "slug": "role-promotion-rbac",
        "title": "[Synthetic] Workspace Role Permissions and Admin Access",
        "category": "Account",
        "content": (
            "# Workspace Role Permissions and Admin Access\n\n"
            "Only verified Workspace Admins can promote an Agent to Admin, disable a user account, or assign tickets across agents.\n"
            "The system prevents demoting or disabling the last active Admin."
        ),
    },
    {
        "slug": "webhook-retries-backoff",
        "title": "[Synthetic] Outbound Webhook Timeouts & Exponential Backoff",
        "category": "Technical",
        "content": (
            "# Outbound Webhook Timeouts & Exponential Backoff\n\n"
            "Outbound webhooks wait up to 10 seconds for a 2xx HTTP acknowledgement. Timed-out deliveries retry "
            "with exponential backoff up to 5 attempts before entering the dead-letter log."
        ),
    },
    {
        "slug": "api-rate-limits-429",
        "title": "[Synthetic] REST API Rate Limiting and 429 Retry-After",
        "category": "Technical",
        "content": (
            "# REST API Rate Limiting and 429 Retry-After\n\n"
            "API clients exceeding 120 requests per minute receive HTTP 429 Too Many Requests with a Retry-After header.\n"
            "Integrations should honor Retry-After and avoid tight retry loops."
        ),
    },
    {
        "slug": "sla-priority-targets",
        "title": "[Synthetic] Ticket SLA First Response & Resolution Targets",
        "category": "Policy",
        "content": (
            "# Ticket SLA First Response & Resolution Targets\n\n"
            "Critical urgency tickets require a first response within 1 hour and resolution within 4 hours.\n"
            "High urgency tickets require a first response within 4 hours and resolution within 24 hours."
        ),
    },
    {
        "slug": "waiting-customer-sla",
        "title": "[Synthetic] Waiting for Customer Status and Reopened Tickets",
        "category": "Policy",
        "content": (
            "# Waiting for Customer Status and Reopened Tickets\n\n"
            "Placing a ticket in Waiting for Customer status records response progress without pausing the original SLA clock.\n"
            "Reopened tickets retain their original SLA deadlines."
        ),
    },
    {
        "slug": "data-export-csv-safety",
        "title": "[Synthetic] Analytics CSV Export & Formula Sanitization",
        "category": "FAQ",
        "content": (
            "# Analytics CSV Export & Formula Sanitization\n\n"
            "Exported analytics CSV files restrict ticket identifiers and statuses to operational columns "
            "and sanitize leading spreadsheet formula prefixes such as equals, plus, minus, or at signs."
        ),
    },
    {
        "slug": "account-deletion-retention",
        "title": "[Synthetic] Account Closure & Data Deletion Requests",
        "category": "FAQ",
        "content": (
            "# Account Closure & Data Deletion Requests\n\n"
            "Users requesting permanent account closure or personal data deletion should contact their Workspace Admin "
            "with their registered email address so active assignments can be reassigned before deactivation."
        ),
    },
]

# (query, expected_slug, optional_category)
ANSWERABLE_QUERIES: list[tuple[str, str, str | None]] = [
    ("Customer was charged twice on their card during checkout timeout, how long for refund?", "duplicate-charge-refund", "Payments"),
    ("Where can enterprise billing teams download VAT or GST tax invoices?", "annual-invoice-vat", "Payments"),
    ("How many minutes until email OTP expires and what triggers a security lockout?", "mfa-otp-lockout", "Account"),
    ("Can the last remaining Admin be demoted or disabled by another user?", "role-promotion-rbac", "Account"),
    ("How many retry attempts and timeout seconds do outbound webhooks use?", "webhook-retries-backoff", "Technical"),
    ("Why is our integration seeing HTTP 429 Too Many Requests and Retry-After?", "api-rate-limits-429", "Technical"),
    ("What are the SLA first response and resolution hours for Critical tickets?", "sla-priority-targets", "Policy"),
    ("Does Waiting for Customer pause the SLA clock or do reopened tickets keep original deadlines?", "waiting-customer-sla", "Policy"),
    ("How do exported analytics CSV files neutralize spreadsheet formula injection?", "data-export-csv-safety", "FAQ"),
    ("How should a user request permanent account closure and data deletion?", "account-deletion-retention", "FAQ"),
    ("Verification OTP expired after 10 minutes and account locked after 5 failed attempts", "mfa-otp-lockout", None),
    ("Double debit on card authorization reversal 5 business days", "duplicate-charge-refund", None),
]

UNANSWERABLE_QUERIES: list[str] = [
    "Do you offer on-premise Kubernetes bare-metal appliance installations in Antarctica?",
    "What is the Wi-Fi password for the third floor conference room microwave?",
    "Can we pay invoices using rare collectible postage stamps or physical gold bullion?",
    "Which Martian orbital relay satellite handles deep-space telemetry packets?",
]


def test_synthetic_kb_retrieval_recall_at_5_and_no_answer_abstention(tmp_path: Path):
    knowledge_upload_rate_limiter.clear_all()
    app = create_app()
    test_settings = make_test_settings(
        SLA_CHECKER_ENABLED=False,
        KNOWLEDGE_STORAGE_DIR=str(tmp_path / "eval_kb_storage"),
        KNOWLEDGE_RETRIEVAL_TOP_K=5,
    )
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override

    headers = lambda p: {"Origin": "http://localhost:3000", "X-CSRF-Token": p["csrf_token"]}

    with TestClient(app) as admin_client, TestClient(app) as agent_client:
        admin = create_admin_and_login(
            admin_client, session_factory, email_service, email="admin.eval@example.com", name="Eval Admin"
        )
        agent = register_and_login(
            agent_client, email_service, email="agent.eval@example.com", name="Eval Agent"
        )

        slug_to_doc_id: dict[str, str] = {}
        for item in SYNTHETIC_KB_DOCS:
            up = admin_client.post(
                "/api/v1/knowledge/documents",
                files={"file": (f"{item['slug']}.md", item["content"].encode("utf-8"), "text/markdown")},
                data={"title": item["title"], "category": item["category"]},
                headers=headers(admin),
            )
            assert up.status_code == 201, up.text
            doc_id = up.json()["document"]["id"]
            pub = admin_client.post(
                f"/api/v1/knowledge/documents/{doc_id}/publish",
                headers=headers(admin),
            )
            assert pub.status_code == 200
            slug_to_doc_id[item["slug"]] = doc_id

        # Measure Recall@5 across labeled queries
        hits_at_5 = 0
        for query, expected_slug, category in ANSWERABLE_QUERIES:
            params = {"q": query, "limit": 5}
            if category:
                params["category"] = category
            res = agent_client.get("/api/v1/knowledge/search", params=params)
            assert res.status_code == 200
            returned_doc_ids = [item["document_id"] for item in res.json()["items"]]
            if slug_to_doc_id[expected_slug] in returned_doc_ids:
                hits_at_5 += 1

        recall_at_5 = hits_at_5 / len(ANSWERABLE_QUERIES)
        print(f"\n[KB Eval] Synthetic Recall@5: {hits_at_5}/{len(ANSWERABLE_QUERIES)} = {recall_at_5:.2f}")
        assert recall_at_5 >= 0.9

        # Verify no-answer abstention via ticket triage + knowledge-assist
        abstentions = 0
        for unanswerable in UNANSWERABLE_QUERIES:
            triage = agent_client.post(
                "/api/v1/triage",
                json={"ticket_text": unanswerable, "use_knowledge_base": True},
                headers=headers(agent),
            )
            assert triage.status_code == 200
            assist = triage.json()["knowledge_assist"]
            assert assist is not None
            if assist["insufficient_information"] and not assist["grounded"] and assist["sources"] == []:
                abstentions += 1

        abstention_rate = abstentions / len(UNANSWERABLE_QUERIES)
        print(f"[KB Eval] Unanswerable Abstention Rate: {abstentions}/{len(UNANSWERABLE_QUERIES)} = {abstention_rate:.2f}")
        assert abstention_rate == 1.0
