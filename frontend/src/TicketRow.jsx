import { useEffect, useState } from "react";

export default function TicketRow({ ticket, onUpdate }) {
  const [assignee, setAssignee] = useState(ticket.assignee);
  useEffect(() => setAssignee(ticket.assignee), [ticket.assignee]);

  const closed = ticket.status === "closed";

  async function saveAssignee() {
    if (assignee.trim() === ticket.assignee) return setAssignee(ticket.assignee);
    if (!(await onUpdate({ assignee }))) setAssignee(ticket.assignee);
  }

  return (
    <li className={closed ? "ticket closed" : "ticket"}>
      <div className="summary">
        <h3>
          <span className="number">#{ticket.id}</span> {ticket.title}
        </h3>
        {ticket.description && <p>{ticket.description}</p>}
        <small>Updated {new Date(ticket.updated_at).toLocaleString()}</small>
      </div>
      <label>
        Priority
        <select className={ticket.priority} value={ticket.priority} disabled={closed}
          onChange={(e) => onUpdate({ priority: e.target.value })}>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </label>
      <label>
        Status
        <select value={ticket.status} onChange={(e) => onUpdate({ status: e.target.value })}>
          <option value="open">Open</option>
          <option value="in_progress">In progress</option>
          <option value="closed">Closed</option>
        </select>
      </label>
      <label>
        Assignee
        <input value={assignee} placeholder="Unassigned" maxLength={60} disabled={closed}
          onChange={(e) => setAssignee(e.target.value)} onBlur={saveAssignee}
          onKeyDown={(e) => e.key === "Enter" && e.target.blur()} />
      </label>
    </li>
  );
}
