import { useEffect, useRef, useState } from "react";
import { Logo, PlusIcon, SendIcon } from "./icons.jsx";
import { getHealth, streamChat } from "./api.js";

const HISTORY_SIZE = 4;
const SUGGESTIONS = [
  "How many days of earned leave do I get?",
  "What is the hotel limit in a Tier 1 city?",
  "How long is maternity leave?",
  "When are the Diwali holidays in 2027?",
];

function healthProblem(h) {
  if (!h.api_key_set) return "No OpenAI API key. Put OPENAI_API_KEY=... in the .env file and restart the backend.";
  if (!h.model_ok) return h.error || `The OpenAI model ${h.model} is not available for this API key.`;
  if (h.chunks === 0) return "No documents are indexed yet. Run: python scripts/ingest.py";
  return null;
}

// Citations like [1] are used by the backend to check answers; users see only the text.
function cleanAnswer(text) {
  return text
    .replace(/\s*\[\d+(?:\s*,\s*\d+)*\]/g, "")
    .replace(/\s+([.,;:!?])/g, "$1")
    .replace(/[ \t]{2,}/g, " ");
}

function AssistantMessage({ m }) {
  return (
    <div className="msg assistant">
      <div className="avatar"><Logo size={28} /></div>
      <div className="body">
        <div className={`answer ${m.error ? "error" : ""}`}>
          {m.pending && !m.content ? <Typing /> : m.error ? m.content : cleanAnswer(m.content)}
        </div>
      </div>
    </div>
  );
}

function Typing() {
  return <span className="typing" aria-label="Thinking"><i /><i /><i /></span>;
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

  const inputRef = useRef(null);
  useEffect(() => {                       // grow the input with its text, up to a limit
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [input]);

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

  function send(text) {
    const question = (text ?? input).trim();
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

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="page">
      <header className="topbar">
        <div className="topbar-inner">
          <a href="/" className="brand" aria-label="Docs ChatBot home"><Logo size={36} /></a>
          <button className="btn ghost" onClick={() => setMessages([])} disabled={busy || messages.length === 0}>
            <PlusIcon /> New chat
          </button>
        </div>
      </header>

      <main className="chat">
        <div className="column">
          {banner && <div className="banner" role="alert">{banner}</div>}

          {messages.length === 0 && (
            <section className="welcome">
              <Logo size={64} />
              <h2>What would you like to know?</h2>
              <div className="suggestions">
                {SUGGESTIONS.map((q) => (
                  <button key={q} className="suggestion" onClick={() => send(q)} disabled={busy}>{q}</button>
                ))}
              </div>
            </section>
          )}

          {messages.map((m, i) => (
            m.role === "user" ? (
              <div key={i} className="msg user"><div className="bubble">{m.content}</div></div>
            ) : (
              <AssistantMessage key={i} m={m} />
            )
          ))}
          <div ref={endRef} />
        </div>
      </main>

      <footer className="composer-wrap">
        <div className="column">
          <div className="composer">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Ask a question about your documents..."
              rows={1}
              aria-label="Your question"
            />
            <button className="send" onClick={() => send()} disabled={busy || !input.trim()} aria-label="Send">
              <SendIcon />
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
