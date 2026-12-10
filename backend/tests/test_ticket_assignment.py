from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ticket import Ticket
from app.models.ticket_assignment_history import TicketAssignmentHistory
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


def _admin_headers(login_payload: dict) -> dict[str, str]:
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": login_payload["csrf_token"],
    }


def _create_ticket(client: TestClient, login_payload: dict, text: str) -> str:
    res = client.post(
        "/api/v1/triage",
        json={"ticket_text": text},
        headers=_admin_headers(login_payload),
    )
    assert res.status_code == 200, res.text
    return res.json()["ticket_id"]


def test_admin_assign_and_reassign_creates_atomic_history_and_filters():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Ops Admin",
        email="ops-assign@example.com",
    )
    agent1_login = register_and_login(
        agent1_client,
        email_service=email_service,
        name="Agent One",
        email="agent-one@example.com",
    )
    agent2_login = register_and_login(
        agent2_client,
        email_service=email_service,
        name="Agent Two",
        email="agent-two@example.com",
    )
    agent1_id = agent1_login["user"]["id"]
    agent2_id = agent2_login["user"]["id"]
    admin_id = admin_login["user"]["id"]

    ticket_id = _create_ticket(
        agent1_client,
        agent1_login,
        "Billing discrepancy on enterprise invoice #901.",
    )

    # Filter unassigned shows our newly created ticket
    unassigned_res = admin_client.get("/api/v1/admin/tickets?assignment=unassigned")
    assert unassigned_res.status_code == 200
    assert [t["ticket_id"] for t in unassigned_res.json()["items"]] == [ticket_id]
    assert unassigned_res.json()["items"][0]["assigned_agent"] is None

    # 1. Assign ticket to Agent One
    assign_res = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": agent1_id, "expected_assigned_to_id": None},
        headers=_admin_headers(admin_login),
    )
    assert assign_res.status_code == 200, assign_res.text
    assign_body = assign_res.json()
    assert assign_body["changed"] is True
    assert assign_body["assignment_history_id"] is not None
    assert assign_body["ticket"]["assigned_agent"]["id"] == agent1_id
    assert assign_body["ticket"]["assigned_at"] is not None

    # Check DB fields and exactly 1 history row
    with session_factory() as db:
        db_ticket = db.get(Ticket, ticket_id)
        assert db_ticket is not None
        assert db_ticket.assigned_to_id == agent1_id
        assert db_ticket.assigned_by_id == admin_id
        assert db_ticket.assigned_at is not None

        hist_rows = db.scalars(
            select(TicketAssignmentHistory).where(
                TicketAssignmentHistory.ticket_id == ticket_id
            )
        ).all()
        assert len(hist_rows) == 1
        assert hist_rows[0].from_agent_id is None
        assert hist_rows[0].to_agent_id == agent1_id
        assert hist_rows[0].changed_by_id == admin_id

    # Repeating identical assignment does NOT create duplicate history row
    repeat_res = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": agent1_id, "expected_assigned_to_id": agent1_id},
        headers=_admin_headers(admin_login),
    )
    assert repeat_res.status_code == 200
    assert repeat_res.json()["changed"] is False
    assert repeat_res.json()["assignment_history_id"] is None

    # Concurrent stale optimistic lock returns 409 Conflict
    stale_res = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": agent2_id, "expected_assigned_to_id": None},
        headers=_admin_headers(admin_login),
    )
    assert stale_res.status_code == 409

    # 2. Reassign open ticket to Agent Two
    reassign_res = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/reassign",
        json={"agent_id": agent2_id, "expected_assigned_to_id": agent1_id},
        headers=_admin_headers(admin_login),
    )
    assert reassign_res.status_code == 200
    assert reassign_res.json()["changed"] is True
    assert reassign_res.json()["ticket"]["assigned_agent"]["id"] == agent2_id

    # Assignment history endpoint records both transitions cleanly
    hist_res = admin_client.get(f"/api/v1/admin/tickets/{ticket_id}/assignments")
    assert hist_res.status_code == 200
    items = hist_res.json()["items"]
    assert len(items) == 2
    assert items[0]["from_agent"]["id"] == agent1_id
    assert items[0]["to_agent"]["id"] == agent2_id
    assert items[0]["changed_by"]["id"] == admin_id
    assert items[1]["from_agent"] is None
    assert items[1]["to_agent"]["id"] == agent1_id

    # Search and assigned filter work cleanly
    assigned_search = admin_client.get(
        f"/api/v1/admin/tickets?assignment=assigned&search={ticket_id[:8]}"
    )
    assert assigned_search.status_code == 200
    assert [t["ticket_id"] for t in assigned_search.json()["items"]] == [ticket_id]
    assert admin_client.get("/api/v1/admin/tickets?assignment=unassigned").json()["total"] == 0


