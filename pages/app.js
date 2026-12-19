import { useEffect, useState } from "react";
import Head from "next/head";
import { norm } from "../lib/text-client";
import { loadWorkspace, saveWorkspace } from "../lib/storage";
const TABS = ["Overview", "Summary", "AI Tutor", "Quiz", "Flashcards", "Study plan", "Export"];

export default function StudyApp() {
  const [library, setLibrary] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [hydrated, setHydrated] = useState(false);
  const [tab, setTab] = useState("Overview");
  const [storageMode, setStorageMode] = useState("loading");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [planInput, setPlanInput] = useState("");

  useEffect(() => {
    let alive = true;
    loadWorkspace().then((saved) => {
      if (!alive) return;
      setLibrary(Array.isArray(saved.docs) ? saved.docs : []);
      setActiveId(saved.activeId || null);
      setHydrated(true);
    }).catch((e) => {
      if (!alive) return;
      setError(e.message || "Could not load your saved workspace.");
      setHydrated(true);
    });
    return () => { alive = false; };
  }, []);
  useEffect(() => {
    if (!hydrated) return;
    let alive = true;
    saveWorkspace({ docs: library, activeId }).then((mode) => {
      if (alive) setStorageMode(mode);
    }).catch((e) => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [library, activeId, hydrated]);

  const doc = library.find((d) => d.id === activeId) || null;
  const update = (patch) => setLibrary((L) => L.map((d) => (d.id === activeId ? { ...d, ...patch, updated: new Date().toISOString() } : d)));

  async function addPDF(file) {
    setError(""); setBusy("Reading PDF…");
    try {
      if (file.size > 3 * 1024 * 1024) throw new Error("This version supports PDFs up to 3 MB. Larger-file direct uploads are not configured yet.");
      const base64 = await new Promise((res, rej) => {
        const r = new FileReader();
        r.onload = () => res(String(r.result).split(",")[1]);
        r.onerror = () => rej(new Error("Could not read the file."));
        r.readAsDataURL(file);
      });
      const out = await post("/api/extract", { base64 });
      addDoc(file.name.replace(/\.pdf$/i, ""), out.pages, "pdf");
    } catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  function addText(title, text) {
    if (String(text || "").length > 900000) { setError("Pasted notes exceed the 900,000-character workspace limit. Split them into smaller sections."); return; }
    const pages = [text];
    addDoc(title || "Pasted notes", pages, "text");
  }
  function addDoc(title, pages, sourceType = "text") {
    setError("");
    const d = { id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, title, pages, sourceType, created: new Date().toISOString(), summary: null, quiz: null, qa: [], quizAttempts: [], tasks: [] };
    setLibrary((L) => [d, ...L]); setActiveId(d.id); setTab("Summary");
  }
  function removeDoc(id) {
    setLibrary((L) => L.filter((d) => d.id !== id));
    if (activeId === id) setActiveId(null);
  }

  async function makeSummary() {
    setError(""); setBusy("Writing summary…");
    try { update({ summary: await post("/api/summary", { pages: doc.pages }) }); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  async function makeQuiz() {
    setError(""); setBusy("Building quiz…");
    try { update({ quiz: (await post("/api/quiz", { pages: doc.pages, hasPageNumbers: doc.sourceType === "pdf" })).questions }); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  function saveQuizAttempt(score, total) {
    const attempt = { score, total, at: new Date().toISOString() };
    update({ quizAttempts: [attempt, ...(doc.quizAttempts || [])] });
  }

  function addTask() {
    const title = planInput.trim();
    if (!title) return;
    update({ tasks: [{ id: String(Date.now()), title, done: false, created: new Date().toISOString() }, ...(doc.tasks || [])] });
    setPlanInput("");
  }

  async function ask(question) {
    setError(""); setBusy("Searching your document…");
    try {
      const out = await post("/api/ask", { question, pages: doc.pages, hasPageNumbers: doc.sourceType === "pdf" });
      update({ qa: [{ question, ...out, at: new Date().toISOString() }, ...(doc.qa || [])] });
    } catch (e) { setError(e.message); } finally { setBusy(""); }
  }

  return (
    <>
      <Head><title>Study Workspace | LUNARA AI</title><meta name="robots" content="noindex" /></Head>
      <header className="top">
        <a className="brand" href="/" aria-label="LUNARA AI home">LUNARA <span>AI</span></a>
        <nav className="top-nav" aria-label="Main navigation">
          <button className={!doc ? "nav-link active" : "nav-link"} onClick={() => setActiveId(null)}>Dashboard</button>
          <button className="nav-link" onClick={() => document.getElementById("documents")?.scrollIntoView({ behavior: "smooth" })}>My documents</button>
          <a className="nav-link" href="/">Landing page</a>
          {doc && <button className="nav-link" onClick={() => setTab("AI Tutor")}>AI tutor</button>}
        </nav>
        <a className="btn top-action" href="#documents">Add document</a>
      </header>

      <div className="hero">
        <iframe className="hero3d" title="LUNARA 3D" src={`/hero3d.html?title=${encodeURIComponent(doc ? doc.title : "LUNARA AI")}&sub=${encodeURIComponent(doc ? "Your study space" : "Upload a document to begin")}`} />
      </div>

      <main className="wrap">
        {!doc && <Dashboard library={library} onOpen={(id) => { setActiveId(id); setTab("Overview"); }} />}
        <section className="card glass" id="documents">
          <div className="section-heading"><div><p className="eyebrow">YOUR LIBRARY</p><h2>Your documents</h2></div><span className="muted small">{library.length} saved</span></div>
          <div className="row">
            <label className="btn primary">
              Upload PDF
              <input type="file" accept="application/pdf" hidden disabled={!!busy}
                onChange={(e) => { const file = e.target.files?.[0]; if (file) addPDF(file); e.target.value = ""; }} />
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

        {busy && <div className="status card glass" role="status" aria-live="polite">{busy}</div>}
        {error && <div className="status error card" role="alert">{error}</div>}

        {doc && (
          <section className="card glass workspace-card">
            <div className="section-heading"><div><p className="eyebrow">STUDY WORKSPACE</p><h2>{doc.title}</h2><p className="muted small">{doc.sourceType === "pdf" ? "PDF document" : "Pasted notes"} · {doc.pages.length} page{doc.pages.length === 1 ? "" : "s"}</p></div><button className="btn" onClick={() => setActiveId(null)}>Back to dashboard</button></div>
            <nav className="tabs">
              {TABS.map((t) => <button key={t} className={tab === t ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>)}
            </nav>

            {tab === "Overview" && <Overview library={library} doc={doc} onTab={setTab} />}
            {tab === "Summary" && (
              <Summary doc={doc} onMake={makeSummary} busy={!!busy} />
            )}
            {tab === "AI Tutor" && <Ask doc={doc} onAsk={ask} busy={!!busy} />}
            {tab === "Quiz" && <Quiz doc={doc} onMake={makeQuiz} onComplete={saveQuizAttempt} busy={!!busy} />}
            {tab === "Flashcards" && <Flashcards doc={doc} onTab={setTab} />}
            {tab === "Study plan" && <StudyPlan doc={doc} value={planInput} onChange={setPlanInput} onAdd={addTask} onToggle={(id) => update({ tasks: (doc.tasks || []).map((t) => t.id === id ? { ...t, done: !t.done } : t) })} onDelete={(id) => update({ tasks: (doc.tasks || []).filter((t) => t.id !== id) })} />}
            {tab === "Export" && <Export doc={doc} />}
          </section>
        )}
      </main>

      <footer className="foot muted small">LUNARA AI · Your documents and progress are stored locally in this browser. AI keys stay on the server. {storageMode === "localstorage" ? "Compatibility storage mode is active." : ""}</footer>
    </>
  );
}

function Dashboard({ library, onOpen }) {
  const attempts = library.flatMap((d) => d.quizAttempts || []);
  const questions = library.reduce((n, d) => n + (d.qa || []).length, 0);
  const average = attempts.length ? Math.round(attempts.reduce((n, a) => n + (a.score / Math.max(a.total, 1)) * 100, 0) / attempts.length) : null;
  const recent = [...library].sort((a, b) => new Date(b.updated || b.created || 0) - new Date(a.updated || a.created || 0)).slice(0, 4);
  return <section className="dashboard-intro">
    <div className="welcome"><div><p className="eyebrow">YOUR LEARNING SPACE</p><h1>Welcome back to <span>LUNARA.</span></h1><p className="muted">A quieter place to understand, practise and remember what you learn.</p></div><div className="welcome-orbit" aria-hidden="true"><span>✦</span></div></div>
    <div className="stats-grid">
      <Stat label="Documents" value={library.length} /><Stat label="Questions asked" value={questions} /><Stat label="Quiz attempts" value={attempts.length} /><Stat label="Average score" value={average === null ? "—" : `${average}%`} />
    </div>
    <div className="dashboard-columns">
      <div className="card inset"><div className="section-heading"><div><p className="eyebrow">PICK UP WHERE YOU LEFT OFF</p><h3>Recent documents</h3></div></div>
        {recent.length ? <div className="recent-list">{recent.map((d) => <button className="recent-item" key={d.id} onClick={() => onOpen(d.id)}><span className="doc-mark">{d.sourceType === "pdf" ? "PDF" : "TXT"}</span><span className="recent-copy"><b>{d.title}</b><small className="muted">{d.pages?.length || 0} pages · {d.summary ? "Summary ready" : "Ready to study"}</small></span><span className="recent-arrow">↗</span></button>)}</div> : <div className="empty-state"><span className="empty-icon">✧</span><b>Your study space is ready.</b><p className="muted">Upload your first PDF or paste notes below. LUNARA will turn them into a workspace.</p></div>}
      </div>
      <div className="card inset quick-card"><p className="eyebrow">QUICK START</p><h3>Make learning active.</h3><p className="muted">Add a document to create a grounded summary, ask questions and practise with quizzes and flashcards.</p><a className="btn primary" href="#documents">Add your first document</a><div className="quick-feature"><span>01</span><div><b>Understand</b><small className="muted">Summaries and key concepts</small></div></div><div className="quick-feature"><span>02</span><div><b>Explore</b><small className="muted">Answers grounded in your source</small></div></div><div className="quick-feature"><span>03</span><div><b>Remember</b><small className="muted">Quizzes, flashcards and study plans</small></div></div></div>
    </div>
  </section>;
}

function Overview({ library, doc, onTab }) {
  const attempts = library.flatMap((d) => d.quizAttempts || []);
  const answered = library.reduce((n, d) => n + (d.qa || []).length, 0);
  const average = attempts.length ? Math.round(attempts.reduce((n, a) => n + (a.score / Math.max(a.total, 1)) * 100, 0) / attempts.length) : null;
  const tasks = doc.tasks || [];
  const complete = tasks.filter((t) => t.done).length;
  return <div className="stack">
    <p className="muted">Your personal learning snapshot. Progress is saved in this browser on this device.</p>
    <div className="stats-grid">
      <Stat label="Documents" value={library.length} />
      <Stat label="Questions asked" value={answered} />
      <Stat label="Quiz attempts" value={attempts.length} />
      <Stat label="Average quiz score" value={average === null ? "—" : `${average}%`} />
    </div>
    <div className="card inset">
      <h3>Continue learning</h3>
      <p><b>{doc.title}</b></p>
      <p className="muted small">{doc.pages.length} page{doc.pages.length === 1 ? "" : "s"} · {tasks.length ? `${complete}/${tasks.length} study tasks completed` : "No study tasks yet"}</p>
      <div className="row">
        <button className="btn primary" onClick={() => onTab(doc.summary ? "Flashcards" : "Summary")}>{doc.summary ? "Review flashcards" : "Create a summary"}</button>
        <button className="btn" onClick={() => onTab("Study plan")}>Open study plan</button>
      </div>
    </div>
    {attempts.length > 0 && <div><h3>Recent quiz activity</h3>{attempts.slice(0, 4).map((a, i) => <p className="muted small" key={i}>{new Date(a.at).toLocaleString()} · {a.score}/{a.total} correct</p>)}</div>}
  </div>;
}

function Stat({ label, value }) { return <div className="stat"><span className="muted small">{label}</span><strong>{value}</strong></div>; }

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
            {a.quote && <blockquote>“{a.quote}” {a.page ? <span className="muted small">— page {a.page}</span> : <span className="muted small">— pasted notes</span>}</blockquote>}
          </div>
        ))}
      </div>
    </div>
  );
}

function Quiz({ doc, onMake, onComplete, busy }) {
  const [picked, setPicked] = useState({});
  const [submitted, setSubmitted] = useState(false);
  const qs = doc.quiz;
  const score = qs ? qs.reduce((n, q, i) => n + (picked[i] === q.answer_index ? 1 : 0), 0) : 0;
  function submitQuiz() { if (qs && Object.keys(picked).length === qs.length && !submitted) { setSubmitted(true); onComplete(score, qs.length); } }
  return (
    <div>
      <button className="btn primary" disabled={busy} onClick={() => { setPicked({}); setSubmitted(false); onMake(); }}>{qs ? "New quiz" : "Create 5-question quiz"}</button>
      {qs && qs.map((q, i) => (
        <div key={i} className="card qa">
          <p><b>{i + 1}. {q.question}</b></p>
          {q.options.map((o, j) => {
            const done = picked[i] !== undefined;
            const cls = !submitted ? (picked[i] === j ? "opt selected" : "opt") : j === q.answer_index ? "opt right" : picked[i] === j ? "opt wrong" : "opt";
            return <button key={j} className={cls} disabled={submitted} onClick={() => setPicked({ ...picked, [i]: j })}>{o}</button>;
          })}
          {submitted && (
            <p className="muted small">{picked[i] === q.answer_index ? "Correct. " : "Not quite. "}{q.explanation}
              <br />Source: “{q.source_quote}”{q.page ? ` · page ${q.page}` : ""}</p>
          )}
        </div>
      ))}
      {qs && <div className="quiz-submit"><p className="muted small">{Object.keys(picked).length} of {qs.length} answered</p><button className="btn primary" disabled={submitted || Object.keys(picked).length !== qs.length} onClick={submitQuiz}>Submit quiz</button>{submitted && <h3>Your score: {score}/{qs.length} ({Math.round(score / qs.length * 100)}%)</h3>}</div>}
    </div>
  );
}

function Flashcards({ doc, onTab }) {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const cards = [ ...(doc.summary?.definitions || []).map((x) => ({ front: x.term, back: x.meaning })), ...(doc.summary?.concepts || []).map((x) => ({ front: x.name, back: x.explanation })) ];
  if (!cards.length) return <div><p>Create a document summary first. LUNARA will turn its concepts and definitions into review cards.</p><button className="btn primary" onClick={() => onTab("Summary")}>Go to Summary</button></div>;
  const card = cards[index % cards.length];
  return <div className="flash-wrap"><p className="muted small">Card {index + 1} of {cards.length} · Tap the card to reveal the answer</p><button className={`flashcard ${flipped ? "flipped" : ""}`} onClick={() => setFlipped(!flipped)}><span className="flash-label">{flipped ? "EXPLANATION" : "CONCEPT / TERM"}</span><strong>{flipped ? card.back : card.front}</strong><span className="flash-hint">{flipped ? "Tap to see term" : "Tap to reveal"}</span></button><div className="row"><button className="btn" onClick={() => { setIndex((index - 1 + cards.length) % cards.length); setFlipped(false); }}>Previous</button><button className="btn primary" onClick={() => { setIndex((index + 1) % cards.length); setFlipped(false); }}>Next card</button></div></div>;
}

function StudyPlan({ doc, value, onChange, onAdd, onToggle, onDelete }) {
  const tasks = doc.tasks || [];
  return <div><p className="muted">Create a lightweight checklist for this document. Your plan stays in this browser.</p><form className="row" onSubmit={(e) => { e.preventDefault(); onAdd(); }}><input className="input" value={value} onChange={(e) => onChange(e.target.value)} placeholder="e.g. Review chapter 2 for 20 minutes"/><button className="btn primary" disabled={!value.trim()}>Add task</button></form>{tasks.length ? <div className="task-list">{tasks.map((t) => <div className="task" key={t.id}><label><input type="checkbox" checked={t.done} onChange={() => onToggle(t.id)}/><span className={t.done ? "task-done" : ""}>{t.title}</span></label><button className="link danger" onClick={() => onDelete(t.id)}>Remove</button></div>)}</div> : <p className="muted">No tasks yet. Add one small study action to get started.</p>}</div>;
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
    if (doc.tasks?.length) { lines.push("", "## Study plan"); doc.tasks.forEach((t) => lines.push(`- [${t.done ? "x" : " "}] ${t.title}`)); }
    if (doc.quizAttempts?.length) { lines.push("", "## Quiz history"); doc.quizAttempts.forEach((a) => lines.push(`- ${a.score}/${a.total} (${Math.round(a.score / Math.max(a.total, 1) * 100)}%) · ${a.at}`)); }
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
