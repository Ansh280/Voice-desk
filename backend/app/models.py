"""The database table and the shapes of data the API accepts and returns."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Priority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Status(StrEnum):
    open = "open"
    in_progress = "in_progress"
    closed = "closed"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(20), index=True)
    status: Mapped[str] = mapped_column(String(20), default=Status.open, index=True)
    assignee: Mapped[str] = mapped_column(String(60), default="", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TicketCreate(BaseModel):
    # extra="forbid" turns a misspelt field name into an error instead of ignoring it.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=5000)
    priority: Priority = Priority.medium
    assignee: str = Field(default="", max_length=60)


class TicketUpdate(BaseModel):
    """Every field is optional, but an explicit null is rejected."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(default=None, min_length=1, max_length=120)
    description: str = Field(default=None, max_length=5000)
    priority: Priority = None
    status: Status = None
    assignee: str = Field(default=None, max_length=60)


def _as_utc(value: datetime) -> datetime:
    # SQLite drops the timezone. Without this, browsers would read UTC times as local time.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    assignee: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
