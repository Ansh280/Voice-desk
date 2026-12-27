import { useState } from "react";

const EMPTY = { title: "", description: "", priority: "medium", assignee: "" };

export default function TicketForm({ onCreate }) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const change = (event) => setForm({ ...form, [event.target.name]: event.target.value });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    // Keep what was typed if saving fails.
    if (await onCreate(form)) setForm(EMPTY);
    setSaving(false);
  }

  return (
    <form className="new-ticket" onSubmit={submit}>
      <h2>New ticket</h2>
      <label className="wide">
        Title
        <input name="title" required maxLength={120} value={form.title} onChange={change} />
      </label>
      <label className="wide">
        Description (optional)
        <textarea name="description" rows={2} maxLength={5000}
          value={form.description} onChange={change} />
      </label>
      <label>
        Priority
        <select name="priority" value={form.priority} onChange={change}>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </label>
      <label>
        Assignee (optional)
        <input name="assignee" maxLength={60} value={form.assignee} onChange={change} />
      </label>
      <button className="primary" disabled={saving || !form.title.trim()}>
        {saving ? "Creating…" : "Create ticket"}
      </button>
    </form>
  );
}
