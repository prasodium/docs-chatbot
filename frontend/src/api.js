// Backend address. Override with VITE_API_URL in a .env file if you change the port.
export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export async function getHealth() {
  const res = await fetch(`${API_URL}/api/health`);
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

// Sends a question and calls onEvent for every streamed event:
// {type:"token", text} ... then {type:"sources", answer, sources, cached, fallback}
// or {type:"error", message}. forceRefresh skips the saved answer and asks the API again.
export async function streamChat(question, history, onEvent, forceRefresh = false) {
  let res;
  try {
    res = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, history, force_refresh: forceRefresh }),
    });
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is it running?`);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      detail = (await res.json()).detail || detail;
    } catch { /* not JSON */ }
    throw new Error(detail);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      if (line.trim()) onEvent(JSON.parse(line));
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer));
}

// --- Admin -------------------------------------------------------------------------
// Every admin call sends the admin password (ADMIN_TOKEN in .env) in X-Admin-Token.
async function adminRequest(token, path, options = {}) {
  let res;
  try {
    res = await fetch(`${API_URL}/api/admin${path}`, {
      ...options,
      headers: { "X-Admin-Token": token, ...(options.headers || {}) },
    });
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is it running?`);
  }
  let body = null;
  try {
    body = await res.json();
  } catch { /* not JSON */ }
  if (!res.ok) {
    const err = new Error(body?.detail || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return body;
}

export const admin = {
  check: (token) => adminRequest(token, "/check"),
  list: (token) => adminRequest(token, "/documents"),
  upload(token, files) {
    const form = new FormData();
    for (const f of files) form.append("files", f);
    return adminRequest(token, "/documents", { method: "POST", body: form });
  },
  replace(token, name, file) {
    const form = new FormData();
    form.append("file", file);
    return adminRequest(token, `/documents/${name.split("/").map(encodeURIComponent).join("/")}`,
                        { method: "PUT", body: form });
  },
  remove: (token, name) =>
    adminRequest(token, `/documents/${name.split("/").map(encodeURIComponent).join("/")}`, { method: "DELETE" }),
  reindex: (token) => adminRequest(token, "/reindex", { method: "POST" }),
};
