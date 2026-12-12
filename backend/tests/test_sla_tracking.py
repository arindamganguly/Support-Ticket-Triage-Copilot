from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ticket_sla_event import TicketSLAEvent
from app.services.escalation_service import evaluate_and_escalate_tickets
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


def _parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _create_ticket(
    client: TestClient,
    login_payload: dict,
    text: str,
) -> dict:
    res = client.post(
        "/api/v1/triage",
        json={"ticket_text": text},
        headers=_headers(login_payload),
    )
    assert res.status_code == 200, res.text
    payload = res.json()
    detail_res = client.get(f"/api/v1/tickets/{payload['ticket_id']}")
    assert detail_res.status_code == 200, detail_res.text
    return detail_res.json()


def test_default_sla_policy_seeding_and_admin_update_applies_to_new_tickets_only():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="SLA Admin",
        email="sla-admin@example.com",
    )
    # Re-fetch csrf header from login for admin mutations
    admin_csrf = admin_client.cookies.get("sttc_csrf")
    admin_headers = {"Origin": "http://localhost:3000", "X-CSRF-Token": admin_csrf}

    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="SLA Agent",
        email="sla-agent@example.com",
    )

    # Agent cannot view or modify SLA policies
    assert agent_client.get("/api/v1/sla/policies").status_code == 403
    assert (
        agent_client.put(
            "/api/v1/sla/policies/high",
            json={
                "first_response_minutes": 30,
                "resolution_minutes": 240,
                "warning_threshold_percent": 20,
                "is_active": True,
            },
            headers=_headers(agent_login),
        ).status_code
        == 403
    )

    # Admin sees all 4 seeded defaults
    policies_res = admin_client.get("/api/v1/sla/policies")
    assert policies_res.status_code == 200
    items = {row["urgency"]: row for row in policies_res.json()["items"]}
    assert set(items.keys()) == {"critical", "high", "medium", "low"}
    assert items["critical"]["first_response_minutes"] == 15
    assert items["critical"]["resolution_minutes"] == 240
    assert items["high"]["first_response_minutes"] == 60
    assert items["high"]["resolution_minutes"] == 480
    assert items["medium"]["first_response_minutes"] == 240
    assert items["medium"]["resolution_minutes"] == 1440
    assert items["low"]["first_response_minutes"] == 480
    assert items["low"]["resolution_minutes"] == 4320

    # Create high urgency ticket before updating high policy
    existing_ticket = _create_ticket(
        admin_client,
        {"csrf_token": admin_csrf},
        "Customer reports duplicate charge on invoice #900.",
    )
    assert existing_ticket["urgency"] == "high"
    existing_id = existing_ticket["ticket_id"]
    existing_created = _parse_iso(existing_ticket["created_at"])

    existing_sla_before = admin_client.get(f"/api/v1/tickets/{existing_id}/sla").json()
    assert _parse_iso(existing_sla_before["first_response"]["due_at"]) == existing_created + timedelta(minutes=60)
    assert _parse_iso(existing_sla_before["resolution"]["due_at"]) == existing_created + timedelta(minutes=480)

    # Admin updates high urgency policy
    update_res = admin_client.put(
        "/api/v1/sla/policies/high",
        json={
            "first_response_minutes": 30,
            "resolution_minutes": 180,
            "warning_threshold_percent": 25,
            "is_active": True,
        },
        headers=admin_headers,
    )
    assert update_res.status_code == 200, update_res.text
    assert update_res.json()["first_response_minutes"] == 30

    # Invalid policy (first_response > resolution) returns 422
    bad_res = admin_client.put(
        "/api/v1/sla/policies/medium",
        json={
            "first_response_minutes": 300,
            "resolution_minutes": 200,
            "warning_threshold_percent": 20,
            "is_active": True,
        },
        headers=admin_headers,
    )
    assert bad_res.status_code == 422

    # Existing ticket retains its original snapshotted deadlines
    existing_sla_after = admin_client.get(f"/api/v1/tickets/{existing_id}/sla").json()
    assert _parse_iso(existing_sla_after["first_response"]["due_at"]) == existing_created + timedelta(minutes=60)
    assert _parse_iso(existing_sla_after["resolution"]["due_at"]) == existing_created + timedelta(minutes=480)

    # Newly created high urgency ticket inherits updated 30m / 180m deadlines
    new_ticket = _create_ticket(
        admin_client,
        {"csrf_token": admin_csrf},
        "Urgent duplicate payment on invoice #901.",
    )
    assert new_ticket["urgency"] == "high"
    new_created = _parse_iso(new_ticket["created_at"])
    new_sla = admin_client.get(f"/api/v1/tickets/{new_ticket['ticket_id']}/sla").json()
    assert _parse_iso(new_sla["first_response"]["due_at"]) == new_created + timedelta(minutes=30)
    assert _parse_iso(new_sla["resolution"]["due_at"]) == new_created + timedelta(minutes=180)
    assert new_sla["first_response"]["warning_threshold_percent"] == 25


