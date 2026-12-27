"""Turns what someone asked for into a change they can check, and then into the change itself."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from . import service
from .models import Priority, Status, Ticket, TicketCreate, TicketUpdate


class Action(StrEnum):
    create = "create"
    assign = "assign"
    set_priority = "set_priority"
    close = "close"
    reopen = "reopen"


class Intent(BaseModel):
    """What the person seems to want, before looking at any tickets."""

    action: Action
    ticket_id: int | None = Field(default=None, gt=0, lt=2**63)
    ticket_words: str | None = None
    title: str | None = None
    priority: Priority | None = None
    assignee: str | None = None


class Command(BaseModel):
    """One exact change, with the ticket already found."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    action: Action
    ticket_id: int | None = Field(default=None, gt=0, lt=2**63)
    title: str | None = None
    priority: Priority | None = None
    assignee: str | None = None


class CannotDo(Exception):
    """The command can't be carried out. The message is shown to the person."""


def _find_ticket(db: Session, intent: Intent) -> Ticket:
    if intent.ticket_id:
        return service.get_ticket(db, intent.ticket_id)
    words = (intent.ticket_words or "").strip()
    if not words:
        raise CannotDo("Which ticket? Say its number, such as “close ticket 5”.")

    # "Reopen" looks at closed tickets. Everything else looks at tickets still in progress.
    want_closed = intent.action == Action.reopen
    matches = [
        ticket
        for ticket in service.list_tickets(db, search=words)
        if (ticket.status == Status.closed) == want_closed
    ]
    if not matches:
        kind = "closed" if want_closed else "open"
        raise CannotDo(f"No {kind} ticket has “{words}” in its title. Try its number.")
    if len(matches) > 1:
        numbers = ", ".join(f"#{ticket.id}" for ticket in matches[:5])
        raise CannotDo(f"{len(matches)} tickets match “{words}” ({numbers}). Say the number.")
    return matches[0]


def _new_ticket(command: Command) -> TicketCreate:
    if not command.title:
        raise CannotDo("What is the ticket about? Try “create a ticket for the failed payment”.")
    try:
        return TicketCreate(
            title=command.title,
            priority=command.priority or Priority.medium,
            assignee=command.assignee or "",
        )
    except ValidationError as error:
        raise CannotDo("The title or the assignee's name is too long.") from error


def describe(db: Session, command: Command) -> str:
    """Says what the command will do. Raises CannotDo if it can't, or wouldn't change anything."""
    if command.action == Action.create:
        new = _new_ticket(command)
        owner = f"assigned to {new.assignee}" if new.assignee else "unassigned"
        return f"Create a {new.priority} priority ticket “{new.title}”, {owner}"

    if command.ticket_id is None:
        raise CannotDo("Which ticket? Say its number, such as “close ticket 5”.")
    ticket = service.get_ticket(db, command.ticket_id)
    name = f"ticket #{ticket.id} “{ticket.title}”"
    closed = ticket.status == Status.closed

    if command.action == Action.reopen:
        if not closed:
            raise CannotDo(f"Ticket #{ticket.id} isn't closed.")
        return f"Reopen {name}"
    if closed:
        if command.action == Action.close:
            raise CannotDo(f"Ticket #{ticket.id} is already closed.")
        raise CannotDo(f"Ticket #{ticket.id} is closed. Reopen it before making changes.")
    if command.action == Action.close:
        return f"Close {name}"

    if command.action == Action.set_priority:
        if command.priority is None:
            raise CannotDo("Which priority? Say low, medium or high.")
        if command.priority == ticket.priority:
            raise CannotDo(f"Ticket #{ticket.id} is already {ticket.priority} priority.")
        return f"Change {name} from {ticket.priority} to {command.priority} priority"

    if command.assignee is None:
        raise CannotDo("Who should it go to? Try “assign ticket 5 to Riya”.")
    if len(command.assignee) > 60:
        raise CannotDo("The assignee's name is too long.")
    if command.assignee == ticket.assignee:
        now = f"assigned to {ticket.assignee}" if ticket.assignee else "unassigned"
        raise CannotDo(f"Ticket #{ticket.id} is already {now}.")
    if not command.assignee:
        return f"Unassign {name} from {ticket.assignee}"
    before = f" instead of {ticket.assignee}" if ticket.assignee else ""
    return f"Assign {name} to {command.assignee}{before}"


def propose(db: Session, intent: Intent) -> tuple[Command, str]:
    """Finds the ticket and describes the change. Changes nothing."""
    creating = intent.action == Action.create
    command = Command(
        action=intent.action,
        ticket_id=None if creating else _find_ticket(db, intent).id,
        title=intent.title if creating else None,
        priority=intent.priority if creating or intent.action == Action.set_priority else None,
        assignee=intent.assignee if creating or intent.action == Action.assign else None,
    )
    return command, describe(db, command)


def carry_out(db: Session, command: Command) -> Ticket:
    """Makes the change. Checks it again first, in case the ticket changed after the preview."""
    describe(db, command)
    if command.action == Action.create:
        return service.create_ticket(db, _new_ticket(command))
    change = {
        Action.assign: lambda: TicketUpdate(assignee=command.assignee),
        Action.set_priority: lambda: TicketUpdate(priority=command.priority),
        Action.close: lambda: TicketUpdate(status=Status.closed),
        Action.reopen: lambda: TicketUpdate(status=Status.open),
    }[command.action]()
    return service.update_ticket(db, command.ticket_id, change)
