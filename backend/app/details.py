"""Finds the ticket, name and priority for an action chosen by our model.

It returns None whenever a sentence could mean something else, so another step can try.
"""

import re

from .commands import Action, Intent
from .models import Priority
from .rules import NUMBERS, SECOND_COMMAND, clean_name

# Sentences our model must not act on: negatives, conditions, delays and questions.
NOT_NOW = re.compile(
    r"\b(?:don't|dont|do not|never|cancel|if|when|once|until|unless|after|before|later|tomorrow)\b"
)
# Things the app has no command for. They can look like "close" or "unassign" to the model.
NOT_OURS = re.compile(r"\b(?:delete|rename|print|export|details|from the list)\b")
# "Not fixed" and "closed by accident" are the opposite of "close".
OPPOSITE_OF_CLOSE = re.compile(r"\b(?:not|isn't|wasn't|accident|mistake|too early|unclose|undo|again)\b")
QUESTION = re.compile(
    r"^(?:who|what|why|when|where|which|how|is|are|was|were|did|does|do|has|have (?:we|you|i)|should)\b"
)
NUMBER = rf"\d{{1,9}}|{'|'.join(NUMBERS)}"
TICKET_NUMBER = re.compile(rf"(?:\bticket(?: number| no\.?)?|\bnumber|#) ?#?({NUMBER})\b")
TICKET_WORDS = re.compile(r".*\bthe ((?!the\b)\S+(?: (?!the\b)\S+){0,3}) ticket\b(?! (?:number|\d))")
LEVELS = {
    "low": Priority.low,
    "medium": Priority.medium,
    "normal": Priority.medium,
    "high": Priority.high,
    "urgent": Priority.high,
    "top": Priority.high,
}
WORD = r"[^\W\d_][\w.'-]*"
NAME_PATTERNS = [
    re.compile(rf"\bto ({WORD}(?: {WORD}){{0,2}})$", re.I),
    re.compile(rf"\b(?:let|have|get|ask|put|make) ({WORD}(?: {WORD})??) (?:to |on |the |take |handle |look |work |responsible |own )", re.I),
    re.compile(rf"^(?:can |could )?(?!(?:let|have|get|ask|put|make)\b)({WORD}(?: {WORD})??) (?:should|will|can|is taking|take|pick|handle)\b", re.I),
]


def _ticket(text: str) -> dict | None:
    lower = text.lower()
    if len(re.findall(r"\bticket\b|#|\bnumber\b(?! \d+ ticket)", lower.replace("ticket number", "ticket"))) > 1:
        return None  # more than one ticket may be meant
    numbers = {NUMBERS.get(n) or int(n) for n in TICKET_NUMBER.findall(lower)}
    if len(numbers) == 1 and len(re.findall(r"\d+", lower)) <= 1:
        return {"ticket_id": numbers.pop()}
    if not numbers and (match := TICKET_WORDS.match(lower)):
        return {"ticket_words": match[1]}
    return None


def _assignee(text: str) -> str | None:
    text = re.sub(r",? (?:please|now)$", "", text, flags=re.I)
    names = {match[1] for pattern in NAME_PATTERNS if (match := pattern.search(text))}
    return clean_name(names.pop()) if len(names) == 1 else None


def find(label: str, text: str) -> Intent | None:
    text = " ".join(text.replace("’", "'").split()).strip(" .!?")
    lower = text.lower()
    if any(check.search(lower) for check in (NOT_NOW, NOT_OURS, QUESTION, SECOND_COMMAND)):
        return None
    if label == Action.close and OPPOSITE_OF_CLOSE.search(lower):
        return None
    levels = {LEVELS[word] for word in re.findall(r"[a-z]+", lower) if word in LEVELS}
    if levels and label != Action.set_priority:
        return None  # it asks for a priority as well as something else
    ticket = _ticket(text)
    if ticket is None:
        return None

    if label in (Action.close, Action.reopen):
        return Intent(action=label, **ticket)
    if label == "unassign":
        return Intent(action=Action.assign, assignee="", **ticket)
    if label == Action.assign:
        name = _assignee(text)
        return Intent(action=label, assignee=name, **ticket) if name else None
    if label == Action.set_priority:
        return Intent(action=label, priority=levels.pop(), **ticket) if len(levels) == 1 else None
    return None  # create needs a written title, and unknown needs nothing
