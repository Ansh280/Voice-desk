import { useState } from "react";

const KINDS = {
  error: "Server error",
  slow: "Slow",
  groq: "Groq",
  browser: "Browser error",
};

export default function ProblemCard({ problem, onSave }) {
  const [note, setNote] = useState(problem.note);
  const [saving, setSaving] = useState(false);
  const unsaved = note.trim() !== problem.note;

  async function save(changes) {
    setSaving(true);
    await onSave(changes);
    setSaving(false);
  }

  return (
    <li className={problem.fixed ? "problem-card is-fixed" : "problem-card"}>
      <div>
        <h3>
          {KINDS[problem.kind] ?? problem.kind}: {problem.summary}
          {problem.fixed && " (fixed)"}
          {problem.came_back && " (came back after a fix)"}
        </h3>
        <p>
          {problem.route}
          {problem.place && ` · ${problem.place}`}
        </p>
        <small>
          Happened {problem.count === 1 ? "once" : `${problem.count} times`}, last{" "}
          {new Date(problem.last_seen).toLocaleString()}
          {problem.last_code && ` · code ${problem.last_code}`}
        </small>
      </div>
      <label>
        What caused it, and what fixed it?
        <textarea rows={2} maxLength={2000} value={note}
          onChange={(event) => setNote(event.target.value)} />
      </label>
      <div className="actions">
        <button disabled={saving || !unsaved} onClick={() => save({ note })}>Save note</button>
        <button disabled={saving} onClick={() => save({ note, fixed: !problem.fixed })}>
          {problem.fixed ? "Open again" : "Mark as fixed"}
        </button>
      </div>
    </li>
  );
}
