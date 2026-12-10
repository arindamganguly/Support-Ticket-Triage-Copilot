from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ticket import Ticket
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


def _create_ticket(client: TestClient, login_payload: dict, text: str) -> str:
    res = client.post(
        "/api/v1/triage",
        json={"ticket_text": text},
        headers=_headers(login_payload),
    )
    assert res.status_code == 200, res.text
    return res.json()["ticket_id"]


def test_lifecycle_transitions_notes_and_chronological_history():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Lifecycle Admin",
        email="lifecycle-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Lifecycle Agent",
        email="lifecycle-agent@example.com",
    )
    agent_id = agent_login["user"]["id"]
    admin_id = admin_login["user"]["id"]

    ticket_id = _create_ticket(
        agent_client,
        agent_login,
        "Customer reported duplicate payment on invoice #400.",
    )

    # New ticket starts with initial OPEN history entry
    init_hist = admin_client.get(f"/api/v1/tickets/{ticket_id}/status-history")
    assert init_hist.status_code == 200
    assert init_hist.json()["current_status"] == "open"
    assert init_hist.json()["allowed_next_statuses"] == ["in_progress", "closed"]
    assert len(init_hist.json()["items"]) == 1
    assert init_hist.json()["items"][0]["old_status"] is None
    assert init_hist.json()["items"][0]["new_status"] == "open"

    # Assign ticket to agent so agent can drive workflow
    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{ticket_id}/assign",
            json={"agent_id": agent_id},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )

    # Same-status transition is rejected and creates no duplicate entry
    same_status = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "open"},
        headers=_headers(agent_login),
    )
    assert same_status.status_code == 422

    # Disallowed from OPEN -> RESOLVED directly
    bad_open_to_resolved = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "resolved"},
        headers=_headers(agent_login),
    )
    assert bad_open_to_resolved.status_code == 422

    # Disallowed from OPEN -> WAITING_FOR_CUSTOMER directly
    bad_open_to_wait = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "WAITING_FOR_CUSTOMER", "note": "Need receipt"},
        headers=_headers(agent_login),
    )
    assert bad_open_to_wait.status_code == 422

    # Allowed: OPEN -> IN_PROGRESS
    step1 = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "in_progress", "expected_status": "open"},
        headers=_headers(agent_login),
    )
    assert step1.status_code == 200
    assert step1.json()["status"] == "in_progress"

    # Stale expected_status returns 409 Conflict
    stale_patch = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "resolved", "expected_status": "open"},
        headers=_headers(agent_login),
    )
    assert stale_patch.status_code == 409

    # Waiting for customer requires non-empty note
    wait_missing_note = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "waiting_for_customer", "note": "   "},
        headers=_headers(agent_login),
    )
    assert wait_missing_note.status_code == 422

    # Allowed: IN_PROGRESS -> WAITING_FOR_CUSTOMER (uppercase accepted cleanly)
    step2 = agent_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={
            "new_status": "WAITING_FOR_CUSTOMER",
            "note": "Requested bank statement transaction ID.",
        },
        headers=_headers(agent_login),
    )
    assert step2.status_code == 200
    assert step2.json()["status"] == "waiting_for_customer"

    # Allowed: WAITING_FOR_CUSTOMER -> IN_PROGRESS -> RESOLVED -> IN_PROGRESS -> RESOLVED -> CLOSED
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "resolved", "note": "Duplicate charge refunded."},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    # Reopen from RESOLVED -> IN_PROGRESS works
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "in_progress", "note": "Confirming refund settled."},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "resolved"},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "closed"},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )

    # Disallowed from CLOSED -> IN_PROGRESS directly
    assert (
        admin_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "in_progress", "note": "Reopening"},
            headers=_headers(admin_login),
        ).status_code
        == 422
    )

    # CLOSED -> OPEN requires a non-empty reason
    reopen_no_reason = admin_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"new_status": "open", "note": "  "},
        headers=_headers(admin_login),
    )
    assert reopen_no_reason.status_code == 422

    # Admin reopens CLOSED -> OPEN with valid reason
    reopen_ok = admin_client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={
            "new_status": "open",
            "note": "Customer confirmed refund has not posted after 5 business days.",
        },
        headers=_headers(admin_login),
    )
    assert reopen_ok.status_code == 200
    assert reopen_ok.json()["status"] == "open"

    # Full timeline ordered chronologically
    timeline_res = admin_client.get(f"/api/v1/tickets/{ticket_id}/status-history")
    assert timeline_res.status_code == 200
    entries = timeline_res.json()["items"]
    assert len(entries) == 9  # initial + 8 transitions
    assert entries[-1]["old_status"] == "closed"
    assert entries[-1]["new_status"] == "open"
    assert entries[-1]["changed_by"]["id"] == admin_id
    assert "not posted" in entries[-1]["note"]


