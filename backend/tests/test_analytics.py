import csv
from datetime import datetime, timedelta, timezone
import io
import uuid

from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ticket import Ticket
from app.models.ticket_assignment_history import TicketAssignmentHistory
from app.models.ticket_status_history import TicketStatusHistory
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    create_admin_and_login,
    make_test_db_override,
    make_test_settings,
    register_and_login,
)


def _make_shared_app():
    app = create_app()
    test_settings = make_test_settings(SLA_CHECKER_ENABLED=False)
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def _headers(login_payload: dict) -> dict[str, str]:
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": login_payload["csrf_token"],
    }


def _seed_ticket(
    db,
    *,
    owner_id: str,
    topic: str = "billing",
    urgency: str = "high",
    status: str = "open",
    created_at: datetime,
    assigned_to_id: str | None = None,
    assigned_by_id: str | None = None,
    assigned_at: datetime | None = None,
    first_response_due_at: datetime | None = None,
    resolution_due_at: datetime | None = None,
    first_responded_at: datetime | None = None,
    first_responded_by_id: str | None = None,
    resolved_at: datetime | None = None,
    ticket_text: str = "Sample support ticket for analytics.",
) -> Ticket:
    tid = str(uuid.uuid4())
    ticket = Ticket(
        id=tid,
        user_id=owner_id,
        ticket_text=ticket_text,
        topic=topic,
        urgency=urgency,
        priority_score=3,
        confidence=0.9,
        reason="Test fixture",
        suggested_next_step="Review",
        draft_reply="Hello",
        human_review_required=False,
        provider="deterministic_fallback",
        used_fallback=True,
        status=status,
        assigned_to_id=assigned_to_id,
        assigned_by_id=assigned_by_id,
        assigned_at=assigned_at,
        first_response_due_at=first_response_due_at,
        resolution_due_at=resolution_due_at,
        sla_warning_threshold_percent=20,
        first_responded_at=first_responded_at,
        first_responded_by_id=first_responded_by_id,
        resolved_at=resolved_at,
        created_at=created_at,
        updated_at=resolved_at or first_responded_at or assigned_at or created_at,
    )
    db.add(ticket)
    db.flush()
    db.add(
        TicketStatusHistory(
            ticket_id=tid,
            old_status=None,
            new_status="open",
            changed_by_id=owner_id,
            note="Ticket created",
            created_at=created_at,
        )
    )
    if assigned_to_id and assigned_at:
        db.add(
            TicketAssignmentHistory(
                ticket_id=tid,
                from_agent_id=None,
                to_agent_id=assigned_to_id,
                changed_by_id=assigned_by_id or owner_id,
                changed_at=assigned_at,
            )
        )
    return ticket


