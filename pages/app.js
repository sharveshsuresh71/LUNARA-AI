import { useEffect, useMemo, useState } from "react";
import { chunkPages, norm } from "../lib/text-client";

const KEY = "lunara-library-v1";
const TABS = ["Summary", "Ask", "Quiz", "Export"];

export default function StudyApp() {
  const [library, setLibrary] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [tab, setTab] = useState("Summary");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    try { const d = JSON.parse(localStorage.getItem(KEY) || "null"); if (d) { setLibrary(d.docs || []); setActiveId(d.activeId || null); } } catch {}
  }, []);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify({ docs: library, activeId })); }, [library, activeId]);

  const doc = library.find((d) => d.id === activeId) || null;
  const update = (patch) => setLibrary((L) => L.map((d) => (d.id === activeId ? { ...d, ...patch } : d)));
  const fullText = doc ? doc.pages.join("\n\n") : "";
  const chunks = useMemo(() => (doc ? chunkPages(doc.pages) : []), [doc]);

  async function addPDF(file) {
    setError(""); setBusy("Reading PDF…");
    try {
      const base64 = await new Promise((res, rej) => {
        const r = new FileReader();
        r.onload = () => res(String(r.result).split(",")[1]);
        r.onerror = () => rej(new Error("Could not read the file."));
        r.readAsDataURL(file);
      });
      const out = await post("/api/extract", { base64 });
      addDoc(file.name.replace(/\.pdf$/i, ""), out.pages);
    } catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  function addText(title, text) {
    const pages = [text];
    addDoc(title || "Pasted notes", pages);
  }
  function addDoc(title, pages) {
    const d = { id: String(Date.now()), title, pages, created: new Date().toISOString(), summary: null, quiz: null, qa: [] };
    setLibrary((L) => [d, ...L]); setActiveId(d.id); setTab("Summary");
  }
  function removeDoc(id) {
    setLibrary((L) => L.filter((d) => d.id !== id));
    if (activeId === id) setActiveId(null);
  }

  async function makeSummary() {
    setError(""); setBusy("Writing summary…");
    try { update({ summary: await post("/api/summary", { text: fullText }) }); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  async function makeQuiz() {
    setError(""); setBusy("Building quiz…");
    try { update({ quiz: (await post("/api/quiz", { text: fullText })).questions }); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  async function ask(question) {
    setError(""); setBusy("Searching your document…");
    try {
      const out = await post("/api/ask", { question, chunks });
      update({ qa: [{ question, ...out, at: new Date().toISOString() }, ...(doc.qa || [])] });
    } catch (e) { setError(e.message); } finally { setBusy(""); }
  }

  return (
    <>
      <header className="top">
        <a className="brand" href="/landing.html">LUNARA <span>AI</span></a>
        <span className="muted small">Turn documents into knowledge. Learn beyond limits.</span>
      </header>

      <div className="hero">
        <iframe className="hero3d" title="LUNARA 3D" src={`/hero3d.html?title=${encodeURIComponent(doc ? doc.title : "LUNARA AI")}&sub=${encodeURIComponent(doc ? "Your study space" : "Upload a document to begin")}`} />
      </div>

      <main className="wrap">
        <section className="card glass">
          <h2>Your documents</h2>
          <div className="row">
            <label className="btn primary">
              Upload PDF
              <input type="file" accept="application/pdf" hidden disabled={!!busy}
                onChange={(e) => e.target.files[0] && addPDF(e.target.files[0])} />
            </label>
            <PasteBox onAdd={addText} disabled={!!busy} />
          </div>
          {library.length > 0 && (
            <ul className="library">
              {library.map((d) => (
                <li key={d.id} className={d.id === activeId ? "active" : ""}>
                  <button className="link" onClick={() => setActiveId(d.id)}>{d.title}</button>
                  <span className="muted small">{d.pages.length} page{d.pages.length > 1 ? "s" : ""}</span>
                  <button className="link danger" onClick={() => removeDoc(d.id)}>Remove</button>
                </li>
              ))}
            </ul>
          )}
          {!library.length && <p className="muted">No documents yet. Upload a PDF or paste your notes to start.</p>}
        </section>

        {busy && <div className="status card glass">{busy}</div>}
        {error && <div className="status error card">{error}</div>}

        {doc && (
          <section className="card glass">
            <h2>{doc.title}</h2>
            <nav className="tabs">
              {TABS.map((t) => <button key={t} className={tab === t ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>)}
            </nav>

            {tab === "Summary" && (
              <Summary doc={doc} onMake={makeSummary} busy={!!busy} />
            )}
            {tab === "Ask" && <Ask doc={doc} onAsk={ask} busy={!!busy} />}
            {tab === "Quiz" && <Quiz doc={doc} onMake={makeQuiz} busy={!!busy} />}
            {tab === "Export" && <Export doc={doc} />}
          </section>
        )}
      </main>

      <footer className="foot muted small">LUNARA AI · Uploaded documents stay in this browser. Keys stay on the server.</footer>
    </>
  );
}

function Summary({ doc, onMake, busy }) {
  const s = doc.summary;
  return (
    <div>
      <button className="btn primary" disabled={busy} onClick={onMake}>{s ? "Regenerate summary" : "Create summary"}</button>
      {s && (
        <div className="stack">
          <h3>Overview</h3><p>{s.overview}</p>
          <h3>Five key takeaways</h3><ol>{(s.key_takeaways || []).map((x, i) => <li key={i}>{x}</li>)}</ol>
          <h3>Concepts</h3>{(s.concepts || []).map((c, i) => <p key={i}><b>{c.name}:</b> {c.explanation}</p>)}
          <h3>Definitions</h3>{(s.definitions || []).map((c, i) => <p key={i}><b>{c.term}:</b> {c.meaning}</p>)}
          <h3>Revision notes</h3><ul>{(s.revision_notes || []).map((x, i) => <li key={i}>{x}</li>)}</ul>
        </div>
      )}
    </div>
  );
}

function Ask({ doc, onAsk, busy }) {
  const [q, setQ] = useState("");
  return (
    <div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (q.trim()) { onAsk(q.trim()); setQ(""); } }}>
        <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask a question about this document" disabled={busy} />
        <button className="btn primary" disabled={busy || !q.trim()}>Ask</button>
      </form>
      <div className="stack">
        {(doc.qa || []).map((a, i) => (
          <div key={i} className="qa card">
            <p className="muted small">{a.question}</p>
            <p><b>{a.answer}</b></p>
            {a.quote && <blockquote>“{a.quote}” <span className="muted small">— page {a.page}</span></blockquote>}
          </div>
        ))}
      </div>
    </div>
  );
}

function Quiz({ doc, onMake, busy }) {
  const [picked, setPicked] = useState({});
  const qs = doc.quiz;
  return (
    <div>
      <button className="btn primary" disabled={busy} onClick={() => { setPicked({}); onMake(); }}>{qs ? "New quiz" : "Create 5-question quiz"}</button>
      {qs && qs.map((q, i) => (
        <div key={i} className="card qa">
          <p><b>{i + 1}. {q.question}</b></p>
          {q.options.map((o, j) => {
            const done = picked[i] !== undefined;
            const cls = !done ? "opt" : j === q.answer_index ? "opt right" : picked[i] === j ? "opt wrong" : "opt";
            return <button key={j} className={cls} onClick={() => setPicked({ ...picked, [i]: j })}>{o}</button>;
          })}
          {picked[i] !== undefined && (
            <p className="muted small">{picked[i] === q.answer_index ? "Correct. " : "Not quite. "}{q.explanation}
              <br />Source: “{q.source_quote}”</p>
          )}
        </div>
      ))}
    </div>
  );
}

function Export({ doc }) {
  function download() {
    const lines = [`# ${doc.title}`, ""];
    if (doc.summary) {
      lines.push("## Overview", doc.summary.overview || "", "", "## Key takeaways");
      (doc.summary.key_takeaways || []).forEach((x, i) => lines.push(`${i + 1}. ${x}`));
      lines.push("", "## Concepts");
      (doc.summary.concepts || []).forEach((c) => lines.push(`- **${c.name}:** ${c.explanation}`));
      lines.push("", "## Revision notes");
      (doc.summary.revision_notes || []).forEach((x) => lines.push(`- ${x}`));
      lines.push("");
    }
    if (doc.qa?.length) { lines.push("## Answers"); doc.qa.forEach((a) => lines.push(`- **Q:** ${a.question}\n  **A:** ${a.answer}${a.quote ? ` (page ${a.page}: "${a.quote}")` : ""}`)); lines.push(""); }
    if (doc.quiz) { lines.push("## Quiz"); doc.quiz.forEach((q, i) => { lines.push(`${i + 1}. ${q.question}`); q.options.forEach((o, j) => lines.push(`   ${String.fromCharCode(97 + j)}) ${o}${j === q.answer_index ? " ✓" : ""}`)); }); }
    const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `${doc.title}.md`; a.click();
  }
  return (
    <div>
      <p className="muted">Download the summary, answers and quiz as a Markdown file.</p>
      <button className="btn primary" onClick={download}>Download Markdown</button>
    </div>
  );
}

function PasteBox({ onAdd, disabled }) {
  const [t, setT] = useState("");
  return (
    <form className="paste" onSubmit={(e) => { e.preventDefault(); if (norm(t).length > 20) { onAdd("Pasted notes", t); setT(""); } }}>
      <textarea className="input" rows={2} value={t} onChange={(e) => setT(e.target.value)} placeholder="Or paste your notes here" disabled={disabled} />
      <button className="btn" disabled={disabled || norm(t).length <= 20}>Add notes</button>
    </form>
  );
}

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}
