from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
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
    detail_res = client.get(f"/api/v1/tickets/{res.json()['ticket_id']}")
    assert detail_res.status_code == 200, detail_res.text
    return detail_res.json()


def test_notification_recipient_scoping_ownership_and_read_workflows():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Notif Admin",
        email="notif-admin@example.com",
    )
    agent1_login = register_and_login(
        agent1_client,
        email_service=email_service,
        name="Agent One",
        email="notif-agent1@example.com",
    )
    agent2_login = register_and_login(
        agent2_client,
        email_service=email_service,
        name="Agent Two",
        email="notif-agent2@example.com",
    )

    # Unassigned ticket + ticket assigned only to Agent 1
    t_unassigned_detail = _create_ticket(
        admin_client,
        admin_login,
        "Duplicate payment on invoice #701.",
    )
    t_unassigned = t_unassigned_detail["ticket_id"]
    t_agent1_detail = _create_ticket(
        admin_client,
        admin_login,
        "Locked out urgently on invoice #702.",
    )
    t_agent1 = t_agent1_detail["ticket_id"]
    t0 = datetime.fromisoformat(
        t_agent1_detail["created_at"].replace("Z", "+00:00")
    ).astimezone(timezone.utc)

    assign_res = admin_client.post(
        f"/api/v1/admin/tickets/{t_agent1}/assign",
        json={"agent_id": agent1_login["user"]["id"]},
        headers=_headers(admin_login),
    )
    assert assign_res.status_code == 200, assign_res.text

    # Trigger breach notifications at t0 + 70m (first response breached for both)
    with session_factory() as db:
        evaluate_and_escalate_tickets(db, now=t0 + timedelta(minutes=70))

    # Admin receives notifications for both unassigned and assigned tickets
    admin_notifs = admin_client.get("/api/v1/notifications").json()
    assert admin_notifs["unread_count"] == 2
    assert {n["ticket_id"] for n in admin_notifs["items"]} == {t_unassigned, t_agent1}

    # Agent 1 receives ONLY notification for t_agent1
    agent1_notifs = agent1_client.get("/api/v1/notifications").json()
    assert agent1_notifs["unread_count"] == 1
    assert agent1_notifs["items"][0]["ticket_id"] == t_agent1
    agent1_notif_id = agent1_notifs["items"][0]["id"]

    # Agent 2 has NO tickets assigned -> receives zero notifications
    agent2_notifs = agent2_client.get("/api/v1/notifications").json()
    assert agent2_notifs["unread_count"] == 0
    assert agent2_notifs["items"] == []

    # Cross-user ownership: Agent 2 cannot mark Agent 1's notification as read -> 403
    forbidden_res = agent2_client.patch(
        f"/api/v1/notifications/{agent1_notif_id}/read",
        headers=_headers(agent2_login),
    )
    assert forbidden_res.status_code == 403

    # Unauthenticated request -> 401
    unauth_client = TestClient(app)
    assert unauth_client.get("/api/v1/notifications").status_code == 401

    # Agent 1 marks their own notification read -> unread_count becomes 0
    read_res = agent1_client.patch(
        f"/api/v1/notifications/{agent1_notif_id}/read",
        headers=_headers(agent1_login),
    )
    assert read_res.status_code == 200, read_res.text
    assert read_res.json()["notification"]["is_read"] is True
    assert agent1_client.get("/api/v1/notifications?unread_only=true").json()["items"] == []
    assert agent1_client.get("/api/v1/notifications").json()["unread_count"] == 0

    # Admin uses mark-all read
    mark_all_res = admin_client.patch(
        "/api/v1/notifications/read-all",
        headers=_headers(admin_login),
    )
    assert mark_all_res.status_code == 200
    assert mark_all_res.json()["updated_count"] == 2
    assert admin_client.get("/api/v1/notifications").json()["unread_count"] == 0