def test_analytics_rbac_unauthenticated_and_agent_forbidden():
    app, _, session_factory, email_service = _make_shared_app()
    anon_client = TestClient(app)
    admin_client = TestClient(app)
    agent_a_client = TestClient(app)
    agent_b_client = TestClient(app)

    create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Analytics Admin",
        email="analytics-admin@example.com",
    )
    agent_a_login = register_and_login(
        agent_a_client,
        email_service=email_service,
        name="Agent Alpha",
        email="alpha@example.com",
    )
    agent_b_login = register_and_login(
        agent_b_client,
        email_service=email_service,
        name="Agent Beta",
        email="beta@example.com",
    )
    agent_b_id = agent_b_login["user"]["id"]

    admin_paths = [
        "/api/v1/admin/analytics/overview",
        "/api/v1/admin/analytics/ticket-trends",
        "/api/v1/admin/analytics/category-distribution",
        "/api/v1/admin/analytics/urgency-distribution",
        "/api/v1/admin/analytics/status-distribution",
        "/api/v1/admin/analytics/agent-performance",
        "/api/v1/admin/analytics/sla-performance",
        "/api/v1/admin/reports/tickets.csv",
        "/api/v1/admin/reports/distributions.csv",
        "/api/v1/admin/reports/agents.csv",
        "/api/v1/admin/reports/sla.csv",
    ]
    agent_paths = [
        "/api/v1/agent/analytics/overview",
        "/api/v1/agent/analytics/ticket-trends",
        "/api/v1/agent/analytics/category-distribution",
        "/api/v1/agent/analytics/urgency-distribution",
        "/api/v1/agent/analytics/status-distribution",
        "/api/v1/agent/analytics/sla-performance",
        "/api/v1/agent/reports/tickets.csv",
    ]

    for path in admin_paths + agent_paths:
        assert anon_client.get(path).status_code == 401, path

    for path in admin_paths:
        res = agent_a_client.get(path)
        assert res.status_code == 403, f"Expected 403 for Agent on {path}, got {res.status_code}"

    # Agent cannot spoof agent_id filter to inspect another agent
    for path in agent_paths:
        res = agent_a_client.get(f"{path}?agent_id={agent_b_id}")
        assert res.status_code == 403, f"Expected 403 for spoofed agent_id on {path}"

    # Admin succeeds on all Admin analytics endpoints
    for path in admin_paths:
        res = admin_client.get(path)
        assert res.status_code == 200, f"Expected 200 for Admin on {path}, got {res.status_code}: {res.text}"

    # Agent succeeds on own analytics endpoints (and own agent_id matches)
    assert agent_a_client.get("/api/v1/agent/analytics/overview").status_code == 200
    assert (
        agent_a_client.get(
            f"/api/v1/agent/analytics/overview?agent_id={agent_a_login['user']['id']}"
        ).status_code
        == 200
    )


