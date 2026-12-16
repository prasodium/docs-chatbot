import { useEffect, useRef, useState } from "react";
import { admin } from "./api.js";

const TOKEN_KEY = "docs-chat-admin-token";

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatDate(seconds) {
  return new Date(seconds * 1000).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

// One readable line about what the last change did.
function summarize(action, r) {
  const parts = [action];
  if (r.indexed?.length) parts.push(`Indexed: ${r.indexed.join(", ")}.`);
  if (r.removed?.length) parts.push(`Removed from index: ${r.removed.join(", ")}.`);
  if (r.failed?.length) parts.push(`Could not read: ${r.failed.map((f) => f.file).join(", ")}.`);
  if (r.saved_answers_removed) parts.push(`${r.saved_answers_removed} saved answer(s) removed.`);
  if (!r.indexed?.length && !r.removed?.length && !r.failed?.length) parts.push("Nothing changed.");
  return parts.join(" ");
}

function Login({ onLogin }) {
  const [value, setValue] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await admin.check(value.trim());
      onLogin(value.trim());
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="login" onSubmit={submit}>
      <h2>Admin sign in</h2>
      <p className="muted">Enter the admin password (ADMIN_TOKEN in the .env file).</p>
      <input type="password" value={value} onChange={(e) => setValue(e.target.value)}
             placeholder="Admin password" autoFocus />
      <button className="primary" disabled={busy || !value.trim()}>Sign in</button>
      {error && <p className="notice error">{error}</p>}
    </form>
  );
}

export default function Admin() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY));
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null); // {text, error}
  const uploadRef = useRef(null);
  const replaceRef = useRef(null);
  const [replacing, setReplacing] = useState(null);

  function signOut() {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setData(null);
  }

  function login(value) {
    sessionStorage.setItem(TOKEN_KEY, value);
    setToken(value);
  }

  async function run(action, label) {
    setBusy(true);
    setNotice(null);
    try {
      const result = await action();
      if (label) setNotice({ text: summarize(label, result), error: result.failed?.length > 0 });
      setData(await admin.list(token));
    } catch (err) {
      if (err.status === 401) return signOut();
      setNotice({ text: err.message, error: true });
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (token) run(async () => ({}), null);
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!token) return <div className="app admin"><Login onLogin={login} /></div>;

  const accept = data?.allowed?.join(",") || ".pdf,.docx,.txt,.md";

  function onUpload(e) {
    const files = [...e.target.files];
    e.target.value = "";
    if (files.length) run(() => admin.upload(token, files), `Uploaded ${files.map((f) => f.name).join(", ")}.`);
  }

  function startReplace(doc) {
    setReplacing(doc);
    replaceRef.current.accept = "." + doc.name.split(".").pop();
    replaceRef.current.click();
  }

  function onReplace(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (file && replacing) run(() => admin.replace(token, replacing.name, file), `Replaced ${replacing.name}.`);
  }

  function onDelete(doc) {
    if (window.confirm(`Delete ${doc.name}? It will be removed from the documents and the index.`))
      run(() => admin.remove(token, doc.name), `Deleted ${doc.name}.`);
  }

  return (
    <div className="app admin">
      <header>
        <h1>Document admin</h1>
        <div className="actions">
          <a href="/">Open chat</a>
          <button onClick={signOut}>Sign out</button>
        </div>
      </header>

      <main>
        <section className="toolbar">
          <button className="primary" onClick={() => uploadRef.current.click()} disabled={busy}>
            Upload documents
          </button>
          <button onClick={() => run(() => admin.reindex(token), "Re-scanned the documents folder.")} disabled={busy}>
            Re-scan folder
          </button>
          <span className="muted">
            {data ? `${data.documents.length} documents · ${data.total_chunks} chunks · ${data.saved_answers} saved answers` : ""}
          </span>
          <input ref={uploadRef} type="file" multiple accept={accept} hidden onChange={onUpload} />
          <input ref={replaceRef} type="file" hidden onChange={onReplace} />
        </section>
        <p className="muted hint">
          PDF, DOCX, TXT or MD, up to {data?.max_upload_mb ?? 25} MB each. Every change is indexed
          right away, and saved answers from a replaced or deleted document are removed.
        </p>

        {busy && <p className="notice">Working... large files can take a few seconds to index.</p>}
        {notice && <p className={`notice ${notice.error ? "error" : "ok"}`}>{notice.text}</p>}

        {data && data.documents.length === 0 && <p className="empty">No documents yet. Upload some to get started.</p>}
        {data && data.documents.length > 0 && (
          <table className="docs">
            <thead>
              <tr><th>Document</th><th>Size</th><th>Updated</th><th>Status</th><th></th></tr>
            </thead>
            <tbody>
              {data.documents.map((d) => (
                <tr key={d.name}>
                  <td className="name">{d.name}</td>
                  <td>{formatSize(d.size)}</td>
                  <td>{formatDate(d.modified)}</td>
                  <td>
                    <span className={`status ${d.status.replace(" ", "-")}`} title={d.error || ""}>
                      {d.status === "indexed" ? `Indexed (${d.chunks})` : d.status === "failed" ? "Could not read" : "Not indexed"}
                    </span>
                  </td>
                  <td className="row-actions">
                    <button onClick={() => startReplace(d)} disabled={busy}>Replace</button>
                    <button className="danger" onClick={() => onDelete(d)} disabled={busy}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </main>
    </div>
  );
}