def test_first_response_recording_idempotency_permissions_and_states():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="SLA Admin",
        email="resp-admin@example.com",
    )
    agent1_login = register_and_login(
        agent1_client,
        email_service=email_service,
        name="Agent One",
        email="resp-agent1@example.com",
    )
    agent2_login = register_and_login(
        agent2_client,
        email_service=email_service,
        name="Agent Two",
        email="resp-agent2@example.com",
    )

    # High urgency -> 60m first response window
    ticket_on_time = _create_ticket(
        admin_client,
        admin_login,
        "Customer locked out of account urgently.",
    )
    t_id_1 = ticket_on_time["ticket_id"]
    t0_1 = _parse_iso(ticket_on_time["created_at"])

    # Unassigned ticket: Agent cannot record first response (403)
    unassigned_res = agent1_client.post(
        f"/api/v1/tickets/{t_id_1}/first-response",
        headers=_headers(agent1_login),
    )
    assert unassigned_res.status_code == 403

    # Assign ticket to agent1
    assign_res = admin_client.post(
        f"/api/v1/admin/tickets/{t_id_1}/assign",
        json={"agent_id": agent1_login["user"]["id"]},
        headers=_headers(admin_login),
    )
    assert assign_res.status_code == 200, assign_res.text

    # Agent2 still gets 403 because ticket is not assigned to them
    assert (
        agent2_client.post(
            f"/api/v1/tickets/{t_id_1}/first-response",
            headers=_headers(agent2_login),
        ).status_code
        == 403
    )

    # Assigned Agent1 records first response before 60m due_at -> MET
    first_resp_time = t0_1 + timedelta(minutes=25)
    with patch("app.services.sla_service._utc_now", return_value=first_resp_time):
        first_res = agent1_client.post(
            f"/api/v1/tickets/{t_id_1}/first-response",
            headers=_headers(agent1_login),
        )
    assert first_res.status_code == 200, first_res.text
    first_body = first_res.json()
    assert first_body["recorded"] is True
    assert first_body["first_response_sla_state"] == "met"
    assert _parse_iso(first_body["first_responded_at"]) == first_resp_time

    # Second call is idempotent: keeps original timestamp, returns recorded=False
    with patch(
        "app.services.sla_service._utc_now",
        return_value=t0_1 + timedelta(minutes=90),
    ):
        repeat_res = admin_client.post(
            f"/api/v1/tickets/{t_id_1}/first-response",
            headers=_headers(admin_login),
        )
    assert repeat_res.status_code == 200
    repeat_body = repeat_res.json()
    assert repeat_body["recorded"] is False
    assert _parse_iso(repeat_body["first_responded_at"]) == first_resp_time
    assert repeat_body["first_response_sla_state"] == "met"

    # Second ticket: first response sent AFTER deadline -> recorded but BREACHED
    ticket_late = _create_ticket(
        admin_client,
        admin_login,
        "Card declined urgently while renewing plan.",
    )
    t_id_2 = ticket_late["ticket_id"]
    t0_2 = _parse_iso(ticket_late["created_at"])
    with patch(
        "app.services.sla_service._utc_now",
        return_value=t0_2 + timedelta(minutes=75),
    ):
        late_res = admin_client.post(
            f"/api/v1/tickets/{t_id_2}/first-response",
            headers=_headers(admin_login),
        )
    assert late_res.status_code == 200
    late_body = late_res.json()
    assert late_body["recorded"] is True
    assert late_body["first_response_sla_state"] == "breached"


