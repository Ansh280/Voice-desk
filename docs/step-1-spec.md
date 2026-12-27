# Step 1 spec: ticket app

**Goal:** a support team member can create, find, assign, update and close tickets in the browser.

## A ticket has
- title (required, 1 to 120 characters) and description (optional)
- priority: low, medium (default) or high
- status: open (default), in_progress or closed
- assignee: a name, or empty for unassigned
- created and updated times, in UTC

## Rules
1. A title made only of spaces is rejected.
2. A closed ticket is locked. It must be reopened before anything else on it changes.
3. Newest tickets come first. The list filters by status, priority, assignee and title search.
4. Tickets are closed, never deleted, so the history stays.

## API
| Method | Path | Does |
|---|---|---|
| GET | /api/health | Confirms the app can reach its database |
| GET | /api/tickets | Lists tickets, with filters |
| POST | /api/tickets | Creates a ticket |
| GET | /api/tickets/{id} | Gets one ticket |
| PATCH | /api/tickets/{id} | Changes only the fields sent |

## Design choice
All changes go through `backend/app/service.py`. In step 2, voice commands will call the same
functions, so a spoken command follows exactly the same rules as a click.

## Not in this step
Login, voice, the intent model, the health page and deployment.
