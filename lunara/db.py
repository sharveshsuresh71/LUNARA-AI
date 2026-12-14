"""SQLite persistence: documents, page text, chunks, generated outputs, chat and activity."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from lunara.config import DB_PATH, FILES_DIR, ensure_dirs
from lunara.pdf_processing import Chunk, ExtractedDocument

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    file_name TEXT NOT NULL,
    source_type TEXT NOT NULL,          -- 'pdf' or 'text'
    page_count INTEGER NOT NULL DEFAULT 0,
    char_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,               -- 'ready' or 'failed'
    error TEXT,
    created_at TEXT NOT NULL,
    last_opened_at TEXT
);
CREATE TABLE IF NOT EXISTS pages (
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (doc_id, page_no)
);
CREATE TABLE IF NOT EXISTS chunks (
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    page_start INTEGER,
    page_end INTEGER,
    text TEXT NOT NULL,
    PRIMARY KEY (doc_id, chunk_index)
);
CREATE TABLE IF NOT EXISTS summaries (
    doc_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    content TEXT NOT NULL,              -- JSON
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quizzes (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    questions TEXT NOT NULL,            -- JSON
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id TEXT PRIMARY KEY,
    quiz_id TEXT NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    owner_id TEXT NOT NULL,
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    answers TEXT NOT NULL,              -- JSON list of selected indexes
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL,                 -- 'user' or 'assistant'
    content TEXT NOT NULL,              -- JSON for assistant answers, plain text for user
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    kind TEXT NOT NULL,                 -- upload, summary, question, quiz_completed, export
    doc_id TEXT,
    detail TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_docs_owner ON documents(owner_id);
CREATE INDEX IF NOT EXISTS idx_activity_owner ON activity(owner_id, created_at);
"""

_lock = threading.Lock()
_initialized = False


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    global _initialized
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        with _lock:
            if not _initialized:
                conn.executescript(SCHEMA)
                _initialized = True
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _rows(cur: sqlite3.Cursor) -> list[dict[str, Any]]:
    return [dict(r) for r in cur.fetchall()]


# ---------- documents ----------

def save_document(owner_id: str, title: str, file_name: str, source_type: str,
                  doc: ExtractedDocument, chunks: list[Chunk], raw_pdf: bytes | None) -> str:
    doc_id = new_id()
    with connect() as c:
        c.execute(
            "INSERT INTO documents (id, owner_id, title, file_name, source_type, page_count, char_count, "
            "status, error, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (doc_id, owner_id, title, file_name, source_type, doc.page_count, doc.char_count,
             "ready", None, now_iso()),
        )
        c.executemany(
            "INSERT INTO pages (doc_id, page_no, text) VALUES (?,?,?)",
            [(doc_id, p.page_no, p.text) for p in doc.pages],
        )
        c.executemany(
            "INSERT INTO chunks (doc_id, chunk_index, page_start, page_end, text) VALUES (?,?,?,?,?)",
            [(doc_id, ch.index, ch.page_start, ch.page_end, ch.text) for ch in chunks],
        )
    if raw_pdf is not None:
        ensure_dirs()
        (FILES_DIR / f"{doc_id}.pdf").write_bytes(raw_pdf)
    log_activity(owner_id, "upload", doc_id, file_name)
    return doc_id


def list_documents(owner_id: str) -> list[dict[str, Any]]:
    with connect() as c:
        return _rows(c.execute(
            "SELECT * FROM documents WHERE owner_id=? ORDER BY created_at DESC", (owner_id,)))


def get_document(owner_id: str, doc_id: str) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute("SELECT * FROM documents WHERE id=? AND owner_id=?", (doc_id, owner_id)).fetchone()
        return dict(row) if row else None


def touch_document(owner_id: str, doc_id: str) -> None:
    with connect() as c:
        c.execute("UPDATE documents SET last_opened_at=? WHERE id=? AND owner_id=?",
                  (now_iso(), doc_id, owner_id))


def load_chunks(doc_id: str) -> list[Chunk]:
    with connect() as c:
        rows = c.execute(
            "SELECT chunk_index, page_start, page_end, text FROM chunks WHERE doc_id=? ORDER BY chunk_index",
            (doc_id,)).fetchall()
    return [Chunk(index=r["chunk_index"], page_start=r["page_start"], page_end=r["page_end"], text=r["text"])
            for r in rows]


def load_pages(doc_id: str) -> list[dict[str, Any]]:
    with connect() as c:
        return _rows(c.execute("SELECT page_no, text FROM pages WHERE doc_id=? ORDER BY page_no", (doc_id,)))


def delete_document(owner_id: str, doc_id: str) -> bool:
    """Delete the document and every generated artifact tied to it (cascades)."""
    with connect() as c:
        cur = c.execute("DELETE FROM documents WHERE id=? AND owner_id=?", (doc_id, owner_id))
        deleted = cur.rowcount > 0
        c.execute("DELETE FROM activity WHERE doc_id=? AND owner_id=?", (doc_id, owner_id))
    if deleted:
        path = FILES_DIR / f"{doc_id}.pdf"
        if path.exists():
            path.unlink()
    return deleted


def raw_pdf_path(doc_id: str) -> Path:
    return FILES_DIR / f"{doc_id}.pdf"


# ---------- generated outputs ----------

def save_summary(owner_id: str, doc_id: str, content: dict[str, Any]) -> None:
    with connect() as c:
        if not c.execute("SELECT 1 FROM documents WHERE id=? AND owner_id=?", (doc_id, owner_id)).fetchone():
            return
        c.execute(
            "INSERT INTO summaries (doc_id, content, created_at) VALUES (?,?,?) "
            "ON CONFLICT(doc_id) DO UPDATE SET content=excluded.content, created_at=excluded.created_at",
            (doc_id, json.dumps(content), now_iso()))
    log_activity(owner_id, "summary", doc_id, None)


