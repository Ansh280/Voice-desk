import { useEffect, useState } from "react";
import { createTicket, listTickets, updateTicket } from "./api.js";
import TicketForm from "./TicketForm.jsx";
import TicketRow from "./TicketRow.jsx";
import VoiceCommand from "./VoiceCommand.jsx";

const NO_FILTERS = { search: "", status: "", priority: "", assignee: "" };

export default function TicketsPage() {
  const [tickets, setTickets] = useState(null);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    // Cancelling the previous request stops a slow, old answer replacing a newer one.
    const controller = new AbortController();
    const timer = setTimeout(() => {
      listTickets(filters, controller.signal)
        .then(setTickets)
        .catch((e) => e.name !== "AbortError" && setError(e.message));
    }, 150);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, refresh]);

  // Runs a change, then reloads the list. Returns true if it worked.
  async function run(change) {
    setError("");
    try {
      await change();
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    } finally {
      setRefresh((n) => n + 1);
    }
  }

  const setFilter = (event) =>
    setFilters({ ...filters, [event.target.name]: event.target.value });
  const filtering = Object.values(filters).some(Boolean);

  return (
    <>
      {error && (
        <div className="error" role="alert">
          <span>{error}</span>
          <button onClick={() => setError("")}>Dismiss</button>
        </div>
      )}

      <VoiceCommand onDone={() => setRefresh((n) => n + 1)} />

      <TicketForm onCreate={(data) => run(() => createTicket(data))} />

      <section aria-label="Tickets">
        <div className="filters">
          <input name="search" type="search" aria-label="Search titles"
            placeholder="Search titles" value={filters.search} onChange={setFilter} />
          <select name="status" aria-label="Filter by status"
            value={filters.status} onChange={setFilter}>
            <option value="">Any status</option>
            <option value="open">Open</option>
            <option value="in_progress">In progress</option>
            <option value="closed">Closed</option>
          </select>
          <select name="priority" aria-label="Filter by priority"
            value={filters.priority} onChange={setFilter}>
            <option value="">Any priority</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <input name="assignee" aria-label="Filter by assignee"
            placeholder="Assignee name" value={filters.assignee} onChange={setFilter} />
          {filtering && <button onClick={() => setFilters(NO_FILTERS)}>Clear</button>}
        </div>

        {tickets === null && !error && <p className="empty">Loading tickets…</p>}
        {tickets?.length === 0 && (
          <p className="empty">
            {filtering ? "No tickets match these filters." : "No tickets yet. Create the first one above."}
          </p>
        )}
        <ul>
          {tickets?.map((ticket) => (
            <TicketRow key={ticket.id} ticket={ticket}
              onUpdate={(changes) => run(() => updateTicket(ticket.id, changes))} />
          ))}
        </ul>
      </section>
    </>
  );
}
