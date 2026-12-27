import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import rules
from app.groq import Groq
from app.main import create_app


def add(client, title="Payment failed", **fields):
    return client.post("/api/tickets", json={"title": title, **fields}).json()["id"]


def tickets(client):
    return client.get("/api/tickets").json()


def understand(client, text):
    response = client.post("/api/voice/understand", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def say(client, text):
    """Understands a command and confirms it, like a person pressing Confirm."""
    proposal = understand(client, text)
    assert proposal["command"], proposal["problem"]
    return client.post("/api/voice/confirm", json=proposal["command"])


def with_groq(reply):
    """An app whose Groq is a fake that runs `reply` instead of using the internet."""
    groq = Groq("test-key", httpx.MockTransport(reply))
    return TestClient(create_app("sqlite://", groq))


def model_says(**answer):
    blank = dict.fromkeys(["ticket_id", "ticket_words", "title", "priority", "assignee"])
    content = json.dumps(blank | answer)
    return lambda request: httpx.Response(
        200, json={"choices": [{"message": {"content": content}}]}
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Create a high priority ticket for the failed payment and assign it to Riya.",
            {"action": "create", "title": "Failed payment", "priority": "high", "assignee": "Riya"},
        ),
        ("Open a new ticket about search and filters", {"action": "create", "title": "Search and filters", "assignee": ""}),
        ("create a ticket with low priority for a typo", {"action": "create", "title": "Typo", "priority": "low", "assignee": ""}),
        ("Please assign ticket number 5 to Riya Sen", {"action": "assign", "ticket_id": 5, "assignee": "Riya Sen"}),
        ("Unassign ticket five", {"action": "assign", "ticket_id": 5, "assignee": ""}),
        ("Set ticket 12 to high priority", {"action": "set_priority", "ticket_id": 12, "priority": "high"}),
        ("change the priority of #12 to low", {"action": "set_priority", "ticket_id": 12, "priority": "low"}),
        ("Can you close ticket #7, please?", {"action": "close", "ticket_id": 7}),
        ("close the login page ticket", {"action": "close", "ticket_words": "login page"}),
        ("Re-open ticket 3", {"action": "reopen", "ticket_id": 3}),
    ],
)
def test_rules_understand_clear_commands(text, expected):
    assert rules.parse(text).model_dump(exclude_none=True, mode="json") == expected


@pytest.mark.parametrize(
    "text",
    [
        "Don't close ticket 5",
        "Close ticket 5 tomorrow",
        "Close ticket 5 and ticket 6",
        "Assign ticket 5 to Riya and close it",
        "Create a ticket for the refund and close ticket 4",
        "Create a ticket for the refund and assign it to Riya and Sam",
        "Open ticket 5",
        "Assign it to Riya",
        "Thank you",
        "",
    ],
)
def test_rules_do_not_guess(text):
    assert rules.parse(text) is None


def test_nothing_changes_until_confirm(client):
    add(client)
    before = tickets(client)
    for text in ["Create a ticket for the refund", "Close ticket 1", "Assign ticket 1 to Riya"]:
        assert understand(client, text)["command"]
    assert tickets(client) == before


def test_every_command_from_words_to_change(client):
    created = say(client, "Create a high priority ticket for the refund and assign it to Riya").json()
    assert (created["title"], created["priority"], created["assignee"]) == ("Refund", "high", "Riya")
    assert say(client, "Assign ticket 1 to Sam").json()["assignee"] == "Sam"
    assert say(client, "Unassign ticket 1").json()["assignee"] == ""
    assert say(client, "Make ticket 1 low priority").json()["priority"] == "low"
    assert say(client, "Close the refund ticket").json()["status"] == "closed"
    assert say(client, "Reopen the refund ticket").json()["status"] == "open"


def test_summary_says_what_will_change(client):
    add(client, assignee="Sam")
    summary = understand(client, "Assign ticket 1 to Riya")["summary"]
    assert summary == "Assign ticket #1 “Payment failed” to Riya instead of Sam"


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("Close ticket 99", "no ticket #99"),
        ("Close ticket 999999999", "no ticket"),
        ("Close the login ticket", "2 tickets match"),
        ("Close the printer ticket", "No open ticket"),
        ("Reopen ticket 1", "isn't closed"),
        ("Close ticket 3", "already closed"),
        ("Assign ticket 3 to Riya", "Reopen it"),
        ("Set ticket 1 to medium priority", "already medium"),
        ("Unassign ticket 1", "already unassigned"),
        (f"Create a ticket for {'x' * 130}", "too long"),
        ("What's the weather", "didn't understand"),
    ],
)
def test_problems_are_explained(client, text, problem):
    add(client, "Login slow")
    add(client, "Login broken")
    client.patch(f"/api/tickets/{add(client, 'Old')}", json={"status": "closed"})
    proposal = understand(client, text)
    assert proposal["command"] is None
    assert problem in proposal["problem"]


