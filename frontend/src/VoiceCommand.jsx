import { useEffect, useState } from "react";
import { confirmCommand, speechStatus, understand } from "./api.js";
import MicButton from "./MicButton.jsx";

const UNDERSTOOD_BY = {
  rules: "Understood by the built-in rules",
  model: "Understood by our own model",
  groq: "Understood by Groq",
};

export default function VoiceCommand({ onDone }) {
  const [speech, setSpeech] = useState(null);
  const [text, setText] = useState("");
  const [proposal, setProposal] = useState(null);
  const [message, setMessage] = useState({ kind: "", text: "" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    speechStatus().then((status) => setSpeech(status.speech), () => setSpeech(false));
  }, []);

  const showError = (error) => setMessage({ kind: "problem", text: error });

  // Editing the words clears the old proposal, so Confirm always matches what is shown.
  function edit(words) {
    setText(words);
    setProposal(null);
    setMessage({ kind: "", text: "" });
  }

  // The mic calls this when recording starts and if it fails, so an old proposal can't be confirmed.
  function speechMessage(error) {
    edit("");
    showError(error);
  }

  async function check(words) {
    edit(words);
    setBusy(true);
    try {
      const answer = await understand(words);
      if (answer.command) setProposal(answer);
      else showError(answer.problem);
    } catch (error) {
      showError(error.message);
    }
    setBusy(false);
  }

  async function confirm() {
    setBusy(true);
    try {
      const ticket = await confirmCommand(proposal.command);
      edit("");
      setMessage({ kind: "done", text: `Done. Ticket #${ticket.id} is saved.` });
    } catch (error) {
      setProposal(null);
      showError(error.message);
    }
    setBusy(false);
    onDone();
  }

  function submit(event) {
    event.preventDefault();
    check(text);
  }

  return (
    <section className="voice" aria-labelledby="voice-title">
      <h2 id="voice-title">Say or type a command</h2>
      <p className="hint">
        Try “Create a high priority ticket for the failed payment” or “Close ticket 1”.
      </p>
      <form onSubmit={submit}>
        <input aria-label="Command" maxLength={500} value={text} disabled={busy}
          onChange={(event) => edit(event.target.value)} />
        <button disabled={busy || !text.trim()}>{busy ? "Working…" : "Check"}</button>
        {speech && <MicButton onText={check} onError={speechMessage} disabled={busy} />}
      </form>
      {speech === false && (
        <p className="hint">Speech is off until a Groq key is added. Typing works now.</p>
      )}
      <div aria-live="polite">
        {message.text && <p className={message.kind}>{message.text}</p>}
        {proposal && (
          <div className="proposal">
            <p>
              {proposal.summary}?
              <small>{UNDERSTOOD_BY[proposal.understood_by]}</small>
            </p>
            <button className="primary" disabled={busy} onClick={confirm}>Confirm</button>
            <button disabled={busy} onClick={() => edit("")}>Cancel</button>
          </div>
        )}
      </div>
    </section>
  );
}