def test_admin_and_agent_metrics_date_boundaries_sla_and_reopened_tickets():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_a_client = TestClient(app)
    agent_b_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Ops Admin",
        email="ops-admin@example.com",
    )
    agent_a_login = register_and_login(
        agent_a_client,
        email_service=email_service,
        name="Agent One",
        email="agent-one@example.com",
    )
    agent_b_login = register_and_login(
        agent_b_client,
        email_service=email_service,
        name="Agent Two",
        email="agent-two@example.com",
    )
    admin_id = admin_login["user"]["id"]
    agent_a_id = agent_a_login["user"]["id"]
    agent_b_id = agent_b_login["user"]["id"]

    # Range tested: 2026-12-01 .. 2026-12-07 -> [2026-12-01T00:00:00Z, 2026-12-08T00:00:00Z)
    with session_factory() as db:
        # T1: Exactly on start boundary (included), assigned to Agent A, FR met (30m), Res met (120m)
        t1_created = datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc)
        t1 = _seed_ticket(
            db,
            owner_id=admin_id,
            topic="billing",
            urgency="high",
            status="resolved",
            created_at=t1_created,
            assigned_to_id=agent_a_id,
            assigned_by_id=admin_id,
            assigned_at=t1_created + timedelta(minutes=5),
            first_response_due_at=t1_created + timedelta(minutes=60),
            resolution_due_at=t1_created + timedelta(minutes=480),
            first_responded_at=t1_created + timedelta(minutes=30),
            first_responded_by_id=agent_a_id,
            resolved_at=t1_created + timedelta(minutes=120),
            ticket_text="T1 billing resolved met",
        )
        db.add(
            TicketStatusHistory(
                ticket_id=t1.id,
                old_status="open",
                new_status="resolved",
                changed_by_id=agent_a_id,
                created_at=t1_created + timedelta(minutes=120),
            )
        )

        # T2: Reopened and re-resolved! First resolved at 2026-12-02 (60m), reopened, final resolved at 2026-12-03 (240m)
        # Resolution SLA breached (due at +120m, final resolved at +240m), FR met (20m) -> overall ticket SLA breached
        t2_created = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)
        t2_final_res = t2_created + timedelta(hours=24)  # 2026-12-03 10:00Z
        t2 = _seed_ticket(
            db,
            owner_id=admin_id,
            topic="technical_issue",
            urgency="critical",
            status="closed",
            created_at=t2_created,
            assigned_to_id=agent_a_id,
            assigned_by_id=admin_id,
            assigned_at=t2_created + timedelta(minutes=10),
            first_response_due_at=t2_created + timedelta(minutes=30),
            resolution_due_at=t2_created + timedelta(minutes=240),
            first_responded_at=t2_created + timedelta(minutes=20),
            first_responded_by_id=agent_a_id,
            resolved_at=t2_final_res,
            ticket_text="T2 reopened and re-resolved",
        )
        db.add_all(
            [
                TicketStatusHistory(
                    ticket_id=t2.id,
                    old_status="open",
                    new_status="resolved",
                    changed_by_id=agent_a_id,
                    created_at=t2_created + timedelta(minutes=60),
                ),
                TicketStatusHistory(
                    ticket_id=t2.id,
                    old_status="resolved",
                    new_status="in_progress",
                    changed_by_id=admin_id,
                    note="Reopened",
                    created_at=t2_created + timedelta(minutes=180),
                ),
                TicketStatusHistory(
                    ticket_id=t2.id,
                    old_status="in_progress",
                    new_status="resolved",
                    changed_by_id=agent_a_id,
                    created_at=t2_final_res,
                ),
                TicketStatusHistory(
                    ticket_id=t2.id,
                    old_status="resolved",
                    new_status="closed",
                    changed_by_id=admin_id,
                    created_at=t2_final_res + timedelta(minutes=15),
                ),
            ]
        )

        # T3: Resolved once then reopened -> currently 'in_progress' (MUST NOT count as resolved!)
        # Missing SLA deadlines -> counts as not_measurable
        t3_created = datetime(2026, 12, 4, 8, 0, 0, tzinfo=timezone.utc)
        t3 = _seed_ticket(
            db,
            owner_id=admin_id,
            topic="account_access",
            urgency="medium",
            status="in_progress",
            created_at=t3_created,
            assigned_to_id=agent_b_id,
            assigned_by_id=admin_id,
            assigned_at=t3_created + timedelta(minutes=15),
            first_response_due_at=None,
            resolution_due_at=None,
            first_responded_at=t3_created + timedelta(minutes=45),
            first_responded_by_id=None,  # Legacy unattributed first response
            resolved_at=None,
            ticket_text="T3 currently reopened and missing SLA",
        )
        db.add_all(
            [
                TicketStatusHistory(
                    ticket_id=t3.id,
                    old_status="open",
                    new_status="resolved",
                    changed_by_id=agent_b_id,
                    created_at=t3_created + timedelta(minutes=90),
                ),
                TicketStatusHistory(
                    ticket_id=t3.id,
                    old_status="resolved",
                    new_status="in_progress",
                    changed_by_id=agent_b_id,
                    note="Customer still locked out",
                    created_at=t3_created + timedelta(minutes=120),
                ),
            ]
        )

        # T4: Unassigned open ticket created on 2026-12-07 23:59:59Z (included in [Dec 1, Dec 8))
        # Both SLA deadlines in past (breached)
        t4_created = datetime(2026, 12, 7, 23, 59, 59, tzinfo=timezone.utc)
        _seed_ticket(
            db,
            owner_id=admin_id,
            topic="billing",
            urgency="low",
            status="open",
            created_at=t4_created,
            assigned_to_id=None,
            first_response_due_at=t4_created + timedelta(minutes=60),
            resolution_due_at=t4_created + timedelta(minutes=120),
            ticket_text="T4 unassigned end boundary",
        )

        # T5: Exactly at exclusive end boundary 2026-12-08T00:00:00Z (MUST be excluded from Dec 1..Dec 7!)
        # Note: open status still counts toward currently_open snapshot!
        t5_created = datetime(2026, 12, 8, 0, 0, 0, tzinfo=timezone.utc)
        _seed_ticket(
            db,
            owner_id=admin_id,
            topic="other",
            urgency="low",
            status="open",
            created_at=t5_created,
            assigned_to_id=agent_a_id,
            assigned_by_id=admin_id,
            assigned_at=t5_created,
            ticket_text="T5 outside end boundary",
        )

        # T6: Before start boundary 2026-11-30T23:59:59Z (excluded from Dec 1..Dec 7)
        t6_created = datetime(2026, 11, 30, 23, 59, 59, tzinfo=timezone.utc)
        _seed_ticket(
            db,
            owner_id=admin_id,
            topic="cancellation",
            urgency="medium",
            status="open",
            created_at=t6_created,
            ticket_text="T6 before start boundary",
        )
        db.commit()

    qs = "start_date=2026-12-01&end_date=2026-12-07"

    # 1. Admin Overview
    ov_res = admin_client.get(f"/api/v1/admin/analytics/overview?{qs}")
    assert ov_res.status_code == 200, ov_res.text
    ov = ov_res.json()
    assert ov["tickets_created"] == 4  # T1, T2, T3, T4
    assert ov["tickets_resolved"] == 2  # T1, T2 (T3 reopened & in_progress, so excluded!)
    assert ov["currently_open"] == 4  # T3, T4, T5, T6 are non-terminal across all dates
    # Avg first response across T1 (1800s), T2 (1200s), T3 (2700s) = 5700 / 3 = 1900.0s
    assert ov["first_response_eligible_count"] == 3
    assert ov["average_first_response_seconds"] == 1900.0
    # Avg resolution across T1 (7200s) and T2 final resolution (86400s) = 93600 / 2 = 46800.0s
    assert ov["resolution_eligible_count"] == 2
    assert ov["average_resolution_seconds"] == 46800.0
    # SLA: T1=met, T2=breached, T3=not_measurable (missing), T4=breached -> met=1, breached=2, eligible=3, rate=33.3%
    assert ov["sla_met_count"] == 1
    assert ov["sla_breached_count"] == 2
    assert ov["sla_eligible_count"] == 3
    assert ov["sla_not_measurable_count"] == 1
    assert ov["sla_compliance_rate"] == 33.3

    # 2. Category & Urgency filters on Admin overview
    billing_ov = admin_client.get(f"/api/v1/admin/analytics/overview?{qs}&category=billing").json()
    assert billing_ov["tickets_created"] == 2  # T1 and T4
    assert billing_ov["tickets_resolved"] == 1  # T1

    # 3. Category, Urgency, Status distributions
    cat_dist = admin_client.get(f"/api/v1/admin/analytics/category-distribution?{qs}").json()
    assert cat_dist["total_tickets"] == 4
    cat_map = {item["category"]: item["count"] for item in cat_dist["items"]}
    assert cat_map == {"billing": 2, "account_access": 1, "technical_issue": 1}

    urg_dist = admin_client.get(f"/api/v1/admin/analytics/urgency-distribution?{qs}").json()
    assert urg_dist["total_tickets"] == 4
    urg_map = {item["urgency"]: item["count"] for item in urg_dist["items"]}
    assert urg_map["critical"] == 1
    assert urg_map["high"] == 1
    assert urg_map["medium"] == 1
    assert urg_map["low"] == 1

    st_dist = admin_client.get(f"/api/v1/admin/analytics/status-distribution?{qs}").json()
    assert st_dist["total_tickets"] == 4
    st_map = {item["status"]: item["count"] for item in st_dist["items"]}
    assert st_map == {
        "open": 1,
        "in_progress": 1,
        "waiting_for_customer": 0,
        "resolved": 1,
        "closed": 1,
    }

    # 4. Trends (7 days: Dec 1..Dec 7)
    trends = admin_client.get(f"/api/v1/admin/analytics/ticket-trends?{qs}&group_by=day").json()
    assert len(trends["series"]) == 7
    assert trends["total_created"] == 4
    assert trends["total_resolved"] == 2
    by_day = {row["bucket"]: row for row in trends["series"]}
    assert by_day["2026-12-01"]["created_count"] == 1
    assert by_day["2026-12-01"]["resolved_count"] == 1
    assert by_day["2026-12-02"]["created_count"] == 1
    assert by_day["2026-12-02"]["resolved_count"] == 0  # intermediate resolution superseded by reopen!
    assert by_day["2026-12-03"]["resolved_count"] == 1  # final resolution on Dec 3!

    # 5. Agent Performance (Admin only)
    ap = admin_client.get(f"/api/v1/admin/analytics/agent-performance?{qs}").json()
    by_agent = {item["agent_id"]: item for item in ap["items"]}
    a_perf = by_agent[agent_a_id]
    assert a_perf["active_workload"] == 1  # T5 (open)
    assert a_perf["tickets_assigned_in_period"] == 2  # T1, T2
    assert a_perf["tickets_resolved_in_period"] == 2  # T1, T2
    assert a_perf["first_response_eligible_count"] == 2
    assert a_perf["average_first_response_seconds"] == 1500.0  # (1800 + 1200) / 2
    assert a_perf["sla_met_count"] == 1
    assert a_perf["sla_breached_count"] == 1
    assert a_perf["sla_compliance_rate"] == 50.0

    # Agent B had T3 (missing first_responded_by_id, reopened so 0 resolved, missing SLA -> rate=None)
    b_perf = by_agent[agent_b_id]
    assert b_perf["active_workload"] == 1  # T3
    assert b_perf["tickets_assigned_in_period"] == 1
    assert b_perf["tickets_resolved_in_period"] == 0
    assert b_perf["first_response_eligible_count"] == 0
    assert b_perf["average_first_response_seconds"] is None
    assert b_perf["sla_eligible_count"] == 0
    assert b_perf["sla_compliance_rate"] is None

    # 6. Agent A Analytics Overview (strictly scoped to Agent A)
    agent_a_ov = agent_a_client.get(f"/api/v1/agent/analytics/overview?{qs}").json()
    assert agent_a_ov["tickets_created"] == 2  # T1, T2
    assert agent_a_ov["tickets_assigned_in_period"] == 2
    assert agent_a_ov["currently_assigned_active"] == 1  # T5
    assert agent_a_ov["currently_assigned_total"] == 3  # T1, T2, T5
    assert agent_a_ov["tickets_resolved"] == 2
    assert agent_a_ov["average_first_response_seconds"] == 1500.0
    assert agent_a_ov["sla_compliance_rate"] == 50.0

    # 7. Agent B Analytics Overview (discloses unattributed first response & zero division safe)
    agent_b_ov = agent_b_client.get(f"/api/v1/agent/analytics/overview?{qs}").json()
    assert agent_b_ov["tickets_created"] == 1  # T3
    assert agent_b_ov["tickets_resolved"] == 0
    assert agent_b_ov["average_first_response_seconds"] is None
    assert agent_b_ov["first_response_eligible_count"] == 0
    assert agent_b_ov["first_response_unattributed_count"] == 1
    assert agent_b_ov["average_resolution_seconds"] is None
    assert agent_b_ov["sla_eligible_count"] == 0
    assert agent_b_ov["sla_compliance_rate"] is None

    # 8. Empty range returns clean zero/null metrics (no fabricated sample data)
    empty_ov = admin_client.get(
        "/api/v1/admin/analytics/overview?start_date=2025-01-01&end_date=2025-01-07"
    ).json()
    assert empty_ov["tickets_created"] == 0
    assert empty_ov["tickets_resolved"] == 0
    assert empty_ov["average_first_response_seconds"] is None
    assert empty_ov["average_resolution_seconds"] is None
    assert empty_ov["sla_compliance_rate"] is None
    assert empty_ov["sla_eligible_count"] == 0


