"""Example tickets for the online demo, which starts empty each time it wakes up."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import service
from .models import Status, Ticket, TicketCreate, TicketUpdate

SAMPLES = [
    TicketCreate(title="Invoice email not received", priority="low"),
    TicketCreate(title="App logs out every hour", description="Reported on Android phones.", assignee="Sam"),
    TicketCreate(title="Login page is slow", assignee="Riya"),
    TicketCreate(title="Payment failed at checkout", description="Card is charged, but no order is made.", priority="high"),
]


def add_samples(engine) -> None:
    with Session(engine) as db:
        if db.scalar(select(Ticket.id).limit(1)) is not None:
            return
        tickets = [service.create_ticket(db, sample) for sample in SAMPLES]
        service.update_ticket(db, tickets[0].id, TicketUpdate(status=Status.closed))
