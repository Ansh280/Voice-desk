import time

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import monitor, service
from app.groq import Groq
from app.main import create_app


def details(client):
    response = client.get("/api/health/details")
    assert response.status_code == 200, response.text
    return response.json()


def break_list(monkeypatch, error=ValueError("secret ticket text")):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(service, "list_tickets", fail)


def test_healthy_app_has_no_problems(client):
    client.get("/api/tickets")
    page = details(client)
    assert (page["database"], page["groq"], page["open_problems"]) == (True, False, 0)
    assert page["speeds"][0]["route"] == "/api/tickets"


def test_a_bug_gives_a_code_and_is_recorded_once(client, monkeypatch, caplog):
    monitor.log.propagate = True  # lets caplog see it
    break_list(monkeypatch)
    first, second = client.get("/api/tickets?search=private"), client.get("/api/tickets")
    assert first.status_code == 500
    code = first.headers["x-request-id"]
    assert code in first.json()["detail"] and code in caplog.text
    assert "secret ticket text" not in first.text

    page = details(client)
    [problem] = page["problems"]
    assert (problem["kind"], problem["summary"], problem["count"]) == ("error", "ValueError", 2)
    assert problem["last_code"] == second.headers["x-request-id"]
    assert problem["place"].startswith("main.py, line ")
    assert "private" not in str(page) and "secret" not in str(page)
    assert page["speeds"][0]["failed"] == 2


def test_different_bugs_are_kept_apart(client, monkeypatch):
    break_list(monkeypatch, ValueError())
    client.get("/api/tickets")
    break_list(monkeypatch, KeyError())
    client.get("/api/tickets")
    assert details(client)["open_problems"] == 2


def test_note_fix_and_come_back(client, monkeypatch):
    break_list(monkeypatch)
    client.get("/api/tickets")
    url = f"/api/health/problems/{details(client)['problems'][0]['id']}"

    fixed = client.patch(url, json={"note": " Bad filter ", "fixed": True}).json()
    assert (fixed["note"], fixed["fixed"]) == ("Bad filter", True)
    assert details(client)["open_problems"] == 0

    client.get("/api/tickets")
    [problem] = details(client)["problems"]
    assert (problem["fixed"], problem["came_back"], problem["note"]) == (False, True, "Bad filter")


def test_problem_update_rejects_bad_input(client):
    assert client.patch("/api/health/problems/9", json={"fixed": True}).status_code == 404
    assert client.patch("/api/health/problems/9", json={"note": None}).status_code == 422


def test_mistakes_by_people_are_not_problems(client):
    client.get("/api/tickets/999")
    client.post("/api/tickets", json={})
    client.get("/api/nothing-here")
    page = details(client)
    assert page["problems"] == []
    assert all(speed["failed"] == 0 for speed in page["speeds"])
    routes = {speed["route"] for speed in page["speeds"]}
    assert "/api/tickets/{ticket_id}" in routes
    assert not any("999" in route or "nothing-here" in route for route in routes)


def test_slow_requests_are_recorded(client, monkeypatch):
    monkeypatch.setattr(monitor, "SLOW_MS", 20)
    monkeypatch.setattr(service, "list_tickets", lambda *args: time.sleep(0.05) or [])
    client.get("/api/tickets")
    client.get("/api/tickets")
    [problem] = details(client)["problems"]
    assert (problem["kind"], problem["count"]) == ("slow", 2)
    assert problem["place"].endswith(" ms")


def test_groq_failures_are_recorded():
    groq = Groq("test-key", httpx.MockTransport(lambda request: httpx.Response(429)))
    with TestClient(create_app("sqlite://", groq)) as client:
        client.post("/api/voice/understand", json={"text": "Sort out my private thing"})
        page = details(client)
    [problem] = page["problems"]
    assert (problem["kind"], problem["route"]) == ("groq", "/api/voice/understand")
    assert "limit" in problem["summary"]
    assert "private" not in str(page)


def test_missing_key_is_not_a_problem(client):
    client.post("/api/voice/transcribe", content=b"x", headers={"content-type": "audio/webm"})
    assert details(client)["problems"] == []


def test_browser_errors_are_recorded_up_to_a_limit(client):
    for number in range(monitor.MAX_BROWSER_PROBLEMS + 5):
        body = {"summary": f"TypeError {number}", "place": "index.js:1"}
        assert client.post("/api/health/browser-errors", json=body).status_code == 204
    assert details(client)["open_problems"] == monitor.MAX_BROWSER_PROBLEMS
    assert client.post("/api/health/browser-errors", json={"summary": "x" * 201}).status_code == 422


@pytest.fixture
def broken_database(client, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("disk gone"))

    monkeypatch.setattr("sqlalchemy.orm.Session.execute", fail)
    monkeypatch.setattr("sqlalchemy.orm.Session.scalars", fail)
    monkeypatch.setattr("sqlalchemy.orm.Session.scalar", fail)


def test_broken_database_is_reported_without_crashing(client, broken_database):
    down = client.get("/api/health")
    assert (down.status_code, down.json()) == (503, {"status": "down"})
    assert details(client)["database"] is False
    failed = client.get("/api/tickets")
    assert failed.status_code == 500
    assert "error code" in failed.json()["detail"]


def test_log_file_is_written(tmp_path, monkeypatch):
    path = tmp_path / "logs" / "app.log"
    monkeypatch.setenv("LOG_FILE", str(path))
    with TestClient(create_app("sqlite://", Groq(None))) as client:
        break_list(monkeypatch)
        code = client.get("/api/tickets").headers["x-request-id"]
    written = path.read_text(encoding="utf-8")
    assert code in written and "Traceback" in written
    monitor.set_up_log("")
