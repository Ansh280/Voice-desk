async function request(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Can't reach the server. Check that it is running.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    // FastAPI sends a list of problems for bad input and plain text for other errors.
    const detail = body?.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(". ")
        : detail || `The server returned an error (${response.status}).`,
    );
  }
  return body;
}

export const healthDetails = (signal) => request("/api/health/details", { signal });
export const updateProblem = (id, data) => send("PATCH", `/api/health/problems/${id}`, data);

/** Tells the server that the screen crashed. Never causes another error itself. */
export function reportBrowserError(error, place = "") {
  const summary = String(error?.message || error || "Unknown error").trim().slice(0, 200);
  const data = { summary: summary || "Unknown error", place: String(place).trim().slice(0, 200) };
  send("POST", "/api/health/browser-errors", data).catch(() => {});
}

export const speechStatus = () => request("/api/voice/status");
export const understand = (text) => send("POST", "/api/voice/understand", { text });
export const confirmCommand = (command) => send("POST", "/api/voice/confirm", command);
export const transcribe = (audio) =>
  request("/api/voice/transcribe", {
    method: "POST",
    headers: { "Content-Type": audio.type },
    body: audio,
  });

const send = (method, path, data) =>
  request(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

export function listTickets(filters, signal) {
  const used = Object.entries(filters).filter(([, value]) => value);
  return request(`/api/tickets?${new URLSearchParams(used)}`, { signal });
}

export const createTicket = (data) => send("POST", "/api/tickets", data);
export const updateTicket = (id, data) => send("PATCH", `/api/tickets/${id}`, data);
