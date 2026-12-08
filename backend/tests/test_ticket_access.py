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


def test_agent_ticket_isolation_and_admin_cross_ticket_oversight():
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
        name="Agent Alpha",
        email="alpha@example.com",
    )
    agent_b_login = register_and_login(
        agent_b_client,
        email_service=email_service,
        name="Agent Beta",
        email="beta@example.com",
    )

    triage_a = agent_a_client.post(
        "/api/v1/triage",
        json={"ticket_text": "Agent Alpha customer charged twice on invoice 1001."},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": agent_a_login["csrf_token"],
        },
    )
    assert triage_a.status_code == 200
    ticket_a_id = triage_a.json()["ticket_id"]

    triage_b = agent_b_client.post(
        "/api/v1/triage",
        json={"ticket_text": "Agent Beta customer locked out after MFA reset."},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": agent_b_login["csrf_token"],
        },
    )
    assert triage_b.status_code == 200
    ticket_b_id = triage_b.json()["ticket_id"]

    triage_admin = admin_client.post(
        "/api/v1/triage",
        json={"ticket_text": "Admin test ticket: shipping carrier delayed order."},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": admin_login["csrf_token"],
        },
    )
    assert triage_admin.status_code == 200
    ticket_admin_id = triage_admin.json()["ticket_id"]

    # Agent A's personal history lists only Agent A's ticket
    hist_a = agent_a_client.get("/api/v1/tickets")
    assert hist_a.status_code == 200
    assert [item["ticket_id"] for item in hist_a.json()["items"]] == [ticket_a_id]

    # Agent A cannot inspect Agent B's or Admin's ticket -> 403
    assert agent_a_client.get(f"/api/v1/tickets/{ticket_b_id}").status_code == 403
    assert agent_a_client.get(f"/api/v1/tickets/{ticket_admin_id}").status_code == 403

    # Agent A cannot access Admin all-tickets endpoint -> 403
    assert agent_a_client.get("/api/v1/admin/tickets").status_code == 403

    # Admin sees all 3 tickets on /api/v1/admin/tickets with owner metadata
    admin_tickets_res = admin_client.get("/api/v1/admin/tickets?page=1&page_size=10")
    assert admin_tickets_res.status_code == 200
    admin_tickets = admin_tickets_res.json()
    assert admin_tickets["total"] == 3
    ids = {item["ticket_id"] for item in admin_tickets["items"]}
    assert ids == {ticket_a_id, ticket_b_id, ticket_admin_id}
    by_id = {item["ticket_id"]: item for item in admin_tickets["items"]}
    assert by_id[ticket_a_id]["owner_email"] == "alpha@example.com"
    assert by_id[ticket_b_id]["owner_email"] == "beta@example.com"

    # Admin can inspect any ticket detail via /api/v1/tickets/{ticket_id}
    assert admin_client.get(f"/api/v1/tickets/{ticket_a_id}").status_code == 200
    assert admin_client.get(f"/api/v1/tickets/{ticket_b_id}").status_code == 200

    # Admin's personal /api/v1/tickets remains scoped to Admin's own triaged tickets
    admin_own_hist = admin_client.get("/api/v1/tickets")
    assert admin_own_hist.status_code == 200
    assert [item["ticket_id"] for item in admin_own_hist.json()["items"]] == [
        ticket_admin_id
    ]