def get_summary(doc_id: str) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute("SELECT content, created_at FROM summaries WHERE doc_id=?", (doc_id,)).fetchone()
    if not row:
        return None
    return {"content": json.loads(row["content"]), "created_at": row["created_at"]}


def save_quiz(owner_id: str, doc_id: str, questions: list[dict[str, Any]]) -> str:
    quiz_id = new_id()
    with connect() as c:
        c.execute("INSERT INTO quizzes (id, doc_id, questions, created_at) VALUES (?,?,?,?)",
                  (quiz_id, doc_id, json.dumps(questions), now_iso()))
    return quiz_id


def latest_quiz(doc_id: str) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute("SELECT * FROM quizzes WHERE doc_id=? ORDER BY created_at DESC LIMIT 1",
                        (doc_id,)).fetchone()
    if not row:
        return None
    return {"id": row["id"], "questions": json.loads(row["questions"]), "created_at": row["created_at"]}


def save_attempt(owner_id: str, quiz_id: str, doc_id: str, score: int, total: int, answers: list[int]) -> str:
    attempt_id = new_id()
    with connect() as c:
        c.execute(
            "INSERT INTO quiz_attempts (id, quiz_id, doc_id, owner_id, score, total, answers, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (attempt_id, quiz_id, doc_id, owner_id, score, total, json.dumps(answers), now_iso()))
    log_activity(owner_id, "quiz_completed", doc_id, f"{score}/{total}")
    return attempt_id


def list_attempts(owner_id: str, doc_id: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT a.*, d.title FROM quiz_attempts a JOIN documents d ON d.id=a.doc_id WHERE a.owner_id=?"
    args: list[Any] = [owner_id]
    if doc_id:
        sql += " AND a.doc_id=?"
        args.append(doc_id)
    sql += " ORDER BY a.created_at DESC"
    with connect() as c:
        return _rows(c.execute(sql, args))


def add_chat_message(owner_id: str, doc_id: str, role: str, content: str) -> None:
    with connect() as c:
        c.execute("INSERT INTO chat_messages (id, doc_id, owner_id, role, content, created_at) VALUES (?,?,?,?,?,?)",
                  (new_id(), doc_id, owner_id, role, content, now_iso()))


def list_chat(owner_id: str, doc_id: str) -> list[dict[str, Any]]:
    with connect() as c:
        rows = _rows(c.execute(
            "SELECT role, content, created_at FROM chat_messages WHERE doc_id=? AND owner_id=? "
            "ORDER BY created_at ASC", (doc_id, owner_id)))
    for r in rows:
        if r["role"] == "assistant":
            try:
                r["content"] = json.loads(r["content"])
            except json.JSONDecodeError:
                pass
    return rows


def log_activity(owner_id: str, kind: str, doc_id: str | None, detail: str | None) -> None:
    with connect() as c:
        c.execute("INSERT INTO activity (id, owner_id, kind, doc_id, detail, created_at) VALUES (?,?,?,?,?,?)",
                  (new_id(), owner_id, kind, doc_id, detail, now_iso()))


def list_activity(owner_id: str, limit: int = 30) -> list[dict[str, Any]]:
    with connect() as c:
        return _rows(c.execute(
            "SELECT a.*, d.title FROM activity a LEFT JOIN documents d ON d.id=a.doc_id "
            "WHERE a.owner_id=? ORDER BY a.created_at DESC LIMIT ?", (owner_id, limit)))


def count_activity(owner_id: str, kind: str) -> int:
    with connect() as c:
        return c.execute("SELECT COUNT(*) FROM activity WHERE owner_id=? AND kind=?",
                         (owner_id, kind)).fetchone()[0]


def document_stats(owner_id: str) -> dict[str, Any]:
    with connect() as c:
        total = c.execute("SELECT COUNT(*) FROM documents WHERE owner_id=?", (owner_id,)).fetchone()[0]
        processed = c.execute("SELECT COUNT(*) FROM documents WHERE owner_id=? AND status='ready'",
                              (owner_id,)).fetchone()[0]
        q = c.execute("SELECT COUNT(*), AVG(CAST(score AS REAL)*100.0/total) FROM quiz_attempts "
                      "WHERE owner_id=?", (owner_id,)).fetchone()
        summaries = c.execute(
            "SELECT COUNT(*) FROM summaries s JOIN documents d ON d.id=s.doc_id WHERE d.owner_id=?",
            (owner_id,)).fetchone()[0]
    return {"total_documents": total, "processed_documents": processed,
            "quizzes_completed": q[0], "average_quiz_score": q[1], "summaries": summaries}


# ---------- retention ----------

def purge_expired(retention_days: int) -> int:
    """Delete documents (with their pages, chunks, outputs and PDF files) older than the retention period.

    Returns the number of documents removed. A value of 0 or less keeps everything.
    """
    if retention_days <= 0:
        return 0
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat(timespec="seconds")
    with connect() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM documents WHERE created_at < ?", (cutoff,)).fetchall()]
        if not ids:
            return 0
        c.execute("DELETE FROM activity WHERE doc_id IN (SELECT id FROM documents WHERE created_at < ?)", (cutoff,))
        c.execute("DELETE FROM documents WHERE created_at < ?", (cutoff,))  # cascades to child tables
    for doc_id in ids:
        path = FILES_DIR / f"{doc_id}.pdf"
        if path.exists():
            path.unlink()
    return len(ids)
