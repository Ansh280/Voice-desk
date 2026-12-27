"""Ticket rules. The API uses these now, and voice commands will use them in step 2."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Priority, Status, Ticket, TicketCreate, TicketUpdate, utc_now


class TicketNotFound(Exception):
    pass


class TicketClosed(Exception):
    pass


def create_ticket(db: Session, data: TicketCreate) -> Ticket:
    ticket = Ticket(**data.model_dump())
    db.add(ticket)
    db.commit()
    return ticket


def get_ticket(db: Session, ticket_id: int) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFound(ticket_id)
    return ticket


def list_tickets(
    db: Session,
    status: Status | None = None,
    priority: Priority | None = None,
    assignee: str | None = None,
    search: str | None = None,
) -> list[Ticket]:
    query = select(Ticket).order_by(Ticket.id.desc())
    if status:
        query = query.where(Ticket.status == status)
    if priority:
        query = query.where(Ticket.priority == priority)
    if assignee:
        query = query.where(func.lower(Ticket.assignee) == assignee.strip().lower())
    if search:
        # autoescape makes "%" and "_" match themselves instead of acting as wildcards.
        query = query.where(Ticket.title.icontains(search.strip(), autoescape=True))
    return list(db.scalars(query))


def update_ticket(db: Session, ticket_id: int, data: TicketUpdate) -> Ticket:
    ticket = get_ticket(db, ticket_id)
    current = {field: getattr(ticket, field) for field in TicketUpdate.model_fields}
    changes = {
        field: value
        for field, value in data.model_dump(exclude_unset=True).items()
        if value != current[field]
    }
    if not changes:
        return ticket
    if ticket.status == Status.closed and "status" not in changes:
        raise TicketClosed(ticket_id)

    for field, value in changes.items():
        setattr(ticket, field, value)
    ticket.updated_at = utc_now()
    db.commit()
    return ticket
