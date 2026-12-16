import { useEffect, useRef, useState } from "react";
import { getHealth, streamChat } from "./api.js";

const HISTORY_SIZE = 4;

function healthProblem(h) {
  if (!h.api_key_set) return "No OpenAI API key. Put OPENAI_API_KEY=... in the .env file and restart the backend.";
  if (!h.model_ok) return h.error || `The OpenAI model ${h.model} is not available for this API key.`;
  if (h.chunks === 0) return "No documents are indexed yet. Run: python scripts/ingest.py";
  return null;
}

function savedDate(seconds) {
  return new Date(seconds * 1000).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function Sources({ sources }) {
  const [open, setOpen] = useState(null);
  if (!sources?.length) return null;
  return (
    <div className="sources">
      {sources.map((s) => (
        <div key={s.number}>
          <button className="source" onClick={() => setOpen(open === s.number ? null : s.number)}>
            [{s.number}] {s.file}{s.page ? `, page ${s.page}` : ""}
          </button>
          {open === s.number && <p className="snippet">{s.snippet}</p>}
        </div>
      ))}
    </div>
  );
}

export default function App() {
  const [messages, setMessages] = useState([]); // {role, content, sources?, error?, pending?}
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState(null);
  const endRef = useRef(null);

  useEffect(() => {
    getHealth()
      .then((h) => setBanner(healthProblem(h)))
      .catch(() => setBanner("Cannot reach the backend at http://127.0.0.1:8000. Is it running?"));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  function updateAt(index, change) {
    setMessages((prev) => prev.map((m, i) => (i === index ? { ...m, ...change(m) } : m)));
  }

  // Streams the answer for `question` into the assistant message at `index`.
  async function ask(question, history, index, forceRefresh) {
    setBusy(true);
    try {
      await streamChat(question, history, (event) => {
        if (event.type === "token") updateAt(index, (m) => ({ content: m.content + event.text }));
        else if (event.type === "sources")
          updateAt(index, () => ({ content: event.answer, sources: event.sources,
                                   cached: event.cached, pending: false }));
        else if (event.type === "error")
          updateAt(index, () => ({ content: event.message, error: true, pending: false }));
      }, forceRefresh);
      updateAt(index, () => ({ pending: false }));
      setBanner(null);
    } catch (err) {
      updateAt(index, () => ({ content: err.message, error: true, pending: false }));
      getHealth().then((h) => setBanner(healthProblem(h))).catch(() => setBanner(err.message));
    } finally {
      setBusy(false);
    }
  }

  function send() {
    const question = input.trim();
    if (!question || busy) return;
    const history = messages
      .filter((m) => !m.error && !m.pending)
      .slice(-HISTORY_SIZE)
      .map(({ role, content }) => ({ role, content }));
    const index = messages.length + 1;
    setMessages((prev) => [...prev, { role: "user", content: question },
                                     { role: "assistant", content: "", pending: true, question, history }]);
    setInput("");
    ask(question, history, index, false);
  }

  // "Ask again": skip the saved answer, get a fresh one from the API (it replaces the saved one).
  function askAgain(index) {
    const { question, history } = messages[index];
    if (busy) return;
    updateAt(index, () => ({ content: "", sources: [], cached: null, error: false, pending: true }));
    ask(question, history, index, true);
  }

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="app">
      <header>
        <h1>Docs ChatBot</h1>
        <button onClick={() => setMessages([])} disabled={busy || messages.length === 0}>New chat</button>
      </header>
      {banner && <div className="banner">{banner}</div>}
      <main>
        {messages.length === 0 && (
          <p className="empty">Ask a question about the organization's documents.</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`row ${m.role}`}>
            <div className={`bubble ${m.error ? "error" : ""}`}>
              {m.pending && !m.content ? <span className="muted">Thinking...</span> : m.content}
              {m.role === "assistant" && !m.pending && <Sources sources={m.sources} />}
              {m.role === "assistant" && !m.pending && m.cached && (
                <div className="saved">
                  Saved answer from {savedDate(m.cached.created_at)}
                  {" · "}
                  <button className="link" onClick={() => askAgain(i)} disabled={busy}>Ask again</button>
                </div>
              )}
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </main>
      <footer>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Type your question. Enter sends, Shift+Enter adds a line."
          rows={2}
        />
        <button className="primary" onClick={send} disabled={busy || !input.trim()}>Send</button>
      </footer>
    </div>
  );
}