def test_lifecycle_permissions_unassigned_cross_agent_and_unauthenticated():
    app, _, session_factory, email_service = _make_shared_app()
    anon_client = TestClient(app)
    admin_client = TestClient(app)
    agent_a_client = TestClient(app)
    agent_b_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Perm Admin",
        email="perm-admin@example.com",
    )
    agent_a_login = register_and_login(
        agent_a_client,
        email_service=email_service,
        name="Agent A",
        email="agenta-life@example.com",
    )
    agent_b_login = register_and_login(
        agent_b_client,
        email_service=email_service,
        name="Agent B",
        email="agentb-life@example.com",
    )
    agent_b_id = agent_b_login["user"]["id"]

    # Unassigned ticket created by Agent A
    unassigned_tid = _create_ticket(
        agent_a_client,
        agent_a_login,
        "Unassigned ticket created by Agent A.",
    )
    # Assigned ticket belonging to Agent B
    assigned_b_tid = _create_ticket(
        admin_client,
        admin_login,
        "Ticket assigned to Agent B.",
    )
    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{assigned_b_tid}/assign",
            json={"agent_id": agent_b_id},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )

    # Unauthenticated -> 401
    assert anon_client.get("/api/v1/tickets/status-counts").status_code == 401
    assert (
        anon_client.get(f"/api/v1/tickets/{unassigned_tid}/status-history").status_code
        == 401
    )
    assert (
        anon_client.patch(
            f"/api/v1/tickets/{unassigned_tid}/status",
            json={"new_status": "in_progress"},
        ).status_code
        == 401
    )

    # Agent A CANNOT update an unassigned ticket (even one Agent A created!)
    unassigned_agent_patch = agent_a_client.patch(
        f"/api/v1/tickets/{unassigned_tid}/status",
        json={"new_status": "in_progress"},
        headers=_headers(agent_a_login),
    )
    assert unassigned_agent_patch.status_code == 403

    # Detail response for Agent A on unassigned ticket sets can_update_status = False
    unassigned_detail = agent_a_client.get(f"/api/v1/tickets/{unassigned_tid}").json()
    assert unassigned_detail["can_update_status"] is False

    # Agent A CANNOT update or view status history of Agent B's ticket
    assert (
        agent_a_client.patch(
            f"/api/v1/tickets/{assigned_b_tid}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_a_login),
        ).status_code
        == 403
    )
    assert (
        agent_a_client.get(
            f"/api/v1/tickets/{assigned_b_tid}/status-history"
        ).status_code
        == 403
    )

    # Admin CAN update any unassigned ticket directly
    admin_unassigned_patch = admin_client.patch(
        f"/api/v1/tickets/{unassigned_tid}/status",
        json={"new_status": "closed", "note": "Duplicate submission closed by Admin."},
        headers=_headers(admin_login),
    )
    assert admin_unassigned_patch.status_code == 200
    assert admin_unassigned_patch.json()["status"] == "closed"

    # Missing ticket -> 404
    assert (
        admin_client.patch(
            "/api/v1/tickets/does-not-exist/status",
            json={"new_status": "in_progress"},
            headers=_headers(admin_login),
        ).status_code
        == 404
    )
    assert admin_client.get("/api/v1/tickets/does-not-exist/status-history").status_code == 404


