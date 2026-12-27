"""The web app: API routes, plus the built React screen when it exists."""

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import health, service, voice
from .access import RequirePassword
from .commands import CannotDo
from .database import Db, make_engine
from .groq import Groq, GroqError
from .models import Base, Priority, Status, TicketCreate, TicketOut, TicketUpdate
from .monitor import Monitor, Watch, set_up_log
from .samples import add_samples

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE = f"sqlite:///{(ROOT / 'voicedesk.db').as_posix()}"


def add_password(app: FastAPI) -> None:
    """Uses APP_PASSWORD if it is set. REQUIRE_PASSWORD makes it compulsory, as it is online."""
    password = os.getenv("APP_PASSWORD", "").strip()
    if os.getenv("REQUIRE_PASSWORD") == "1" and len(password) < 8:
        raise SystemExit("Set APP_PASSWORD to at least 8 characters before putting this online.")
    if password:
        username = os.getenv("APP_USERNAME", "guest").strip()
        app.add_middleware(RequirePassword, username=username, password=password)


def create_app(database_url: str | None = None, groq: Groq | None = None) -> FastAPI:
    load_dotenv(ROOT / ".env")
    set_up_log(os.getenv("LOG_FILE", str(ROOT / "logs" / "voicedesk.log")))
    app = FastAPI(title="VoiceDesk")
    app.state.groq = groq or Groq(os.getenv("GROQ_API_KEY"))
    app.state.engine = make_engine(
        database_url or os.getenv("DATABASE_URL") or DEFAULT_DATABASE
    )
    Base.metadata.create_all(app.state.engine)
    app.state.monitor = Monitor(app.state.engine)
    if os.getenv("SAMPLE_TICKETS") == "1":
        add_samples(app.state.engine)
    add_password(app)
    # Added last, so it wraps everything else.
    app.add_middleware(Watch, monitor=app.state.monitor)

    @app.exception_handler(service.TicketNotFound)
    def not_found(request: Request, error: service.TicketNotFound):
        return JSONResponse({"detail": f"Ticket {error} was not found."}, 404)

    @app.exception_handler(service.TicketClosed)
    def closed(request: Request, error: service.TicketClosed):
        return JSONResponse(
            {"detail": f"Ticket {error} is closed. Reopen it before making changes."}, 409
        )

    @app.exception_handler(CannotDo)
    def cannot_do(request: Request, error: CannotDo):
        return JSONResponse({"detail": str(error)}, 409)

    @app.exception_handler(GroqError)
    def groq_failed(request: Request, error: GroqError):
        if app.state.groq.ready:  # having no key is a choice, not a problem
            app.state.monitor.record("groq", request.scope["route"].path, str(error))
        return JSONResponse({"detail": str(error)}, 503)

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

    app.include_router(health.router)
    app.include_router(voice.router)

    # Mounted last, so it never hides an API route.
    screen = Path(os.getenv("FRONTEND_DIST") or ROOT / "frontend" / "dist")
    if screen.is_dir():
        app.mount("/", StaticFiles(directory=screen, html=True))
    return app
