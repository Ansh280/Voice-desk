"""The web app: API routes, plus the built React screen when it exists."""

import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from . import service
from .models import Base, Priority, Status, TicketCreate, TicketOut, TicketUpdate

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE = f"sqlite:///{(ROOT / 'voicedesk.db').as_posix()}"


def make_engine(url: str):
    if not url.startswith("sqlite"):
        return create_engine(url, pool_pre_ping=True)
    options = {"connect_args": {"check_same_thread": False}}
    if url == "sqlite://":  # in-memory database, used by the tests
        options["poolclass"] = StaticPool
    return create_engine(url, **options)


def get_db(request: Request):
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session


Db = Annotated[Session, Depends(get_db)]


def create_app(database_url: str | None = None) -> FastAPI:
    app = FastAPI(title="VoiceDesk")
    app.state.engine = make_engine(
        database_url or os.getenv("DATABASE_URL") or DEFAULT_DATABASE
    )
    Base.metadata.create_all(app.state.engine)

    @app.exception_handler(service.TicketNotFound)
    def not_found(request: Request, error: service.TicketNotFound):
        return JSONResponse({"detail": f"Ticket {error} was not found."}, 404)

    @app.exception_handler(service.TicketClosed)
    def closed(request: Request, error: service.TicketClosed):
        return JSONResponse(
            {"detail": f"Ticket {error} is closed. Reopen it before making changes."}, 409
        )

    @app.get("/api/health")
    def health(db: Db):
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/api/tickets", response_model=list[TicketOut])
    def list_tickets(
        db: Db,
        status: Status | None = None,
        priority: Priority | None = None,
        assignee: str | None = None,
        search: str | None = None,
    ):
        return service.list_tickets(db, status, priority, assignee, search)

    @app.post("/api/tickets", response_model=TicketOut, status_code=201)
    def create_ticket(data: TicketCreate, db: Db):
        return service.create_ticket(db, data)

    @app.get("/api/tickets/{ticket_id}", response_model=TicketOut)
    def get_ticket(ticket_id: int, db: Db):
        return service.get_ticket(db, ticket_id)

    @app.patch("/api/tickets/{ticket_id}", response_model=TicketOut)
    def update_ticket(ticket_id: int, data: TicketUpdate, db: Db):
        return service.update_ticket(db, ticket_id, data)

    # Mounted last, so it never hides an API route.
    screen = Path(os.getenv("FRONTEND_DIST") or ROOT / "frontend" / "dist")
    if screen.is_dir():
        app.mount("/", StaticFiles(directory=screen, html=True))
    return app
