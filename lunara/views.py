"""Streamlit views for every LUNARA page. Business logic lives in the service modules."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime

import streamlit as st

from lunara import db
from lunara.config import get_settings
from lunara.errors import LunaraError
from lunara.exports import (answer_key_md, explanations_md, key_points_md, qa_history_md, quiz_md, summary_md)
from lunara.llm import active_provider, available_providers
from lunara.pdf_processing import chunk_document, extract_pdf, text_to_pages, validate_upload
from lunara.services import (answer_question, generate_quiz, generate_summary, grade_quiz, simplify_passage)
from lunara.theme import hero_html, logo_html

log = logging.getLogger("lunara")

PAGES = ["Dashboard", "My Library", "Document Workspace", "Ask LUNARA", "AI Summaries",
         "Practice Quizzes", "Learning Progress", "Export Center", "Settings"]

TAGLINE = "Turn documents into knowledge. Learn beyond limits."


# ---------- shared helpers ----------

WORKSPACE_PARAM = "ws"


def owner_id() -> str:
    """Workspace id that scopes every document, summary, quiz and chat record.

    LUNARA has no accounts yet. The workspace token is kept in the page URL (?ws=...),
    so refreshing the browser keeps your library. Anyone holding the full link can
    open that workspace, so treat the link like a password and do not share it.
    """
    if "owner_id" in st.session_state:
        return st.session_state["owner_id"]
    token = st.query_params.get(WORKSPACE_PARAM)
    if not token or not (16 <= len(token) <= 64) or not token.isalnum():
        token = uuid.uuid4().hex
        st.query_params[WORKSPACE_PARAM] = token
    st.session_state["owner_id"] = token
    return token


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return iso


def show_error(exc: Exception) -> None:
    if isinstance(exc, LunaraError):
        st.error(exc.user_message)
        if exc.detail:
            log.info("LUNARA error detail: %s", exc.detail)
    else:
        log.exception("Unexpected error")
        st.error("Something went wrong. Please try again. If it continues, check the server logs.")


def current_doc() -> dict | None:
    doc_id = st.session_state.get("doc_id")
    if not doc_id:
        return None
    doc = db.get_document(owner_id(), doc_id)
    if doc is None:
        st.session_state.pop("doc_id", None)
    return doc


def select_doc(doc_id: str) -> None:
    st.session_state["doc_id"] = doc_id
    db.touch_document(owner_id(), doc_id)


def go(page: str) -> None:
    """Navigate. Call only from an on_click callback (the nav widget is already rendered)."""
    st.session_state["nav"] = page


def _go_library_upload() -> None:
    st.session_state["show_upload"] = True
    go("My Library")


def doc_picker(key: str = "picker") -> dict | None:
    docs = db.list_documents(owner_id())
    if not docs:
        st.info("No documents yet. Upload a PDF or paste text to get started.")
        st.button("Upload a document", type="primary", key=f"{key}_upload", on_click=_go_library_upload)
        return None
    ids = [d["id"] for d in docs]
    labels = {d["id"]: d["title"] for d in docs}
    current = st.session_state.get("doc_id")
    idx = ids.index(current) if current in ids else 0
    chosen = st.selectbox("Document", ids, index=idx, format_func=lambda i: labels[i], key=key)
    if chosen != current:
        select_doc(chosen)
    return db.get_document(owner_id(), chosen)


@st.cache_data(show_spinner=False, max_entries=32)
def _cached_chunks(doc_id: str):
    return db.load_chunks(doc_id)


def doc_chunks(doc_id: str):
    return _cached_chunks(doc_id)


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="eyebrow">LUNARA</div><h1>{title}</h1>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<p class="muted">{subtitle}</p>', unsafe_allow_html=True)
    st.markdown('<div class="iridescent"></div>', unsafe_allow_html=True)


# ---------- upload ----------

def process_upload(file_name: str | None, data: bytes | None, text: str | None, title: str) -> str:
    settings = get_settings()
    if data is not None:
        validate_upload(data, file_name or "document.pdf", settings)
        extracted = extract_pdf(data, settings)
        source_type = "pdf"
        name = file_name or "document.pdf"
    else:
        extracted = text_to_pages(text or "", settings)
        source_type = "text"
        name = "Pasted text"
    chunks = chunk_document(extracted, settings)
    doc_title = (title or "").strip() or (name.rsplit(".", 1)[0] if source_type == "pdf" else "Pasted notes")
    doc_id = db.save_document(owner_id(), doc_title[:120], name, source_type, extracted, chunks,
                              raw_pdf=data)
    return doc_id


def upload_panel(key_prefix: str = "up", on_done_page: str = "Document Workspace") -> None:
    settings = get_settings()
    tab_pdf, tab_text = st.tabs(["Upload a PDF", "Paste text"])
    with tab_pdf:
        st.markdown(
            f'<p class="muted">PDF files up to {settings.max_upload_mb} MB and {settings.max_pages} pages. '
            "Text is extracted from the PDF itself; scanned pages need OCR first.</p>",
            unsafe_allow_html=True)
        with st.form(f"{key_prefix}_pdf", clear_on_submit=False, border=False):
            up = st.file_uploader("Drag and drop a PDF, or browse", type=["pdf"], key=f"{key_prefix}_file",
                                  help="Only PDF files are accepted. Files are stored on this server only.")
            title = st.text_input("Title (optional)", key=f"{key_prefix}_pdf_title", max_chars=120)
            submitted = st.form_submit_button("Process document", type="primary")
        if submitted:
            if up is None:
                st.error("Choose a PDF file first.")
            else:
                try:
                    with st.spinner("Reading pages, normalizing text and building the index..."):
                        new_id = process_upload(up.name, up.getvalue(), None, title)
                    select_doc(new_id)
                    st.success("Document processed. It is ready for summaries, questions and quizzes.")
                    st.button("Open workspace", key=f"{key_prefix}_open_pdf", type="primary",
                              on_click=go, args=(on_done_page,))
                except Exception as exc:  # noqa: BLE001 - shown to the user
                    show_error(exc)
    with tab_text:
        with st.form(f"{key_prefix}_text", clear_on_submit=False, border=False):
            title = st.text_input("Title", key=f"{key_prefix}_text_title", max_chars=120)
            text = st.text_area("Paste your notes", height=220, key=f"{key_prefix}_text_body",
                                placeholder="Paste lecture notes or article text here...")
            submitted = st.form_submit_button("Process notes", type="primary")
        if submitted:
            try:
                with st.spinner("Preparing your notes..."):
                    new_id = process_upload(None, None, text, title)
                select_doc(new_id)
                st.success("Notes processed. Pasted text has no page numbers, so answers will show "
                           "\"Page not available\".")
                st.button("Open workspace", key=f"{key_prefix}_open_text", type="primary",
                          on_click=go, args=(on_done_page,))
            except Exception as exc:  # noqa: BLE001
                show_error(exc)


# ---------- dashboard ----------

def render_welcome() -> None:
    st.markdown(logo_html(48), unsafe_allow_html=True)
    st.markdown(hero_html("Your knowledge, illuminated.",
                          "Transform your documents into summaries, trusted answers, and personalized practice sessions."),
                unsafe_allow_html=True)
    st.markdown('<div class="iridescent"></div>', unsafe_allow_html=True)
    st.markdown('<div class="eyebrow" id="upload">Start here</div>', unsafe_allow_html=True)
    st.markdown("### Upload your first document")
    upload_panel(key_prefix="welcome")

    c1, c2, c3 = st.columns(3)
    features = [
        ("Smart summaries", "Overview, five key takeaways, concepts, definitions, facts and revision notes."),
        ("Source-verified answers", "Each answer shows the exact passage from your document and its page."),
        ("Practice quizzes", "Five multiple-choice questions built only from your document, with explanations."),
    ]
    for col, (t, d) in zip((c1, c2, c3), features):
        col.markdown(f'<div class="card"><h3>{t}</h3><p class="muted">{d}</p></div>', unsafe_allow_html=True)

    with st.expander("How source verification works"):
        st.markdown(
            "LUNARA retrieves the passages most relevant to your question and asks the AI to answer from them. "
            "Every quotation it returns is checked against the text extracted from your PDF. A quotation that "
            "cannot be found in your document is discarded, and if no verified evidence remains the answer is "
            "shown as **Not found in the uploaded document.** AI explanations are labelled separately from "
            "original quotations. AI can still make mistakes, so check important points against the source.")
    with st.expander("Privacy and document security"):
        st.markdown(
            "- Documents are stored on the LUNARA server in a local database and file folder, and are only "
            "visible in your workspace.\n"
            "- Text is sent to the AI provider you configure only to produce a summary, answer or quiz.\n"
            "- Your document text is not written to application logs.\n"
            "- You can delete any document, and all of its summaries, quizzes and chat history, at any time "
            "from My Library or Settings.\n"
            + (f"- Documents are deleted automatically {get_settings().retention_days} days after upload.\n"
               if get_settings().retention_days > 0 else "- Documents are kept until you delete them.\n") +
            "- There are no user accounts yet. Your workspace is identified by the `?ws=` token in the page "
            "address. Keep that link private: anyone who has it can open your workspace.")


def page_dashboard() -> None:
    uid = owner_id()
    docs = db.list_documents(uid)
    if not docs:
        render_welcome()
        return

    stats = db.document_stats(uid)
    st.markdown(hero_html("Welcome to LUNARA.",
                          "Keep going. Small, consistent sessions build lasting understanding.",
                          eyebrow="Dashboard"), unsafe_allow_html=True)
    st.markdown('<div class="iridescent"></div>', unsafe_allow_html=True)
    top = st.columns([3, 1])
    top[0].markdown(f'<p class="muted">{TAGLINE}</p>', unsafe_allow_html=True)
    top[1].button("Upload document", type="primary", use_container_width=True, on_click=_go_library_upload)

    cols = st.columns(4)
    values = [
        ("Total documents", stats["total_documents"]),
        ("Documents processed", stats["processed_documents"]),
        ("Quizzes completed", stats["quizzes_completed"]),
        ("Average quiz score", f"{stats['average_quiz_score']:.0f}%" if stats["average_quiz_score"] is not None else "—"),
    ]
    for col, (label, val) in zip(cols, values):
        col.markdown(f'<div class="card"><div class="stat">{val}</div><div class="stat-label">{label}</div></div>',
                     unsafe_allow_html=True)

    st.markdown("### Quick actions")
    qa = st.columns(4)
    actions = [("Upload a PDF", "My Library"), ("Ask a document", "Ask LUNARA"),
               ("Generate a summary", "AI Summaries"), ("Create a practice quiz", "Practice Quizzes")]
    for col, (label, target) in zip(qa, actions):
        col.button(label, key=f"qa_{target}", use_container_width=True, on_click=go, args=(target,))

    left, right = st.columns([3, 2])
    with left:
        st.markdown("### Continue learning")
        recent = sorted(docs, key=lambda d: d["last_opened_at"] or d["created_at"], reverse=True)[:4]
        for d in recent:
            c1, c2 = st.columns([4, 1])
            c1.markdown(
                f'<div class="card"><div class="doc-title">{d["title"]}</div>'
                f'<p class="badge-note">{d["page_count"] or "Pasted text"} '
                f'{"pages" if d["page_count"] else ""} · uploaded {fmt_date(d["created_at"])}</p></div>',
                unsafe_allow_html=True)
            c2.button("Open", key=f"cont_{d['id']}", on_click=_open_workspace, args=(d["id"],))
    with right:
        st.markdown("### Recent activity")
        acts = db.list_activity(uid, limit=8)
        if not acts:
            st.markdown('<p class="muted">Your activity will appear here as you study.</p>', unsafe_allow_html=True)
        for a in acts:
            st.markdown(f'<p class="muted">{_activity_label(a)} · {fmt_date(a["created_at"])}</p>',
                        unsafe_allow_html=True)


def _open_workspace(doc_id: str) -> None:
    select_doc(doc_id)
    go("Document Workspace")


def _activity_label(a: dict) -> str:
    title = a.get("title") or "a document"
    kind = a["kind"]
    return {
        "upload": f"Uploaded **{title}**",
        "summary": f"Generated a summary for **{title}**",
        "question": f"Asked a question about **{title}**",
        "quiz_completed": f"Completed a quiz on **{title}** ({a.get('detail') or ''})",
        "export": f"Exported material from **{title}**",
    }.get(kind, kind)


# ---------- library ----------

LIBRARY_FILTERS = ["All", "Ready", "With summary", "With quiz"]


def page_library() -> None:
    page_header("My Library", "Every document you have uploaded, with its status and generated material.")
    with st.expander("Upload a new document", expanded=st.session_state.pop("show_upload", False)
                     or not db.list_documents(owner_id())):
        upload_panel(key_prefix="lib", on_done_page="Document Workspace")
    docs = db.list_documents(owner_id())
    if not docs:
        st.info("Your library is empty. Upload a PDF or paste notes to begin.")
        return

    enriched = []
    for d in docs:
        d["_summary"] = db.get_summary(d["id"]) is not None
        d["_quiz"] = db.latest_quiz(d["id"]) is not None
        enriched.append(d)

    st.markdown('<div class="filter-label">Show</div>', unsafe_allow_html=True)
    choice = st.radio("Filter documents", LIBRARY_FILTERS, horizontal=True, key="lib_filter",
                      label_visibility="collapsed")
    shown = [d for d in enriched if _matches(d, choice)]
    st.markdown(f'<p class="muted">{len(shown)} of {len(enriched)} document(s)</p>', unsafe_allow_html=True)
    if not shown:
        st.markdown('<div class="card"><p class="muted">Nothing matches this filter yet. Generate a summary or '
                    "quiz from a document to see it here.</p></div>", unsafe_allow_html=True)
        return

    for row_start in range(0, len(shown), 2):
        cols = st.columns(2)
        for col, d in zip(cols, shown[row_start:row_start + 2]):
            with col:
                _doc_card(d)


def _matches(d: dict, choice: str) -> bool:
    return {"All": True, "Ready": d["status"] == "ready", "With summary": d["_summary"],
            "With quiz": d["_quiz"]}.get(choice, True)


def _doc_card(d: dict) -> None:
    kind = "PDF" if d["source_type"] == "pdf" else "Notes"
    pages = f'{d["page_count"]} pages' if d["page_count"] else "No page numbers"
    chips = (f'<span class="tag ok">Ready</span>'
             f'<span class="tag">{"Summary" if d["_summary"] else "No summary"}</span>'
             f'<span class="tag">{"Quiz" if d["_quiz"] else "No quiz"}</span>')
    st.markdown(
        f'<article class="card doc-card" aria-label="{d["title"]}">'
        f'<span class="doc-index">{kind}</span>'
        f'<div class="doc-title">{d["title"]}</div>'
        f'<p class="doc-meta">{pages} · uploaded {fmt_date(d["created_at"])}</p>{chips}</article>',
        unsafe_allow_html=True)
    c1, c2 = st.columns([1, 1])
    c1.button("Open", key=f"lib_open_{d['id']}", type="primary", use_container_width=True,
              on_click=_open_workspace, args=(d["id"],))
    with c2:
        with st.popover("Delete", use_container_width=True):
            st.write(f"Delete **{d['title']}** and all of its summaries, quizzes, and chat history? "
                     "This cannot be undone.")
            st.button("Yes, delete permanently", key=f"del_{d['id']}", type="primary",
                      on_click=_delete_doc, args=(d["id"],))


def _delete_doc(doc_id: str) -> None:
    db.delete_document(owner_id(), doc_id)
    if st.session_state.get("doc_id") == doc_id:
        st.session_state.pop("doc_id", None)
    _cached_chunks.clear()


# ---------- summary ----------

def render_summary(doc: dict) -> None:
    uid = owner_id()
    record = db.get_summary(doc["id"])
    c1, c2 = st.columns([1, 1])
    label = "Regenerate summary" if record else "Generate summary"
    if c1.button(label, type="primary", key=f"sum_gen_{doc['id']}", use_container_width=True):
        try:
            with st.spinner("Reading the document and writing your summary..."):
                content = generate_summary(doc["title"], doc_chunks(doc["id"]))
                db.save_summary(uid, doc["id"], content)
            record = db.get_summary(doc["id"])
            st.toast("Summary ready")
        except Exception as exc:  # noqa: BLE001
            show_error(exc)
            return
    if record is None:
        st.markdown('<div class="card"><p class="muted">No summary yet. Generate one to see an overview, five '
                    "key takeaways, concepts, definitions, facts, a simplified explanation and revision notes."
                    "</p></div>", unsafe_allow_html=True)
        return
    s = record["content"]
    c2.download_button("Export summary (Markdown)", summary_md(doc["title"], s),
                       file_name=_fname(doc["title"], "summary"), mime="text/markdown",
                       key=f"sum_dl_{doc['id']}", use_container_width=True,
                       on_click=_log_export, args=(uid, doc["id"]))
    st.caption(f"Generated {fmt_date(record['created_at'])}")
    _section("Overview", s["overview"])
    with st.expander("Five key takeaways", expanded=True):
        for i, t in enumerate(s["key_takeaways"], 1):
            st.markdown(f"**{i}.** {t}")
        st.code("\n".join(f"{i}. {t}" for i, t in enumerate(s["key_takeaways"], 1)), language=None)
    with st.expander("Important concepts"):
        for c in s["important_concepts"]:
            st.markdown(f"**{c['name']}** — {c['explanation']}")
    with st.expander("Definitions"):
        for d in s["definitions"]:
            st.markdown(f"**{d['term']}**: {d['definition']}")
    with st.expander("Important facts"):
        for f in s["important_facts"]:
            st.markdown(f"- {f}")
    with st.expander("Simplified explanation"):
        st.markdown(s["simplified_explanation"] or "_Not generated._")
    with st.expander("Revision notes"):
        for n in s["revision_notes"]:
            st.markdown(f"- {n}")


def _section(title: str, body: str) -> None:
    st.markdown(f"#### {title}")
    st.markdown(body)


def _fname(title: str, kind: str) -> str:
    safe = "".join(ch if ch.isalnum() else "-" for ch in title).strip("-").lower()[:50] or "document"
    return f"lunara-{safe}-{kind}.md"


def _log_export(uid: str, doc_id: str) -> None:
    db.log_activity(uid, "export", doc_id, None)


def page_summaries() -> None:
    page_header("AI Summaries", "Structured study summaries for each document. Regenerate at any time.")
    doc = doc_picker("sum_picker")
    if doc is None:
        return
    render_summary(doc)


# ---------- key points ----------

def render_key_points(doc: dict) -> None:
    record = db.get_summary(doc["id"])
    if record is None:
        st.info("Key points are created with the summary. Generate the summary first.")
        if st.button("Generate summary", key=f"kp_gen_{doc['id']}", type="primary"):
            try:
                with st.spinner("Finding the five most important points..."):
                    db.save_summary(owner_id(), doc["id"], generate_summary(doc["title"], doc_chunks(doc["id"])))
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                show_error(exc)
        return
    points = record["content"]["key_takeaways"]
    for i, p in enumerate(points, 1):
        st.markdown(f'<div class="card"><span class="stat" style="font-size:1.2rem;color:#BCA8EF">{i:02d}</span>'
                    f'&nbsp;&nbsp;{p}</div>', unsafe_allow_html=True)
    st.download_button("Export key points (Markdown)", key_points_md(doc["title"], points),
                       file_name=_fname(doc["title"], "key-points"), mime="text/markdown",
                       key=f"kp_dl_{doc['id']}", on_click=_log_export, args=(owner_id(), doc["id"]))


# ---------- ask ----------

def render_chat(doc: dict) -> None:
    uid = owner_id()
    history = db.list_chat(uid, doc["id"])
    if not history:
        st.markdown('<p class="muted">Ask anything about this document. Try: "What are the main topics in this '
                    'chapter?", "Define the main terminology", or "Give me a short explanation of page 5."</p>',
                    unsafe_allow_html=True)
    for m in history:
        if m["role"] == "user":
            with st.chat_message("user"):
                st.markdown(m["content"])
        else:
            _render_answer(m["content"])

    with st.form(f"ask_{doc['id']}", clear_on_submit=True, border=False):
        q = st.text_area("Your question", height=80, max_chars=600, key=f"q_{doc['id']}",
                         placeholder="Ask a question about this document...")
        go_btn = st.form_submit_button("Ask LUNARA", type="primary")
    if go_btn and q.strip():
        db.add_chat_message(uid, doc["id"], "user", q.strip())
        try:
            with st.spinner("Searching your document for supporting passages..."):
                result = answer_question(q.strip(), doc_chunks(doc["id"]))
            db.add_chat_message(uid, doc["id"], "assistant", _json(result))
            db.log_activity(uid, "question", doc["id"], None)
        except Exception as exc:  # noqa: BLE001
            db.add_chat_message(uid, doc["id"], "assistant", _json(
                {"status": "error", "direct_answer": _friendly(exc), "simple_explanation": "", "evidence": []}))
        st.rerun()
    if history and st.button("Clear chat", key=f"clr_{doc['id']}"):
        with db.connect() as c:
            c.execute("DELETE FROM chat_messages WHERE doc_id=? AND owner_id=?", (doc["id"], uid))
        st.rerun()


def _json(obj) -> str:
    import json
    return json.dumps(obj)


def _friendly(exc: Exception) -> str:
    return exc.user_message if isinstance(exc, LunaraError) else "Something went wrong. Please ask again."


def _render_answer(a: dict) -> None:
    with st.chat_message("assistant"):
        if a.get("status") == "not_found":
            st.markdown('<span class="tag warn">Not found</span>', unsafe_allow_html=True)
            st.markdown("**Not found in the uploaded document.**")
            return
        if a.get("status") == "error":
            st.error(a["direct_answer"])
            return
        st.markdown('<div class="ai-label">Direct answer · AI-generated</div>', unsafe_allow_html=True)
        st.markdown(a["direct_answer"])
        if a.get("simple_explanation"):
            st.markdown('<div class="ai-label">Simple explanation · AI-generated</div>', unsafe_allow_html=True)
            st.markdown(a["simple_explanation"])
        st.markdown('<div class="ai-label">Source evidence · original quotation from your document</div>',
                    unsafe_allow_html=True)
        for ev in a.get("evidence", []):
            page = f"Page {ev['page']}" if ev.get("page") else "Page not available"
            st.markdown(f'<div class="quote">"{ev["quote"]}"</div><p class="badge-note">{page}</p>',
                        unsafe_allow_html=True)
            with st.expander("View source"):
                st.markdown(f"**{page}**")
                st.text(ev["passage"])


def page_ask() -> None:
    page_header("Ask LUNARA", "Answers come from your document, with the original quotation behind each one.")
    doc = doc_picker("ask_picker")
    if doc is None:
        return
    st.markdown(f'<p class="badge-note">Asking about: <b>{doc["title"]}</b></p>', unsafe_allow_html=True)
    render_chat(doc)


# ---------- quiz ----------

def render_quiz(doc: dict) -> None:
    uid = owner_id()
    quiz = db.latest_quiz(doc["id"])
    btn = "Generate a new quiz" if quiz else "Generate practice quiz"
    if st.button(btn, type="primary", key=f"quiz_gen_{doc['id']}"):
        try:
            with st.spinner("Writing five questions from your document..."):
                qs = generate_quiz(doc_chunks(doc["id"]))
                db.save_quiz(uid, doc["id"], qs)
            quiz = db.latest_quiz(doc["id"])
            _reset_quiz_state(quiz["id"], len(quiz["questions"]))
        except Exception as exc:  # noqa: BLE001
            show_error(exc)
            return
    if quiz is None:
        st.markdown('<div class="card"><p class="muted">Generate a five-question quiz. Every question is built from '
                    "passages in this document and includes the source quotation.</p></div>",
                    unsafe_allow_html=True)
        return

    qid = quiz["id"]
    questions = quiz["questions"]
    state = st.session_state.setdefault(f"quiz_{qid}", {"answers": [None] * len(questions), "idx": 0,
                                                        "submitted": False, "saved": False})
    if state["submitted"]:
        _render_quiz_results(doc, quiz, state)
        return

    idx = state["idx"]
    st.progress((idx + 1) / len(questions), text=f"Question {idx + 1} of {len(questions)}")
    nav = st.columns(len(questions))
    for i, col in enumerate(nav):
        answered = state["answers"][i] is not None
        col.button(f"{i + 1}{' ✓' if answered else ''}", key=f"qnav_{qid}_{i}", use_container_width=True,
                   type="primary" if i == idx else "secondary",
                   on_click=_set_idx, args=(qid, i))

    q = questions[idx]
    st.markdown(f'<div class="card"><div class="ai-label">Question {idx + 1}</div>'
                f'<h3>{q["question"]}</h3></div>', unsafe_allow_html=True)
    key = f"opt_{qid}_{idx}"
    current = state["answers"][idx]
    st.radio("Choose one answer", options=list(range(4)), index=current, key=key,
             format_func=lambda j: f"{'ABCD'[j]}.  {q['options'][j]}", label_visibility="collapsed",
             on_change=_save_choice, args=(qid, idx, key))

    b1, b2, b3 = st.columns([1, 1, 1])
    b1.button("← Previous", key=f"prev_{qid}", disabled=idx == 0, use_container_width=True,
              on_click=_set_idx, args=(qid, idx - 1))
    b2.button("Next →", key=f"next_{qid}", disabled=idx == len(questions) - 1, use_container_width=True,
              on_click=_set_idx, args=(qid, idx + 1))
    answered_all = all(a is not None for a in state["answers"])
    if b3.button("Submit quiz", key=f"submit_{qid}", type="primary", use_container_width=True,
                 disabled=not answered_all, help=None if answered_all else "Answer every question to submit."):
        state["submitted"] = True
        st.rerun()
    if not answered_all:
        st.caption(f"{sum(a is not None for a in state['answers'])} of {len(questions)} answered.")


def _set_idx(qid: str, idx: int) -> None:
    st.session_state[f"quiz_{qid}"]["idx"] = idx


def _save_choice(qid: str, idx: int, key: str) -> None:
    st.session_state[f"quiz_{qid}"]["answers"][idx] = st.session_state.get(key)


def _reset_quiz_state(qid: str, n_questions: int = 5) -> None:
    """Clear quiz progress and any radio selections left from an earlier attempt."""
    st.session_state.pop(f"quiz_{qid}", None)
    for i in range(n_questions):
        st.session_state.pop(f"opt_{qid}_{i}", None)


def _render_quiz_results(doc: dict, quiz: dict, state: dict) -> None:
    qid = quiz["id"]
    questions = quiz["questions"]
    result = grade_quiz(questions, state["answers"])
    if not state["saved"]:
        db.save_attempt(owner_id(), qid, doc["id"], result["score"], result["total"], state["answers"])
        state["saved"] = True

    c = st.columns(4)
    for col, (label, val) in zip(c, [("Total score", f"{result['score']} / {result['total']}"),
                                      ("Correct", result["score"]), ("Incorrect", result["incorrect"]),
                                      ("Percentage", f"{result['percentage']:.0f}%")]):
        col.markdown(f'<div class="card"><div class="stat">{val}</div><div class="stat-label">{label}</div></div>',
                     unsafe_allow_html=True)

    for i, (q, g) in enumerate(zip(questions, result["per_question"]), 1):
        mark = '<span class="tag ok">Correct</span>' if g["correct"] else '<span class="tag err">Incorrect</span>'
        with st.expander(f"Question {i} — {'Correct' if g['correct'] else 'Incorrect'}", expanded=not g["correct"]):
            st.markdown(f"{mark} **{q['question']}**", unsafe_allow_html=True)
            sel = "No answer" if g["selected"] is None else f"{'ABCD'[g['selected']]}. {q['options'][g['selected']]}"
            st.markdown(f"Your answer: {sel}")
            st.markdown(f"**Correct answer:** {'ABCD'[q['correct_index']]}. {q['options'][q['correct_index']]}")
            st.markdown('<div class="ai-label">Explanation · AI-generated, based on your document</div>',
                        unsafe_allow_html=True)
            st.markdown(q["explanation"])
            page = f"Page {q['page']}" if q.get("page") else "Page not available"
            st.markdown('<div class="ai-label">Source quotation · from your document</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="quote">"{q["source_quote"]}"</div><p class="badge-note">{page}</p>',
                        unsafe_allow_html=True)

    r1, r2 = st.columns(2)
    if r1.button("Retake quiz", type="primary", key=f"retake_{qid}", use_container_width=True,
                 on_click=_reset_quiz_state, args=(qid, len(questions))):
        pass
    r2.download_button("Export explanations (Markdown)", explanations_md(doc["title"], questions),
                       file_name=_fname(doc["title"], "explanations"), mime="text/markdown",
                       key=f"expl_{qid}", use_container_width=True, on_click=_log_export,
                       args=(owner_id(), doc["id"]))


def page_quizzes() -> None:
    page_header("Practice Quizzes", "Five questions per quiz, drawn only from the selected document.")
    doc = doc_picker("quiz_picker")
    if doc is None:
        return
    render_quiz(doc)


# ---------- workspace ----------

def page_workspace() -> None:
    doc = current_doc()
    if doc is None:
        page_header("Document Workspace", "Choose a document to start studying.")
        doc = doc_picker("ws_picker")
        if doc is None:
            return
    pages = f'{doc["page_count"]}' if doc["page_count"] else "Pasted text"
    st.markdown(
        f'<section class="project-head" aria-label="Document information">'
        f'<div class="eyebrow">Document workspace</div>'
        f'<div class="doc-title">{doc["title"]}</div>'
        f'<span class="tag ok">Ready</span><span class="tag">{doc["source_type"].upper()}</span>'
        '<div class="meta-grid">'
        f'<div><div class="k">File</div><div class="v">{doc["file_name"]}</div></div>'
        f'<div><div class="k">Pages</div><div class="v">{pages}</div></div>'
        f'<div><div class="k">Characters</div><div class="v">{doc["char_count"]:,}</div></div>'
        f'<div><div class="k">Uploaded</div><div class="v">{fmt_date(doc["created_at"])}</div></div>'
        '</div></section>', unsafe_allow_html=True)
    t1, t2, t3, t4, t5 = st.tabs(["Summary", "Key points", "Ask AI", "Quiz", "Original document"])
    with t1:
        render_summary(doc)
    with t2:
        render_key_points(doc)
    with t3:
        render_chat(doc)
    with t4:
        render_quiz(doc)
    with t5:
        render_original(doc)


def render_original(doc: dict) -> None:
    pages = db.load_pages(doc["id"])
    st.markdown('<p class="muted">The text LUNARA extracted from your document, with page references. '
                "Quotes in answers and quizzes are matched against this text.</p>", unsafe_allow_html=True)
    q = st.text_input("Search this document", key=f"find_{doc['id']}", max_chars=120)
    shown = 0
    for p in pages:
        if q and q.lower() not in p["text"].lower():
            continue
        shown += 1
        label = f"Page {p['page_no']}" if p["page_no"] else "Document text"
        with st.expander(label, expanded=len(pages) == 1 or bool(q)):
            st.write(p["text"])
            if p["page_no"]:
                if st.button("Explain this page simply", key=f"simp_{doc['id']}_{p['page_no']}"):
                    try:
                        with st.spinner("Simplifying..."):
                            st.markdown(simplify_passage(p["text"]))
                    except Exception as exc:  # noqa: BLE001
                        show_error(exc)
    if q and shown == 0:
        st.info("No matches in this document.")
    if doc["source_type"] == "pdf":
        path = db.raw_pdf_path(doc["id"])
        if path.exists():
            st.download_button("Download original PDF", path.read_bytes(), file_name=doc["file_name"],
                               mime="application/pdf", key=f"orig_{doc['id']}")


# ---------- export ----------

def page_exports() -> None:
    page_header("Export Center", "Download your study material as Markdown. Exports contain only stored content.")
    doc = doc_picker("exp_picker")
    if doc is None:
        return
    uid = owner_id()
    summary = db.get_summary(doc["id"])
    quiz = db.latest_quiz(doc["id"])
    chat = db.list_chat(uid, doc["id"])
    title = doc["title"]
    items = [
        ("Summary", "Full structured summary", summary and summary_md(title, summary["content"]), "summary"),
        ("Five key points", "Key takeaways", summary and key_points_md(title, summary["content"]["key_takeaways"]), "key-points"),
        ("Quiz questions", "Questions and options, no answers", quiz and quiz_md(title, quiz["questions"]), "quiz"),
        ("Quiz answer key", "Correct answers with page references", quiz and answer_key_md(title, quiz["questions"]), "answer-key"),
        ("Explanations", "Explanations and source quotations", quiz and explanations_md(title, quiz["questions"]), "explanations"),
        ("Question and answer history", "Your chat questions with verified evidence",
         chat and qa_history_md(title, chat), "qa-history"),
    ]
    for label, desc, content, slug in items:
        c1, c2 = st.columns([3, 1])
        c1.markdown(f'<div class="card"><div class="doc-title">{label}</div><p class="badge-note">{desc}</p></div>',
                    unsafe_allow_html=True)
        if content:
            c2.download_button("Download .md", content, file_name=_fname(title, slug), mime="text/markdown",
                               key=f"exp_{slug}_{doc['id']}", use_container_width=True,
                               on_click=_log_export, args=(uid, doc["id"]))
        else:
            c2.button("Not available yet", key=f"na_{slug}_{doc['id']}", disabled=True, use_container_width=True)


# ---------- progress ----------

def page_progress() -> None:
    page_header("Learning Progress", "Based only on your recorded activity.")
    uid = owner_id()
    s = db.document_stats(uid)
    c = st.columns(5)
    vals = [("Documents processed", s["processed_documents"]), ("Summaries generated", s["summaries"]),
            ("Questions asked", db.count_activity(uid, "question")), ("Quizzes completed", s["quizzes_completed"]),
            ("Average score", f"{s['average_quiz_score']:.0f}%" if s["average_quiz_score"] is not None else "—")]
    for col, (label, v) in zip(c, vals):
        col.markdown(f'<div class="card"><div class="stat">{v}</div><div class="stat-label">{label}</div></div>',
                     unsafe_allow_html=True)

    attempts = db.list_attempts(uid)
    st.markdown("### Quiz score history")
    if attempts:
        scores = [round(100 * a["score"] / a["total"]) for a in reversed(attempts)]
        st.line_chart({"Score %": scores}, height=220)
        st.markdown("### Document-wise quiz performance")
        by_doc: dict[str, list[int]] = {}
        for a in attempts:
            by_doc.setdefault(a["title"], []).append(round(100 * a["score"] / a["total"]))
        for title, vals_ in by_doc.items():
            st.markdown(f"**{title}** — {len(vals_)} attempt(s), average {sum(vals_) / len(vals_):.0f}%, "
                        f"best {max(vals_)}%")
        st.markdown("### Completed study sessions (quiz attempts)")
        for a in attempts[:20]:
            st.markdown(f'<p class="muted">{fmt_date(a["created_at"])} · {a["title"]} · '
                        f'{a["score"]}/{a["total"]}</p>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="card"><p class="muted">No quiz results yet. Complete a practice quiz and your '
                    "score history will appear here.</p></div>", unsafe_allow_html=True)

    st.markdown("### Recent learning activity")
    acts = db.list_activity(uid, limit=25)
    if not acts:
        st.markdown('<p class="muted">No activity yet.</p>', unsafe_allow_html=True)
    for a in acts:
        st.markdown(f'<p class="muted">{fmt_date(a["created_at"])} · {_activity_label(a)}</p>',
                    unsafe_allow_html=True)


# ---------- settings ----------

def page_settings() -> None:
    page_header("Settings", "Server configuration status, limits and your data.")
    settings = get_settings()
    providers = available_providers(settings)
    st.markdown("### AI provider")
    if providers:
        st.markdown(f'<span class="tag ok">Configured</span> Active provider: **{active_provider(settings).title()}**'
                    f" · available: {', '.join(p.title() for p in providers)}", unsafe_allow_html=True)
    else:
        st.markdown('<span class="tag err">Not configured</span> Summaries, answers and quizzes need an API key. '
                    "Set GEMINI_API_KEY or GROQ_API_KEY in the server environment and restart the app.",
                    unsafe_allow_html=True)
    st.caption("API keys are read on the server only and are never displayed or sent to the browser.")

    st.markdown("### Processing limits")
    st.markdown(f"- Maximum PDF size: **{settings.max_upload_mb} MB**\n- Maximum pages: **{settings.max_pages}**\n"
                f"- Passage size: **{settings.chunk_chars} characters** (overlap {settings.chunk_overlap})\n"
                f"- Passages per answer: **{settings.retrieval_top_k}**")

    st.markdown("### Your data")
    docs = db.list_documents(owner_id())
    st.markdown(f"{len(docs)} document(s) in this workspace. Deleting a document also removes its summary, quizzes, "
                "quiz results, chat history and stored PDF.")
    if docs:
        with st.popover("Delete all my documents"):
            st.write("This permanently removes every document and its generated material from this workspace.")
            if st.button("Yes, delete everything", type="primary", key="del_all"):
                for d in docs:
                    db.delete_document(owner_id(), d["id"])
                _cached_chunks.clear()
                st.session_state.pop("doc_id", None)
                st.success("All documents deleted.")
                st.rerun()


VIEWS = {
    "Dashboard": page_dashboard,
    "My Library": page_library,
    "Document Workspace": page_workspace,
    "Ask LUNARA": page_ask,
    "AI Summaries": page_summaries,
    "Practice Quizzes": page_quizzes,
    "Learning Progress": page_progress,
    "Export Center": page_exports,
    "Settings": page_settings,
}
