"""The voice API: hear, understand, then confirm. Only confirm changes any data."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from . import commands, details, rules, service
from .database import Db
from .intent_model import IntentModel
from .models import TicketOut

MAX_AUDIO_BYTES = 5_000_000  # far more than 15 seconds of speech
AUDIO_TYPES = ("audio/webm", "audio/mp4", "audio/ogg")

# Said when our model recognises the action but can't be sure of the details.
HINTS = {
    "create": "That sounds like a new ticket. Try “create a ticket for the failed payment”.",
    "assign": "That sounds like assigning a ticket. Try “assign ticket 5 to Riya”.",
    "set_priority": "That sounds like a priority change. Try “set ticket 5 to high priority”.",
}

model = IntentModel.load()
router = APIRouter(prefix="/api/voice")


class Heard(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(min_length=1, max_length=500)


class Proposal(BaseModel):
    """Either a command with its summary, or a problem explaining why there isn't one."""

    command: commands.Command | None = None
    summary: str = ""
    problem: str = ""
    understood_by: str = ""  # rules, model or groq


@router.get("/status")
def status(request: Request):
    return {"speech": request.app.state.groq.ready}


@router.post("/transcribe")
async def transcribe(request: Request):
    content_type = request.headers.get("content-type", "")
    if not content_type.startswith(AUDIO_TYPES):
        raise HTTPException(415, "This type of recording isn't supported.")
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "The recording is too long.")
    if not audio:
        raise HTTPException(400, "The recording was empty. Try again.")
    groq = request.app.state.groq
    return {"text": await run_in_threadpool(groq.transcribe, bytes(audio), content_type)}


@router.post("/understand", response_model=Proposal)
def understand(heard: Heard, request: Request, db: Db):
    groq = request.app.state.groq
    source, intent = "rules", rules.parse(heard.text)
    label, confidence = "", 0.0
    if intent is None:
        label, confidence = model.predict(heard.text)
        if confidence >= model.min_confidence:
            source, intent = "model", details.find(label, heard.text)
    if intent is None and groq.ready:
        source, intent = "groq", groq.understand(heard.text)
    if intent is None:
        hint = HINTS.get(label) if confidence >= model.min_confidence else None
        return Proposal(problem=hint or "I didn't understand that. Try “close ticket 5”.")
    try:
        command, summary = commands.propose(db, intent)
    except commands.CannotDo as error:
        return Proposal(problem=str(error))
    except service.TicketNotFound as error:
        return Proposal(problem=f"There is no ticket #{error}.")
    return Proposal(command=command, summary=summary, understood_by=source)


@router.post("/confirm", response_model=TicketOut)
def confirm(command: commands.Command, db: Db):
    return commands.carry_out(db, command)