def test_first_response_endpoint_persists_responder_attribution():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Attr Admin",
        email="attr-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Attr Agent",
        email="attr-agent@example.com",
    )
    agent_id = agent_login["user"]["id"]

    t_res = admin_client.post(
        "/api/v1/triage",
        json={"ticket_text": "Duplicate charge on my monthly billing statement."},
        headers=_headers(admin_login),
    )
    assert t_res.status_code == 200
    ticket_id = t_res.json()["ticket_id"]

    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{ticket_id}/assign",
            json={"agent_id": agent_id},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )

    fr_res = agent_client.post(
        f"/api/v1/tickets/{ticket_id}/first-response",
        headers=_headers(agent_login),
    )
    assert fr_res.status_code == 200

    with session_factory() as db:
        ticket = db.get(Ticket, ticket_id)
        assert ticket is not None
        assert ticket.first_responded_by_id == agent_id

    # Agent analytics reflects the attributed first response
    today = datetime.now(timezone.utc).date().isoformat()
    agent_ov = agent_client.get(
        f"/api/v1/agent/analytics/overview?start_date={today}&end_date={today}"
    ).json()
    assert agent_ov["first_response_eligible_count"] == 1
    assert agent_ov["average_first_response_seconds"] is not None


def test_csv_exports_filtering_escaping_formula_injection_and_privacy():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="CSV Admin",
        email="csv-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="=HYPERLINK(\"http://evil\",\"Bob\")",
        email="csv-agent@example.com",
    )
    admin_id = admin_login["user"]["id"]
    agent_id = agent_login["user"]["id"]

    t_created = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)
    with session_factory() as db:
        _seed_ticket(
            db,
            owner_id=admin_id,
            topic="billing",
            urgency="high",
            status="open",
            created_at=t_created,
            assigned_to_id=agent_id,
            assigned_by_id=admin_id,
            assigned_at=t_created,
            first_response_due_at=t_created + timedelta(minutes=60),
            resolution_due_at=t_created + timedelta(minutes=480),
            ticket_text='=CMD("calc"), "quoted", and\nmultiline +1-2@evil',
        )
        _seed_ticket(
            db,
            owner_id=admin_id,
            topic="technical_issue",
            urgency="low",
            status="open",
            created_at=t_created,
            assigned_to_id=None,
            ticket_text="  @SUM(1+1) unassigned technical ticket",
        )
        db.commit()

    qs = "start_date=2026-12-05&end_date=2026-12-05"

    # Admin filtered export (billing only -> 1 row)
    admin_csv_res = admin_client.get(f"/api/v1/admin/reports/tickets.csv?{qs}&category=billing")
    assert admin_csv_res.status_code == 200
    assert "text/csv" in admin_csv_res.headers["content-type"]
    assert "ticket-summary-" in admin_csv_res.headers["content-disposition"]
    assert "X-Report-Period-Start" in admin_csv_res.headers
    assert "X-Report-Generated-At" in admin_csv_res.headers

    # Ensure sensitive fields/emails are never leaked
    body_text = admin_csv_res.content.decode("utf-8")
    assert "csv-admin@example.com" not in body_text
    assert "csv-agent@example.com" not in body_text
    assert "password_hash" not in body_text

    rows = list(csv.DictReader(io.StringIO(body_text)))
    assert len(rows) == 1
    row = rows[0]
    assert row["category"] == "Billing"
    # Formula injection protected with leading single quote
    assert row["ticket_preview"].startswith("'=")
    assert row["assigned_agent_name"].startswith("'=")
    # Commas, quotes, and whitespace preserved via CSV escaping
    assert '"quoted"' in row["ticket_preview"]

    # Agent CSV export strictly scoped to Agent's assigned ticket only, formula-safe
    agent_csv_res = agent_client.get(f"/api/v1/agent/reports/tickets.csv?{qs}")
    assert agent_csv_res.status_code == 200
    agent_rows = list(csv.DictReader(io.StringIO(agent_csv_res.content.decode("utf-8"))))
    assert len(agent_rows) == 1
    assert agent_rows[0]["assigned_agent_id"] == agent_id

    # Leading whitespace + @ trigger also escaped on second ticket
    tech_csv = admin_client.get(f"/api/v1/admin/reports/tickets.csv?{qs}&category=technical_issue")
    tech_rows = list(csv.DictReader(io.StringIO(tech_csv.content.decode("utf-8"))))
    assert len(tech_rows) == 1
    assert tech_rows[0]["ticket_preview"].startswith("'")

    # Admin distributions, agents, and sla CSVs match API dataset
    dist_csv = admin_client.get(f"/api/v1/admin/reports/distributions.csv?{qs}")
    assert dist_csv.status_code == 200
    dist_rows = list(csv.DictReader(io.StringIO(dist_csv.content.decode("utf-8"))))
    assert any(r["dimension"] == "category" and r["key"] == "billing" and r["ticket_count"] == "1" for r in dist_rows)

    agents_csv = admin_client.get(f"/api/v1/admin/reports/agents.csv?{qs}")
    assert agents_csv.status_code == 200
    assert "csv-agent@example.com" not in agents_csv.text
    agent_csv_rows = list(csv.DictReader(io.StringIO(agents_csv.text)))
    assert len(agent_csv_rows) == 1
    assert agent_csv_rows[0]["agent_name"].startswith("'=")

    sla_csv = admin_client.get(f"/api/v1/admin/reports/sla.csv?{qs}")
    assert sla_csv.status_code == 200
    sla_rows = list(csv.DictReader(io.StringIO(sla_csv.text)))
    assert sla_rows[0]["scope"] == "overall"
    assert sla_rows[0]["total_tickets"] == "2"


