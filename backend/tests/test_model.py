import csv
from pathlib import Path

import pytest

from app import details, rules
from app.voice import model

PRACTICE = Path(__file__).resolve().parents[2] / "model" / "practice_commands.csv"


def read(text):
    label, confidence = model.predict(text)
    return details.find(label, text) if confidence >= model.min_confidence else None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("We are done with ticket 8", {"action": "close", "ticket_id": 8}),
        ("Take Sam off ticket 4", {"action": "assign", "ticket_id": 4, "assignee": ""}),
        ("Riya should take ticket 5", {"action": "assign", "ticket_id": 5, "assignee": "Riya"}),
        ("Ticket 8 is urgent now", {"action": "set_priority", "ticket_id": 8, "priority": "high"}),
        ("Mark the login page ticket as done", {"action": "close", "ticket_words": "login page"}),
        ("Open ticket seven again", {"action": "reopen", "ticket_id": 7}),
        ("Ticket 8 is not fixed", {"action": "reopen", "ticket_id": 8}),
    ],
)
def test_model_understands_looser_phrasings(text, expected):
    assert rules.parse(text) is None, "The rules handle this, so it doesn't test the model"
    assert read(text).model_dump(exclude_none=True, mode="json") == expected


@pytest.mark.parametrize(
    "text",
    [
        "Do not close ticket 8",
        "Should I close ticket 8?",
        "Close ticket 8 when Riya replies",
        "Close ticket 8 and ticket 9",
        "Close ticket 8 and the login ticket",
        "Make ticket 8 high and give it to Riya",
        "Someone should take ticket 8",
        "Delete ticket 8",
        "",
        "???",
        "12345",
    ],
)
def test_model_does_not_act_on_unclear_sentences(text):
    assert read(text) is None


def test_practice_commands_stay_good():
    """Fails if a change makes the model act wrongly, or stop acting on most commands."""
    right, wrong = 0, []
    with open(PRACTICE, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        intent = rules.parse(row["text"]) or read(row["text"])
        if intent is None:
            continue
        action = "unassign" if intent.assignee == "" else intent.action
        same_ticket = str(intent.ticket_id or "") == row["ticket_id"]
        if action == row["label"] and same_ticket:
            right += 1
        else:
            wrong.append(row["text"])
    assert wrong == []
    assert right >= 45


def test_app_uses_the_model_before_groq(client):
    client.post("/api/tickets", json={"title": "Payment failed"})
    answer = client.post("/api/voice/understand", json={"text": "We are done with ticket 1"}).json()
    assert answer["understood_by"] == "model"
    assert answer["summary"] == "Close ticket #1 “Payment failed”"


def test_app_gives_a_useful_hint(client):
    text = "Please log a new issue about the broken printer"
    answer = client.post("/api/voice/understand", json={"text": text}).json()
    assert answer["command"] is None
    assert "create a ticket for" in answer["problem"]


def test_me_is_not_a_name():
    assert rules.parse("Assign ticket 5 to me") is None
