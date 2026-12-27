"""Understands clearly phrased commands without using a language model.

These rules are strict on purpose. When a sentence doesn't fit exactly, parse() returns None
and the language model gets a try, which is safer than guessing.
"""

import re

from .commands import Action, Intent

NUMBERS = {
    word: number
    for number, word in enumerate(
        "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty".split(),
        start=1,
    )
}
LEVEL = r"(?P<priority>low|medium|high)"
NUMBER = rf"(?P<number>\d{{1,9}}|{'|'.join(NUMBERS)})"
TICKET = (
    rf"(?:(?:the )?ticket (?:number |no\.? ?|#)?{NUMBER}"
    rf"|#{NUMBER.replace('number', 'hash')}"
    r"|the (?P<words>.+?) ticket"
    r"|the ticket (?:about|for) (?P<about>.+?))"
)
POLITE = re.compile(r"^(?:(?:hey|ok|okay|please|can you|could you|i want to|i'd like to)[, ]+)+", re.I)

CREATE = re.compile(
    rf"(?:(?:create|make|add|raise|log)(?: an?| the)?(?: new)?|open (?:a|a new|new))"
    rf"(?: {LEVEL}[ -]priority)? ticket(?: with {LEVEL.replace('priority', 'level')} priority)?"
    r"(?: (?:for|about|called|titled|saying)|:|,) (?P<title>.+?)"
    r"(?:,? (?:and )?assign(?:ed)?(?: it)? to (?P<name>.+))?",
    re.I,
)
ASSIGN = re.compile(rf"(?:re-?)?assign {TICKET} to (?P<name>.+)", re.I)
UNASSIGN = re.compile(rf"unassign {TICKET}", re.I)
PRIORITY = re.compile(
    rf"(?:set|change|make|mark) (?:the priority (?:of|on|for) )?{TICKET}"
    rf"(?: priority)?(?: to| as)? {LEVEL}(?: priority)?",
    re.I,
)
CLOSE = re.compile(rf"(?:close|resolve) {TICKET}", re.I)
REOPEN = re.compile(rf"re-?open {TICKET}", re.I)

# A name is one to three words, none of which suggest that the sentence carries on.
NAME = re.compile(r"[^\W\d_][\w.'-]*(?: [^\W\d_][\w.'-]*){0,2}")
NOT_IN_NAME = {
    "a", "and", "as", "at", "because", "but", "by", "for", "in", "it", "now", "of", "on",
    "or", "the", "then", "to", "today", "tomorrow", "with",
    # The app has no login yet, so it can't know who "me" is.
    "anyone", "everyone", "he", "her", "him", "i", "me", "myself", "nobody", "she", "somebody",
    "someone", "them", "they", "us", "we", "you",
}
SECOND_COMMAND = re.compile(
    r"\b(?:and|then) (?:re-?)?(?:assign|close|open|set|make|mark|change|create|add|resolve)\b", re.I
)


def clean_name(text: str) -> str | None:
    is_name = NAME.fullmatch(text) and not NOT_IN_NAME & set(text.lower().split())
    return text if is_name else None


def _ticket(match: re.Match) -> dict:
    found = match.groupdict()
    number = found["number"] or found["hash"]
    if number:
        return {"ticket_id": NUMBERS.get(number.lower()) or int(number)}
    return {"ticket_words": found["words"] or found["about"]}


def parse(text: str) -> Intent | None:
    text = " ".join(text.split()).strip(" .!?")
    text = POLITE.sub("", text)
    text = re.sub(r",? please$", "", text, flags=re.I)

    if match := CREATE.fullmatch(text):
        title = re.sub(r"^(?:the|an?) ", "", match["title"], flags=re.I).strip(" ,")
        name = clean_name(match["name"]) if match["name"] else ""
        both_levels = match["priority"] and match["level"]
        if not title or name is None or both_levels or SECOND_COMMAND.search(title):
            return None
        level = match["priority"] or match["level"]
        return Intent(
            action=Action.create,
            title=title[0].upper() + title[1:],
            priority=level.lower() if level else None,
            assignee=name,
        )
    if match := UNASSIGN.fullmatch(text):
        return Intent(action=Action.assign, assignee="", **_ticket(match))
    if match := ASSIGN.fullmatch(text):
        name = clean_name(match["name"])
        return Intent(action=Action.assign, assignee=name, **_ticket(match)) if name else None
    if match := PRIORITY.fullmatch(text):
        return Intent(
            action=Action.set_priority, priority=match["priority"].lower(), **_ticket(match)
        )
    if match := CLOSE.fullmatch(text):
        return Intent(action=Action.close, **_ticket(match))
    if match := REOPEN.fullmatch(text):
        return Intent(action=Action.reopen, **_ticket(match))
    return None
