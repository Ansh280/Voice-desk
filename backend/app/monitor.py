"""Notices errors and slow requests, and keeps one entry per kind of problem."""

import logging
import math
import os
import secrets
import statistics
import threading
import time
import traceback
from collections import defaultdict, deque
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import DateTime, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .models import Base, utc_now

APP_FOLDER = Path(__file__).parent
SLOW_MS = 1_000
# These wait for speech to upload or for Groq to answer.
SLOW_MS_BY_ROUTE = {"/api/voice/transcribe": 15_000, "/api/voice/understand": 15_000}
MAX_BROWSER_PROBLEMS = 50  # anyone can report these, so they must not fill the database

log = logging.getLogger("voicedesk")


def set_up_log(path: str) -> None:
    """Writes to the terminal and, unless `path` is empty, to a file that can't grow forever."""
    for handler in list(log.handlers):
        log.removeHandler(handler)
        handler.close()
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if path:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        handlers.append(
            RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8", delay=True)
        )
    for handler in handlers:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    same_as: Mapped[str] = mapped_column(String(600), unique=True)  # what makes it "the same"
    kind: Mapped[str] = mapped_column(String(20))
    route: Mapped[str] = mapped_column(String(100))
    summary: Mapped[str] = mapped_column(String(200))
    place: Mapped[str] = mapped_column(String(200), default="")
    count: Mapped[int] = mapped_column(default=1)
    last_code: Mapped[str] = mapped_column(String(20), default="")
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    fixed: Mapped[bool] = mapped_column(default=False)
    came_back: Mapped[bool] = mapped_column(default=False)
    note: Mapped[str] = mapped_column(Text, default="")


class Timings:
    def __init__(self):
        self.requests = 0
        self.failed = 0
        self.recent = deque(maxlen=200)


class Monitor:
    def __init__(self, engine):
        self.engine = engine
        self.started_at = utc_now()
        self._timings: dict[str, Timings] = defaultdict(Timings)
        self._lock = threading.Lock()

    def record(self, kind: str, route: str, summary: str, place: str = "", code: str = "",
               group: str | None = None) -> None:
        """Adds a problem, or adds one to its count. Never raises."""
        summary, place = summary[:200], place[:200]
        same_as = "|".join([kind, route, summary, place if group is None else group])
        try:
            with self._lock, Session(self.engine) as db:
                problem = db.scalar(select(Problem).where(Problem.same_as == same_as))
                if problem is None:
                    if kind == "browser" and self._browser_problems(db) >= MAX_BROWSER_PROBLEMS:
                        return
                    problem = Problem(
                        same_as=same_as, kind=kind, route=route, summary=summary, count=0
                    )
                    db.add(problem)
                elif problem.fixed:
                    problem.fixed, problem.came_back = False, True
                problem.count += 1
                problem.place = place
                problem.last_code = code
                problem.last_seen = utc_now()
                db.commit()
        except Exception:
            log.exception("Could not save a problem: %s %s %s", kind, route, summary)

    @staticmethod
    def _browser_problems(db: Session) -> int:
        return db.scalar(select(func.count()).select_from(Problem).where(Problem.kind == "browser"))

    def add_timing(self, route: str, ms: float, failed: bool) -> None:
        with self._lock:
            timings = self._timings[route]
            timings.requests += 1
            timings.failed += failed
            timings.recent.append(ms)

    def speeds(self) -> list[dict]:
        """Per route: how many requests, how many failed, and how long they took."""
        with self._lock:
            rows = [(r, t.requests, t.failed, sorted(t.recent)) for r, t in self._timings.items()]
        return [
            {
                "route": route,
                "requests": requests,
                "failed": failed,
                "typical_ms": round(statistics.median(times)),
                # 95 of every 100 requests were at least this fast.
                "slow_ms": round(times[math.ceil(len(times) * 0.95) - 1]),
            }
            for route, requests, failed, times in sorted(rows)
        ]


def _place(error: Exception) -> tuple[str, str]:
    """Where in our own code the error happened: once to show, once without the line number.

    Line numbers move when code is edited, so they aren't used to decide what is "the same".
    """
    frames = traceback.extract_tb(error.__traceback__)
    ours = [frame for frame in frames if Path(frame.filename).parent == APP_FOLDER]
    frame = (ours or frames)[-1]
    name = Path(frame.filename).name
    return f"{name}, line {frame.lineno}, in {frame.name}", f"{name} {frame.name}"


class Watch:
    """Wraps every request: times it, catches bugs and gives each one a code."""

    def __init__(self, app, monitor: Monitor):
        self.app = app
        self.monitor = monitor

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        code = secrets.token_hex(4)
        status = None

        async def send_with_code(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message["headers"], (b"x-request-id", code.encode())]
            await send(message)

        start = time.perf_counter()
        error = None
        try:
            await self.app(scope, receive, send_with_code)
        except Exception as caught:
            error = caught
        ms = (time.perf_counter() - start) * 1000

        # The route's pattern, such as /api/tickets/{ticket_id}, never the address with details.
        is_api = scope["path"].startswith("/api/")
        pattern = getattr(scope.get("route"), "path", None)
        route = pattern if is_api and pattern else "unknown API address" if is_api else "page files"

        if error is not None:
            log.error("Error %s: %s %s", code, scope["method"], route, exc_info=error)
            place, group = _place(error)
            await run_in_threadpool(
                self.monitor.record, "error", route, type(error).__name__, place, code, group
            )
            if status is None:
                message = f"Something went wrong on the server. The error code is {code}."
                await JSONResponse({"detail": message}, 500)(scope, receive, send_with_code)

        # Uptime tools and the health page itself would drown out real use.
        if not route.startswith("/api/health"):
            self.monitor.add_timing(route, ms, failed=error is not None or (status or 500) >= 500)
            if error is None and ms > SLOW_MS_BY_ROUTE.get(route, SLOW_MS):
                log.warning("Slow %s: %s %s took %.0f ms", code, scope["method"], route, ms)
                await run_in_threadpool(
                    self.monitor.record, "slow", route, "took too long", f"{ms:.0f} ms", code, ""
                )