def test_analytics_validation_errors_and_synthetic_volume():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Val Admin",
        email="val-admin@example.com",
    )
    admin_id = admin_login["user"]["id"]

    # Invalid date combinations & parameters
    assert (
        admin_client.get(
            "/api/v1/admin/analytics/overview?start_date=2026-12-10&end_date=2026-12-01"
        ).status_code
        == 422
    )
    assert (
        admin_client.get(
            "/api/v1/admin/analytics/overview?start_date=2026-12-01"
        ).status_code
        == 422
    )
    assert (
        admin_client.get(
            "/api/v1/admin/analytics/overview?start_date=2024-01-01&end_date=2026-12-01"
        ).status_code
        == 422
    )
    assert (
        admin_client.get(
            "/api/v1/admin/analytics/ticket-trends?group_by=hourly"
        ).status_code
        == 422
    )
    assert (
        admin_client.get(
            "/api/v1/admin/analytics/overview?category=invalid_cat"
        ).status_code
        == 422
    )

    # Synthetic 150-ticket batch across 15 days
    base_dt = datetime(2026, 11, 20, 9, 0, 0, tzinfo=timezone.utc)
    topics = ["billing", "technical_issue", "account_access", "order_delivery", "cancellation", "other"]
    urgencies = ["critical", "high", "medium", "low"]
    with session_factory() as db:
        for i in range(150):
            created = base_dt + timedelta(days=i % 15, minutes=i)
            resolved = created + timedelta(minutes=60) if i % 3 == 0 else None
            t = _seed_ticket(
                db,
                owner_id=admin_id,
                topic=topics[i % len(topics)],
                urgency=urgencies[i % len(urgencies)],
                status="resolved" if resolved else "open",
                created_at=created,
                first_response_due_at=created + timedelta(minutes=60),
                resolution_due_at=created + timedelta(minutes=480),
                first_responded_at=created + timedelta(minutes=15),
                first_responded_by_id=admin_id,
                resolved_at=resolved,
                ticket_text=f"Synthetic batch ticket #{i}",
            )
            if resolved:
                db.add(
                    TicketStatusHistory(
                        ticket_id=t.id,
                        old_status="open",
                        new_status="resolved",
                        changed_by_id=admin_id,
                        created_at=resolved,
                    )
                )
        db.commit()

    ov = admin_client.get(
        "/api/v1/admin/analytics/overview?start_date=2026-11-20&end_date=2026-12-05"
    )
    assert ov.status_code == 200
    assert ov.json()["tickets_created"] == 150
    assert ov.json()["tickets_resolved"] == 50
    assert ov.json()["currently_open"] == 100