def test_confirm_checks_again_if_the_ticket_changed(client):
    ticket_id = add(client)
    command = understand(client, "Assign ticket 1 to Riya")["command"]
    client.patch(f"/api/tickets/{ticket_id}", json={"status": "closed"})
    response = client.post("/api/voice/confirm", json=command)
    assert response.status_code == 409
    assert tickets(client)[0]["assignee"] == ""


@pytest.mark.parametrize(
    "command",
    [
        {"action": "create"},
        {"action": "create", "title": "   "},
        {"action": "close"},
        {"action": "assign", "ticket_id": 1},
        {"action": "set_priority", "ticket_id": 1},
        {"action": "delete", "ticket_id": 1},
        {"action": "close", "ticket_id": 10**30},
    ],
)
def test_confirm_rejects_incomplete_commands(client, command):
    add(client)
    before = tickets(client)
    assert client.post("/api/voice/confirm", json=command).status_code in (409, 422)
    assert tickets(client) == before


def test_clear_commands_never_use_the_language_model():
    def fail(request):
        raise AssertionError("Groq was called")

    with with_groq(fail) as client:
        add(client)
        assert understand(client, "Close ticket 1")["command"]


def test_other_phrasings_use_the_language_model():
    with with_groq(model_says(action="close", ticket_id=1)) as client:
        add(client)
        proposal = understand(client, "That thing with the card machine can go away")
        assert proposal["understood_by"] == "groq"
        assert proposal["summary"] == "Close ticket #1 “Payment failed”"
        assert tickets(client)[0]["status"] == "open"


def test_language_model_is_sent_only_the_sentence():
    sent = []

    def reply(request):
        sent.append(json.loads(request.content))
        return model_says(action="unknown")(request)

    with with_groq(reply) as client:
        add(client, "Private customer name")
        assert "didn't understand" in understand(client, "Hmm, sort it out")["problem"]
    assert sent[0]["messages"][-1]["content"] == "Hmm, sort it out"
    assert "Private customer name" not in json.dumps(sent)


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (lambda request: httpx.Response(401), "API key"),
        (lambda request: httpx.Response(429), "limit"),
        (lambda request: httpx.Response(500), "error"),
        (lambda request: httpx.Response(200, json={"choices": []}), "couldn't be read"),
        (model_says(action="delete_all"), "couldn't be read"),
        (model_says(action="close", ticket_id=10**30), "couldn't be read"),
    ],
)
def test_groq_failures_are_explained(reply, message):
    with with_groq(reply) as client:
        response = client.post("/api/voice/understand", json={"text": "Sort it out"})
        assert response.status_code == 503
        assert message in response.json()["detail"]


def heard(*parts):
    segments = [
        {"text": text, "no_speech_prob": silence, "avg_logprob": sureness}
        for text, silence, sureness in parts
    ]
    text = "".join(part["text"] for part in segments)
    return httpx.Response(200, json={"text": text, "segments": segments})


@pytest.mark.parametrize(
    ("parts", "text"),
    [
        ([(" Assign ticket 12.", 0.85, -0.6)], ""),  # silence that Whisper filled in
        ([(" Close ticket 12.", 0.1, -1.6)], ""),  # a guess
        ([(" Close ticket 1.", 0.05, -0.3), (" Thank you.", 0.9, -0.8)], "Close ticket 1."),
        ([], ""),
    ],
)
def test_unclear_speech_is_not_turned_into_a_command(parts, text):
    with with_groq(lambda request: heard(*parts)) as client:
        response = client.post(
            "/api/voice/transcribe", content=b"audio", headers={"content-type": "audio/webm"}
        )
        assert response.json() == {"text": text}


def test_unreadable_transcription_is_explained():
    with with_groq(lambda request: httpx.Response(200, json={"text": "hi"})) as client:
        response = client.post(
            "/api/voice/transcribe", content=b"audio", headers={"content-type": "audio/webm"}
        )
        assert response.status_code == 503


def test_transcribe_sends_the_audio_and_returns_text():
    def reply(request):
        assert request.url.path.endswith("/audio/transcriptions")
        assert request.headers["authorization"] == "Bearer test-key"
        assert b"fake audio" in request.content and b"whisper" in request.content
        assert b'name="prompt"' not in request.content  # Whisper repeats it on quiet recordings
        return heard((" Close ticket", 0.01, -0.1), (" 1. ", 0.02, -0.4))

    with with_groq(reply) as client:
        assert client.get("/api/voice/status").json() == {"speech": True}
        response = client.post(
            "/api/voice/transcribe",
            content=b"fake audio",
            headers={"content-type": "audio/webm;codecs=opus"},
        )
        assert response.json() == {"text": "Close ticket 1."}


@pytest.mark.parametrize(
    ("audio", "content_type", "status"),
    [
        (b"hi", "text/plain", 415),
        (b"", "audio/webm", 400),
        (b"x" * 5_000_001, "audio/webm", 413),
        (b"hi", "audio/webm", 503),  # no key is set in this fixture
    ],
)
def test_bad_recordings_are_rejected(client, audio, content_type, status):
    assert client.get("/api/voice/status").json() == {"speech": False}
    response = client.post(
        "/api/voice/transcribe", content=audio, headers={"content-type": content_type}
    )
    assert response.status_code == status
