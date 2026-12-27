"""Connects to the database and gives each request its own session."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def make_engine(url: str):
    if not url.startswith("sqlite"):
        return create_engine(url, pool_pre_ping=True, hide_parameters=True)
    options = {"connect_args": {"check_same_thread": False}, "hide_parameters": True}
    if url == "sqlite://":  # in-memory database, used by the tests
        options["poolclass"] = StaticPool
    return create_engine(url, **options)


def get_db(request: Request):
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session


Db = Annotated[Session, Depends(get_db)]
