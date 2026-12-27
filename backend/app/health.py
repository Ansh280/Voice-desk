"""The health API: a short check for uptime tools, and the details for the health page."""

import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from .database import Db
from .models import UtcDatetime
from .monitor import Problem, log

router = APIRouter(prefix="/api/health")


class ProblemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    route: str
    summary: str
    place: str
    count: int
    last_code: str
    first_seen: UtcDatetime
    last_seen: UtcDatetime
    fixed: bool
    came_back: bool
    note: str


class Speed(BaseModel):
    route: str
    requests: int
    failed: int
    typical_ms: int
    slow_ms: int


class Details(BaseModel):
    database: bool
    groq: bool
    started_at: UtcDatetime
    version: str
    open_problems: int
    problems: list[ProblemOut]
    speeds: list[Speed]


class ProblemUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    note: str = Field(default=None, max_length=2000)
    fixed: bool = None


class BrowserError(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    summary: str = Field(min_length=1, max_length=200)
    place: str = Field(default="", max_length=200)


@router.get("")
def health(db: Db):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.exception("The database check failed")
        return JSONResponse({"status": "down"}, 503)
    return {"status": "ok"}


@router.get("/details", response_model=Details)
def details(request: Request, db: Db):
    monitor = request.app.state.monitor
    try:
        # Open problems first, then the most recent.
        problems = list(
            db.scalars(select(Problem).order_by(Problem.fixed, Problem.last_seen.desc()).limit(100))
        )
        database = True
    except SQLAlchemyError:
        log.exception("The health page could not read the database")
        problems, database = [], False
    return Details(
        database=database,
        groq=request.app.state.groq.ready,
        started_at=monitor.started_at,
        version=os.getenv("RENDER_GIT_COMMIT", "")[:7] or "local",  # Render sets this
        open_problems=sum(not problem.fixed for problem in problems),
        problems=[ProblemOut.model_validate(problem) for problem in problems],
        speeds=monitor.speeds(),
    )


@router.patch("/problems/{problem_id}", response_model=ProblemOut)
def update_problem(problem_id: int, data: ProblemUpdate, db: Db):
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(404, "That problem was not found.")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(problem, field, value)
    if data.fixed:
        problem.came_back = False
    db.commit()
    return problem


@router.post("/browser-errors", status_code=204)
def browser_error(error: BrowserError, request: Request):
    log.warning("Browser error: %r at %r", error.summary, error.place)
    request.app.state.monitor.record("browser", "screen", error.summary, error.place)
