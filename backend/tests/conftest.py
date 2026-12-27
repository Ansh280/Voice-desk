import pytest
from fastapi.testclient import TestClient

from app.groq import Groq
from app.main import create_app


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    monkeypatch.setenv("LOG_FILE", "")
    for name in ("APP_PASSWORD", "APP_USERNAME", "REQUIRE_PASSWORD", "SAMPLE_TICKETS"):
        monkeypatch.setenv(name, "")  # so a real .env file can't change the tests


@pytest.fixture
def client():
    # No key is passed, so the tests can never call the real Groq.
    with TestClient(create_app("sqlite://", Groq(None))) as test_client:
        yield test_client