def test_waiting_for_customer_does_not_pause_sla_and_reopen_retains_original_deadline():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Clock Admin",
        email="clock-admin@example.com",
    )

    # High urgency -> first_response 60m, resolution 480m
    ticket_data = _create_ticket(
        admin_client,
        admin_login,
        "Double charged on billing statement #555.",
    )
    ticket_id = ticket_data["ticket_id"]
    t0 = _parse_iso(ticket_data["created_at"])
    original_res_due = _parse_iso(ticket_data["resolution_due_at"])
    assert original_res_due == t0 + timedelta(minutes=480)

    # Transition open -> in_progress -> waiting_for_customer (requires customer-request note)
    assert (
        admin_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "in_progress", "expected_status": "open"},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )
    wait_res = admin_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={
            "new_status": "waiting_for_customer",
            "expected_status": "in_progress",
            "note": "Requested billing receipt from customer",
        },
        headers=_headers(admin_login),
    )
    assert wait_res.status_code == 200, wait_res.text

    # At t0 + 420m (within final 20% = 96m of 480m window),
    # waiting_for_customer does NOT pause SLA -> resolution is at_risk, first response breached
    with patch(
        "app.services.sla_service._utc_now",
        return_value=t0 + timedelta(minutes=420),
    ):
        sla_waiting = admin_client.get(f"/api/v1/tickets/{ticket_id}/sla").json()
    assert sla_waiting["first_response"]["state"] == "breached"
    assert sla_waiting["resolution"]["state"] == "at_risk"
    assert _parse_iso(sla_waiting["resolution"]["due_at"]) == original_res_due

    # Resolve ticket immediately (before original_res_due) -> stops resolution clock as MET
    resolve_res = admin_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={
            "new_status": "resolved",
            "expected_status": "waiting_for_customer",
            "note": "Refund issued",
        },
        headers=_headers(admin_login),
    )
    assert resolve_res.status_code == 200, resolve_res.text
    sla_resolved = admin_client.get(f"/api/v1/tickets/{ticket_id}/sla").json()
    assert sla_resolved["resolution"]["state"] == "met"
    assert sla_resolved["resolution"]["completed_at"] is not None

    # Even well past resolution_due_at, resolved ticket remains MET
    with patch(
        "app.services.sla_service._utc_now",
        return_value=t0 + timedelta(minutes=600),
    ):
        sla_still_resolved = admin_client.get(
            f"/api/v1/tickets/{ticket_id}/sla"
        ).json()
    assert sla_still_resolved["resolution"]["state"] == "met"

    # Reopen resolved ticket -> resolved_at cleared, original resolution_due_at retained,
    # old SLA_MET event preserved, and evaluating past original_res_due now shows breached
    reopen_res = admin_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={
            "new_status": "in_progress",
            "expected_status": "resolved",
            "note": "Customer reported regression",
        },
        headers=_headers(admin_login),
    )
    assert reopen_res.status_code == 200, reopen_res.text
    with patch(
        "app.services.sla_service._utc_now",
        return_value=t0 + timedelta(minutes=600),
    ):
        sla_reopened = admin_client.get(f"/api/v1/tickets/{ticket_id}/sla").json()
    assert sla_reopened["resolution"]["completed_at"] is None
    assert _parse_iso(sla_reopened["resolution"]["due_at"]) == original_res_due
    assert sla_reopened["resolution"]["state"] == "breached"
    event_types = [e["event_type"] for e in sla_reopened["events"]]
    assert "RESOLUTION_MET" in event_types
    assert "RESOLUTION_REOPENED" in event_types