def test_scoped_status_counts_and_atomic_history_rollback():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_a_client = TestClient(app)
    agent_b_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Counts Admin",
        email="counts-admin@example.com",
    )
    agent_a_login = register_and_login(
        agent_a_client,
        email_service=email_service,
        name="Agent Counts A",
        email="agent-counts-a@example.com",
    )
    agent_b_login = register_and_login(
        agent_b_client,
        email_service=email_service,
        name="Agent Counts B",
        email="agent-counts-b@example.com",
    )
    agent_a_id = agent_a_login["user"]["id"]
    agent_b_id = agent_b_login["user"]["id"]

    t_unassigned = _create_ticket(agent_a_client, agent_a_login, "Unassigned ticket.")
    t_a_inprog = _create_ticket(admin_client, admin_login, "Assigned A in progress.")
    t_a_waiting = _create_ticket(admin_client, admin_login, "Assigned A waiting.")
    t_b_resolved = _create_ticket(admin_client, admin_login, "Assigned B resolved.")
    t_rollback = _create_ticket(admin_client, admin_login, "Rollback failure ticket.")

    for tid in (t_a_inprog, t_a_waiting, t_rollback):
        assert (
            admin_client.post(
                f"/api/v1/admin/tickets/{tid}/assign",
                json={"agent_id": agent_a_id},
                headers=_headers(admin_login),
            ).status_code
            == 200
        )
    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{t_b_resolved}/assign",
            json={"agent_id": agent_b_id},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )

    # Move statuses cleanly
    assert (
        agent_a_client.patch(
            f"/api/v1/tickets/{t_a_inprog}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_a_login),
        ).status_code
        == 200
    )
    assert (
        agent_a_client.patch(
            f"/api/v1/tickets/{t_a_waiting}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_a_login),
        ).status_code
        == 200
    )
    assert (
        agent_a_client.patch(
            f"/api/v1/tickets/{t_a_waiting}/status",
            json={"new_status": "waiting_for_customer", "note": "Need order ID."},
            headers=_headers(agent_a_login),
        ).status_code
        == 200
    )
    assert (
        agent_b_client.patch(
            f"/api/v1/tickets/{t_b_resolved}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_b_login),
        ).status_code
        == 200
    )
    assert (
        agent_b_client.patch(
            f"/api/v1/tickets/{t_b_resolved}/status",
            json={"new_status": "resolved"},
            headers=_headers(agent_b_login),
        ).status_code
        == 200
    )

    # Admin sees all 5 tickets (2 open: t_unassigned + t_rollback; 1 in_progress; 1 waiting; 1 resolved)
    admin_counts = admin_client.get("/api/v1/tickets/status-counts").json()
    assert admin_counts == {
        "open": 2,
        "in_progress": 1,
        "waiting_for_customer": 1,
        "resolved": 1,
        "closed": 0,
        "total": 5,
        "scope": "all",
    }

    # Agent A sees ONLY tickets assigned to Agent A (ignores t_unassigned and t_b_resolved!)
    agent_a_counts = agent_a_client.get("/api/v1/tickets/status-counts").json()
    assert agent_a_counts == {
        "open": 1,
        "in_progress": 1,
        "waiting_for_customer": 1,
        "resolved": 0,
        "closed": 0,
        "total": 3,
        "scope": "assigned",
    }

    # Atomic rollback: if history flush fails, ticket status remains 'open' and no partial history is saved
    fail_client = TestClient(app, raise_server_exceptions=False)
    fail_client.cookies.update(agent_a_client.cookies)
    with patch(
        "sqlalchemy.orm.Session.flush",
        side_effect=RuntimeError("Simulated history insert failure"),
    ):
        fail_res = fail_client.patch(
            f"/api/v1/tickets/{t_rollback}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_a_login),
        )
        assert fail_res.status_code == 500
        assert "Traceback" not in fail_res.text

    with session_factory() as db:
        db_ticket = db.get(Ticket, t_rollback)
        assert db_ticket is not None
        assert db_ticket.status == "open"
        hist_count = db.scalar(
            select(func.count())
            .select_from(TicketStatusHistory)
            .where(TicketStatusHistory.ticket_id == t_rollback)
        )
        assert hist_count == 1  # only the initial creation entry remains
