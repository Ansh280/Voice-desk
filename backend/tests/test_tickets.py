import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app("sqlite://")) as test_client:
        yield test_client


def make(client, title="Payment failed", **fields):
    response = client.post("/api/tickets", json={"title": title, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def titles(client, **filters):
    response = client.get("/api/tickets", params=filters)
    assert response.status_code == 200, response.text
    return [ticket["title"] for ticket in response.json()]


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_new_ticket_gets_defaults_and_is_saved(client):
    ticket = make(client)
    assert (ticket["status"], ticket["priority"], ticket["assignee"]) == ("open", "medium", "")
    assert client.get(f"/api/tickets/{ticket['id']}").json() == ticket


def test_times_are_marked_as_utc(client):
    ticket_id = make(client)["id"]
    created_at = client.get(f"/api/tickets/{ticket_id}").json()["created_at"]
    assert created_at.endswith(("Z", "+00:00"))


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": "   "},
        {"title": "x" * 121},
        {"title": "ok", "priority": "urgent"},
        {"title": "ok", "asignee": "Riya"},
    ],
)
def test_bad_new_tickets_are_rejected(client, body):
    assert client.post("/api/tickets", json=body).status_code == 422
    assert titles(client) == []


def test_update_changes_only_the_fields_sent(client):
    ticket = make(client, description="Card declined")
    updated = client.patch(f"/api/tickets/{ticket['id']}", json={"assignee": " Riya "}).json()
    assert updated["assignee"] == "Riya"
    assert updated["description"] == "Card declined"
    assert updated["updated_at"] > ticket["updated_at"]


def test_null_is_rejected_but_empty_assignee_unassigns(client):
    url = f"/api/tickets/{make(client, assignee='Riya')['id']}"
    assert client.patch(url, json={"title": None}).status_code == 422
    assert client.patch(url, json={"assignee": ""}).json()["assignee"] == ""


def test_closed_ticket_is_locked_until_reopened(client):
    url = f"/api/tickets/{make(client)['id']}"
    assert client.patch(url, json={"status": "closed"}).status_code == 200

    blocked = client.patch(url, json={"priority": "high"})
    assert blocked.status_code == 409
    assert "Reopen" in blocked.json()["detail"]
    assert client.get(url).json()["priority"] == "medium"

    reopened = client.patch(url, json={"status": "open", "priority": "high"}).json()
    assert (reopened["status"], reopened["priority"]) == ("open", "high")


def test_filters_and_order(client):
    make(client, "Refund late", priority="high", assignee="Riya")
    make(client, "Login broken", assignee="Sam")
    make(client, "Refund 100% missing", priority="high")

    assert titles(client) == ["Refund 100% missing", "Login broken", "Refund late"]
    assert titles(client, search="refund", assignee="riya") == ["Refund late"]
    assert titles(client, search="%") == ["Refund 100% missing"]
    assert titles(client, priority="high", status="closed") == []


def test_unknown_ticket_is_404(client):
    assert client.get("/api/tickets/999").status_code == 404
    assert client.patch("/api/tickets/999", json={"title": "x"}).status_code == 404
