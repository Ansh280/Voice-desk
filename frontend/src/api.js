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