def test_assignment_rejects_ineligible_targets_and_missing_tickets():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    disabled_client = TestClient(app)
    unverified_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Admin Chief",
        email="chief@example.com",
    )
    disabled_login = register_and_login(
        disabled_client,
        email_service=email_service,
        name="Disabled Agent",
        email="disabled-agent@example.com",
    )
    unverified_reg = unverified_client.post(
        "/api/v1/auth/register",
        json={
            "name": "Unverified Agent",
            "email": "unverified-agent@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert unverified_reg.status_code == 201

    admin_id = admin_login["user"]["id"]
    disabled_id = disabled_login["user"]["id"]
    unverified_id = unverified_reg.json()["user"]["id"]

    # Disable disabled_id via admin endpoint
    disable_res = admin_client.patch(
        f"/api/v1/admin/users/{disabled_id}/status",
        json={"is_active": False},
        headers=_admin_headers(admin_login),
    )
    assert disable_res.status_code == 200

    ticket_id = _create_ticket(
        admin_client,
        admin_login,
        "Account recovery request for suspended workspace.",
    )

    # Cannot assign to an Admin
    assign_admin = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": admin_id},
        headers=_admin_headers(admin_login),
    )
    assert assign_admin.status_code == 422

    # Cannot assign to disabled Agent
    assign_disabled = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": disabled_id},
        headers=_admin_headers(admin_login),
    )
    assert assign_disabled.status_code == 422

    # Cannot assign to unverified Agent
    assign_unverified = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": unverified_id},
        headers=_admin_headers(admin_login),
    )
    assert assign_unverified.status_code == 422

    # Nonexistent ticket -> 404
    missing_ticket = admin_client.post(
        "/api/v1/admin/tickets/nonexistent-ticket-id/assign",
        json={"agent_id": disabled_id},
        headers=_admin_headers(admin_login),
    )
    assert missing_ticket.status_code == 404

    # Nonexistent agent -> 404
    missing_agent = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": "nonexistent-agent-id"},
        headers=_admin_headers(admin_login),
    )
    assert missing_agent.status_code == 404


def test_workload_excludes_terminal_statuses_and_failed_tx_rolls_back():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Workload Admin",
        email="workload-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Queue Agent",
        email="queue-agent@example.com",
    )
    agent_id = agent_login["user"]["id"]

    t_open = _create_ticket(admin_client, admin_login, "Open ticket sample.")
    t_in_prog = _create_ticket(admin_client, admin_login, "In progress ticket sample.")
    t_pending = _create_ticket(admin_client, admin_login, "Pending ticket sample.")
    t_resolved = _create_ticket(admin_client, admin_login, "Resolved ticket sample.")
    t_closed = _create_ticket(admin_client, admin_login, "Closed ticket sample.")
    t_fail = _create_ticket(admin_client, admin_login, "Transaction failure test ticket.")

    for tid in (t_open, t_in_prog, t_pending, t_resolved, t_closed):
        res = admin_client.post(
            f"/api/v1/admin/tickets/{tid}/assign",
            json={"agent_id": agent_id},
            headers=_admin_headers(admin_login),
        )
        assert res.status_code == 200

    # Set distinct statuses directly in DB to verify terminal status exclusion
    with session_factory() as db:
        db.get(Ticket, t_in_prog).status = "in_progress"
        db.get(Ticket, t_pending).status = "waiting_for_customer"
        db.get(Ticket, t_resolved).status = "resolved"
        db.get(Ticket, t_closed).status = "closed"
        db.commit()

    # Check Admin workload endpoint (only open, in_progress, pending count toward active)
    wl_res = admin_client.get("/api/v1/admin/agents/workload")
    assert wl_res.status_code == 200
    wl_items = wl_res.json()["items"]
    assert len(wl_items) == 1
    assert wl_items[0]["agent_id"] == agent_id
    assert wl_items[0]["active_ticket_count"] == 3
    assert wl_items[0]["open_count"] == 1
    assert wl_items[0]["in_progress_count"] == 1
    assert wl_items[0]["waiting_for_customer_count"] == 1
    assert wl_items[0]["total_assigned_count"] == 5

    # Closed / resolved tickets cannot be reassigned
    closed_reassign = admin_client.post(
        f"/api/v1/admin/tickets/{t_closed}/assign",
        json={"agent_id": agent_id},
        headers=_admin_headers(admin_login),
    )
    assert closed_reassign.status_code == 409

    # Failed assignment commit rolls back atomically (no partial assignment or history)
    fail_client = TestClient(app, raise_server_exceptions=False)
    fail_client.cookies.update(admin_client.cookies)
    with patch(
        "sqlalchemy.orm.Session.flush",
        side_effect=RuntimeError("Simulated DB flush failure"),
    ):
        fail_res = fail_client.post(
            f"/api/v1/admin/tickets/{t_fail}/assign",
            json={"agent_id": agent_id},
            headers=_admin_headers(admin_login),
        )
        assert fail_res.status_code == 500
        assert "Traceback" not in fail_res.text

    with session_factory() as db:
        db_ticket = db.get(Ticket, t_fail)
        assert db_ticket is not None
        assert db_ticket.assigned_to_id is None
        hist_count = db.scalar(
            select(func.count())
            .select_from(TicketAssignmentHistory)
            .where(TicketAssignmentHistory.ticket_id == t_fail)
        )
        assert hist_count == 0