def test_escalation_checker_dedupe_closed_skip_and_admin_summary():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Checker Admin",
        email="checker-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Checker Agent",
        email="checker-agent@example.com",
    )

    # Ticket 1: high urgency (60m FR / 480m Res), unassigned
    t_unassigned_detail = _create_ticket(
        admin_client,
        admin_login,
        "Duplicate payment urgent issue on account #1.",
    )
    t_unassigned = t_unassigned_detail["ticket_id"]
    t0 = _parse_iso(t_unassigned_detail["created_at"])

    # Ticket 2: assigned to Checker Agent
    t_assigned = _create_ticket(
        admin_client,
        admin_login,
        "Payment failed urgently on account #2.",
    )["ticket_id"]
    assign_res = admin_client.post(
        f"/api/v1/admin/tickets/{t_assigned}/assign",
        json={"agent_id": agent_login["user"]["id"]},
        headers=_headers(admin_login),
    )
    assert assign_res.status_code == 200, assign_res.text

    # Ticket 3: closed immediately (open -> closed is valid) -> checker must NOT escalate it
    t_closed = _create_ticket(
        admin_client,
        admin_login,
        "Locked out urgent account #3.",
    )["ticket_id"]
    close_res = admin_client.patch(
        f"/api/v1/tickets/{t_closed}/status",
        json={"new_status": "closed", "expected_status": "open"},
        headers=_headers(admin_login),
    )
    assert close_res.status_code == 200, close_res.text

    # At t0 + 50m (last 10m of 60m FR window = within 20% = AT_RISK for tickets 1 and 2)
    t_risk = t0 + timedelta(minutes=50)
    with session_factory() as db:
        summary_risk_1 = evaluate_and_escalate_tickets(db, now=t_risk)
        summary_risk_2 = evaluate_and_escalate_tickets(db, now=t_risk)

    # Only 2 non-closed tickets evaluated; each emits FIRST_RESPONSE_AT_RISK once
    assert summary_risk_1.evaluated_tickets == 2
    assert summary_risk_1.events_created == 2
    # Ticket 1 (unassigned) notifies admin (1); Ticket 2 (assigned) notifies admin + agent (2) -> total 3
    assert summary_risk_1.notifications_created == 3
    # Second run at the same stage creates zero duplicates
    assert summary_risk_2.events_created == 0
    assert summary_risk_2.notifications_created == 0

    # At t0 + 500m -> BOTH first response (60m) and resolution (480m) breached
    t_breach = t0 + timedelta(minutes=500)
    with session_factory() as db:
        summary_breach_1 = evaluate_and_escalate_tickets(db, now=t_breach)
        summary_breach_2 = evaluate_and_escalate_tickets(db, now=t_breach)

    # Events: FR_BREACHED x2 + RES_BREACHED x2 = 4 events
    assert summary_breach_1.events_created == 4
    assert summary_breach_1.notifications_created == 6
    assert summary_breach_2.events_created == 0
    assert summary_breach_2.notifications_created == 0

    # Closed ticket must have zero breach or at-risk events
    with session_factory() as db:
        closed_events = db.scalars(
            select(TicketSLAEvent).where(TicketSLAEvent.ticket_id == t_closed)
        ).all()
        assert closed_events == []
        total_events = db.scalar(select(func.count()).select_from(TicketSLAEvent))
        assert total_events == 6

    # Verify Admin SLA Summary API counts at t_breach:
    # 2 non-closed tickets breached both SLAs; 1 closed ticket closed within deadlines (meeting_both_slas=1)
    with patch("app.services.sla_service._utc_now", return_value=t_breach):
        summary_res = admin_client.get("/api/v1/admin/sla/summary")
    assert summary_res.status_code == 200
    summary_json = summary_res.json()
    assert summary_json["active_evaluated_tickets"] == 2
    assert summary_json["first_response_breaches"] == 2
    assert summary_json["resolution_breaches"] == 2
    assert summary_json["at_risk_tickets"] == 0
    assert summary_json["meeting_both_slas"] == 1
