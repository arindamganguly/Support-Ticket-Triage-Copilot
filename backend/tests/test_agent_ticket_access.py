from fastapi.testclient import TestClient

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


def _make_shared_app():
    app = create_app()
    test_settings = make_test_settings()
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


def test_agent_queue_isolation_workload_and_forbidden_assignment():
    app, _, session_factory, email_service = _make_shared_app()
    anon_client = TestClient(app)
    admin_client = TestClient(app)
    agent_a_client = TestClient(app)
    agent_b_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Queue Supervisor",
        email="supervisor@example.com",
    )
    agent_a_login = register_and_login(
        agent_a_client,
        email_service=email_service,
        name="Agent A",
        email="agenta-queue@example.com",
    )
    agent_b_login = register_and_login(
        agent_b_client,
        email_service=email_service,
        name="Agent B",
        email="agentb-queue@example.com",
    )
    agent_a_id = agent_a_login["user"]["id"]
    agent_b_id = agent_b_login["user"]["id"]

    # Create 2 tickets (one critical/security, one billing)
    t1_res = agent_a_client.post(
        "/api/v1/triage",
        json={
            "ticket_text": "Security alert: unauthorized login detected on admin account."
        },
        headers=_headers(agent_a_login),
    )
    assert t1_res.status_code == 200
    t1_id = t1_res.json()["ticket_id"]

    t2_res = admin_client.post(
        "/api/v1/triage",
        json={"ticket_text": "Customer requests invoice copy for September."},
        headers=_headers(admin_login),
    )
    assert t2_res.status_code == 200
    t2_id = t2_res.json()["ticket_id"]

    # Unauthenticated access rejected with 401
    assert anon_client.get("/api/v1/agent/tickets").status_code == 401
    assert anon_client.get("/api/v1/agent/workload").status_code == 401
    assert anon_client.get("/api/v1/admin/agents/workload").status_code == 401
    assert (
        anon_client.post(
            f"/api/v1/admin/tickets/{t1_id}/assign",
            json={"agent_id": agent_a_id},
        ).status_code
        == 401
    )

    # Agent receives 403 on all Admin assignment and workload routes
    assert agent_a_client.get("/api/v1/admin/agents/workload").status_code == 403
    assert (
        agent_a_client.post(
            f"/api/v1/admin/tickets/{t1_id}/assign",
            json={"agent_id": agent_a_id},
            headers=_headers(agent_a_login),
        ).status_code
        == 403
    )
    assert (
        agent_a_client.post(
            f"/api/v1/admin/tickets/{t2_id}/reassign",
            json={"agent_id": agent_b_id},
            headers=_headers(agent_a_login),
        ).status_code
        == 403
    )

    # Admin assigns t1 -> Agent B (even though Agent A created t1!) and t2 -> Agent A
    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{t1_id}/assign",
            json={"agent_id": agent_b_id},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )
    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{t2_id}/assign",
            json={"agent_id": agent_a_id},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )

    # Agent A's assigned queue contains ONLY t2 (even if trying to pass ?assigned_to_id=agent_b_id)
    a_queue = agent_a_client.get(
        f"/api/v1/agent/tickets?assigned_to_id={agent_b_id}"
    )
    assert a_queue.status_code == 200
    assert [item["ticket_id"] for item in a_queue.json()["items"]] == [t2_id]

    # Agent B's assigned queue contains ONLY t1
    b_queue = agent_b_client.get("/api/v1/agent/tickets")
    assert b_queue.status_code == 200
    assert [item["ticket_id"] for item in b_queue.json()["items"]] == [t1_id]

    # Agent A can inspect t2 (assigned to Agent A), but NOT t1 (now assigned to Agent B)
    assert agent_a_client.get(f"/api/v1/tickets/{t2_id}").status_code == 200
    assert agent_a_client.get(f"/api/v1/tickets/{t1_id}").status_code == 403

    # Agent B CAN inspect t1 (assigned to Agent B), even though Admin or Agent A submitted it
    b_detail = agent_b_client.get(f"/api/v1/tickets/{t1_id}")
    assert b_detail.status_code == 200
    assert b_detail.json()["assigned_agent"]["id"] == agent_b_id

    # Agent workload endpoint reflects each Agent's own count accurately
    a_wl = agent_a_client.get("/api/v1/agent/workload").json()
    b_wl = agent_b_client.get("/api/v1/agent/workload").json()
    assert a_wl["active_ticket_count"] == 1
    assert b_wl["active_ticket_count"] == 1

    # Urgency filter on Agent queue works cleanly
    b_critical = agent_b_client.get("/api/v1/agent/tickets?urgency=critical")
    assert b_critical.status_code == 200
    assert len(b_critical.json()["items"]) == 1
    b_low = agent_b_client.get("/api/v1/agent/tickets?urgency=low")
    assert b_low.status_code == 200
    assert b_low.json()["items"] == []
