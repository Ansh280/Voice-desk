import pytest
from fastapi.testclient import TestClient

from app.groq import Groq
from app.main import create_app


def start():
    return TestClient(create_app("sqlite://", Groq(None)))


@pytest.fixture
def locked(monkeypatch):
    monkeypatch.setenv("APP_USERNAME", "guest")
    monkeypatch.setenv("APP_PASSWORD", "corréct horse")
    with start() as client:
        yield client


@pytest.mark.parametrize(
    "path", ["/", "/docs", "/openapi.json", "/api/tickets", "/api/health/details", "/api/health/"]
)
def test_everything_needs_the_password(locked, path):
    response = locked.get(path, follow_redirects=False)
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic")


def test_changes_need_the_password(locked):
    assert locked.post("/api/tickets", json={"title": "x"}).status_code == 401
    assert locked.get("/api/tickets", auth=("guest", "corréct horse")).json() == []


def test_short_health_check_stays_open(locked):
    assert locked.get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    "header",
    ["", "Basic", "Basic !!!", "Bearer abc", "Basic Z3Vlc3Q6", "Basic " + "A" * 5000],
)
def test_bad_sign_ins_are_refused(locked, header):
    assert locked.get("/api/tickets", headers={"Authorization": header}).status_code == 401


def test_wrong_name_or_password_is_refused(locked):
    assert locked.get("/api/tickets", auth=("guest", "wrong")).status_code == 401
    assert locked.get("/api/tickets", auth=("admin", "corréct horse")).status_code == 401


@pytest.mark.parametrize("password", [None, "", "  ", "short"])
def test_online_version_refuses_to_start_without_a_good_password(monkeypatch, password):
    monkeypatch.setenv("REQUIRE_PASSWORD", "1")
    if password is not None:
        monkeypatch.setenv("APP_PASSWORD", password)
    with pytest.raises(SystemExit, match="APP_PASSWORD"):
        start()


def test_no_password_is_needed_on_your_own_computer(client):
    assert client.get("/api/tickets").status_code == 200


def test_samples_are_added_once_and_only_when_asked(client, monkeypatch, tmp_path):
    assert client.get("/api/tickets").json() == []
    monkeypatch.setenv("SAMPLE_TICKETS", "1")
    database = f"sqlite:///{(tmp_path / 'demo.db').as_posix()}"
    for _ in range(2):
        app = create_app(database, Groq(None))
        with TestClient(app) as demo:
            tickets = demo.get("/api/tickets").json()
        app.state.engine.dispose()
    assert len(tickets) == 4
    assert tickets[0]["title"] == "Payment failed at checkout"


def test_health_page_shows_the_version(monkeypatch):
    monkeypatch.setenv("RENDER_GIT_COMMIT", "abcdef1234567890")
    with start() as client:
        assert client.get("/api/health/details").json()["version"] == "abcdef1"
