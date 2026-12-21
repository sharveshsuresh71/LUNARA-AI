from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from jwt import PyJWKClient
from psycopg import connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from lunara.config import get_settings
from lunara.errors import DocumentError, LunaraError, ProviderNotConfigured
from lunara.exports import (answer_key_md, explanations_md, key_points_md, qa_history_md,
                            quiz_md, summary_md)
from lunara.pdf_processing import Chunk, chunk_document, extract_pdf, text_to_pages, validate_upload
from lunara.services import (answer_question, generate_quiz, generate_summary, grade_quiz,
                              simplify_passage)

APP_VERSION = "3.0.0"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
CLERK_ISSUER = os.getenv("CLERK_ISSUER", "").strip().rstrip("/")
CLERK_JWKS_URL = os.getenv("CLERK_JWKS_URL", "").strip() or (f"{CLERK_ISSUER}/.well-known/jwks.json" if CLERK_ISSUER else "")
FRONTEND_ORIGINS = [x.strip() for x in os.getenv("FRONTEND_ORIGINS", "http://localhost:3000").split(",") if x.strip()]
_jwks = PyJWKClient(CLERK_JWKS_URL, cache_keys=True) if CLERK_JWKS_URL else None

app = FastAPI(title="LUNARA AI API", version=APP_VERSION, docs_url="/docs" if os.getenv("ENABLE_API_DOCS", "true").lower() == "true" else None)
# Vercel gives each deploy its own hostname; allow this project's preview and production domains too.
FRONTEND_ORIGIN_REGEX = os.getenv("FRONTEND_ORIGIN_REGEX", r"https://lunara-[a-z0-9-]+-shark20\.vercel\.app")
app.add_middleware(CORSMiddleware, allow_origins=FRONTEND_ORIGINS, allow_origin_regex=FRONTEND_ORIGIN_REGEX, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Guest-Id"])

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
 id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, title TEXT NOT NULL, file_name TEXT NOT NULL,
 source_type TEXT NOT NULL, page_count INTEGER NOT NULL DEFAULT 0, char_count INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL DEFAULT 'ready', created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 last_opened_at TIMESTAMPTZ, raw_pdf BYTEA
);
CREATE INDEX IF NOT EXISTS idx_documents_owner ON documents(owner_id, created_at DESC);
CREATE TABLE IF NOT EXISTS pages (doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 page_no INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY(doc_id,page_no));
CREATE TABLE IF NOT EXISTS chunks (doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 chunk_index INTEGER NOT NULL, page_start INTEGER, page_end INTEGER, text TEXT NOT NULL, PRIMARY KEY(doc_id,chunk_index));
CREATE TABLE IF NOT EXISTS summaries (doc_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
 content JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS quizzes (id TEXT PRIMARY KEY, doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 questions JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS idx_quizzes_doc ON quizzes(doc_id, created_at DESC);
CREATE TABLE IF NOT EXISTS quiz_attempts (id TEXT PRIMARY KEY, quiz_id TEXT NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
 doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, owner_id TEXT NOT NULL, score INTEGER NOT NULL,
 total INTEGER NOT NULL, answers JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS chat_messages (id TEXT PRIMARY KEY, doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 owner_id TEXT NOT NULL, role TEXT NOT NULL, content JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS activity (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, kind TEXT NOT NULL,
 doc_id TEXT, detail TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS idx_activity_owner ON activity(owner_id,created_at DESC);
CREATE TABLE IF NOT EXISTS study_tasks (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, doc_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
 title TEXT NOT NULL, due_date DATE, priority TEXT NOT NULL DEFAULT 'medium', done BOOLEAN NOT NULL DEFAULT false,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), completed_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS flashcard_reviews (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 card_key TEXT NOT NULL, front TEXT NOT NULL, back TEXT NOT NULL, repetitions INTEGER NOT NULL DEFAULT 0,
 interval_days INTEGER NOT NULL DEFAULT 0, ease_factor DOUBLE PRECISION NOT NULL DEFAULT 2.5,
 due_at DATE NOT NULL DEFAULT CURRENT_DATE, last_reviewed_at TIMESTAMPTZ,
 UNIQUE(owner_id,doc_id,card_key));
CREATE TABLE IF NOT EXISTS study_sessions (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, doc_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
 duration_seconds INTEGER NOT NULL, completed_at TIMESTAMPTZ NOT NULL DEFAULT now());
"""


@app.exception_handler(LunaraError)
async def lunara_error_handler(request: Request, exc: LunaraError):
    status = 422 if isinstance(exc, DocumentError) else 503
    return JSONResponse(status_code=status, content={"detail": exc.user_message})


def db():
    if not DATABASE_URL:
        raise HTTPException(503, "Database is not configured. Add DATABASE_URL to the Render service.")
    url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    return connect(url, row_factory=dict_row, connect_timeout=10)


def init_db():
    with db() as conn:
        conn.execute(SCHEMA)


@app.on_event("startup")
def startup():
    if DATABASE_URL:
        init_db()
        retention = get_settings().retention_days
        if retention > 0:
            with db() as conn:
                conn.execute("DELETE FROM activity WHERE doc_id IN (SELECT id FROM documents WHERE created_at < now() - (%s * interval '1 day'))", (retention,))
                conn.execute("DELETE FROM documents WHERE created_at < now() - (%s * interval '1 day')", (retention,))


GUEST_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
GUEST_MAX_DOCS = int(os.getenv("LUNARA_GUEST_MAX_DOCS", "10"))


async def auth_user(request: Request):
    """Resolve the data owner for a request.

    Account mode: a valid Clerk session JWT (Authorization: Bearer ...) -> owner is the Clerk user id.
    Guest mode:   no bearer token and a well-formed X-Guest-Id header -> owner is "guest:<uuid>".
    A bearer token that fails verification is always rejected; it never falls back to guest mode.
    Clerk user ids start with "user_", so guest owners cannot collide with account owners.
    """
    header = request.headers.get("authorization", "")
    if header.startswith("Bearer "):
        if not _jwks or not CLERK_ISSUER:
            raise HTTPException(503, "Accounts are not configured on the API. Guest mode still works.")
        token = header[7:].strip()
        try:
            signing_key = _jwks.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, signing_key, algorithms=["RS256"], issuer=CLERK_ISSUER,
                                options={"verify_aud": False})
            user_id = claims.get("sub")
            if not user_id:
                raise ValueError("Missing subject")
            return str(user_id)
        except Exception:
            raise HTTPException(401, "Your session has expired. Please sign in again.")
    guest = request.headers.get("x-guest-id", "").strip().lower()
    if GUEST_ID_RE.match(guest):
        return f"guest:{guest}"
    raise HTTPException(401, "Start a guest session or sign in to continue.")


def owned_doc(conn, owner: str, doc_id: str, include_pages: bool = False):
    row = conn.execute("SELECT id,owner_id,title,file_name,source_type,page_count,char_count,status,created_at,last_opened_at FROM documents WHERE id=%s AND owner_id=%s", (doc_id, owner)).fetchone()
    if not row:
        raise HTTPException(404, "Document not found.")
    result = dict(row)
    if include_pages:
        result["pages"] = conn.execute("SELECT page_no,text FROM pages WHERE doc_id=%s ORDER BY page_no", (doc_id,)).fetchall()
        result["chunks"] = conn.execute("SELECT chunk_index,page_start,page_end,text FROM chunks WHERE doc_id=%s ORDER BY chunk_index", (doc_id,)).fetchall()
    return result


def chunks_for(conn, doc_id: str) -> list[Chunk]:
    rows = conn.execute("SELECT chunk_index,page_start,page_end,text FROM chunks WHERE doc_id=%s ORDER BY chunk_index", (doc_id,)).fetchall()
    return [Chunk(index=r["chunk_index"], page_start=r["page_start"], page_end=r["page_end"], text=r["text"]) for r in rows]


def log_activity(conn, owner: str, kind: str, doc_id: str | None = None, detail: str | None = None):
    conn.execute("INSERT INTO activity(id,owner_id,kind,doc_id,detail) VALUES(%s,%s,%s,%s,%s)", (uuid.uuid4().hex, owner, kind, doc_id, detail))


def serial(row):
    if not row: return None
    return {k: (v.isoformat() if isinstance(v, (datetime, date)) else v) for k, v in dict(row).items()}


class AskBody(BaseModel): question: str = Field(min_length=2, max_length=600)
class AnswersBody(BaseModel): answers: list[int | None]
class TaskBody(BaseModel): title: str = Field(min_length=1, max_length=240); due_date: date | None = None; priority: str = "medium"
class TaskPatch(BaseModel): done: bool | None = None; title: str | None = None; due_date: date | None = None; priority: str | None = None
class ReviewBody(BaseModel): front: str; back: str; quality: int = Field(ge=0, le=5)
class SessionBody(BaseModel): duration_seconds: int = Field(ge=60, le=14400); doc_id: str | None = None
class SimplifyBody(BaseModel): text: str = Field(min_length=20, max_length=12000)


@app.get("/health")
def health():
    db_ok = False
    if DATABASE_URL:
        try:
            with db() as conn: conn.execute("SELECT 1")
            db_ok = True
        except Exception: pass
    return {"status": "healthy" if db_ok else "degraded", "database": db_ok,
            "clerk": bool(CLERK_ISSUER and CLERK_JWKS_URL), "guest_mode": True,
            "ai": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY")), "version": APP_VERSION}


@app.get("/api/me")
def me(owner: str = Depends(auth_user)):
    return {"user_id": owner, "authenticated": True}


@app.get("/api/dashboard")
def dashboard(owner: str = Depends(auth_user)):
    with db() as conn:
        docs = conn.execute("""SELECT d.id,d.title,d.file_name,d.source_type,d.page_count,d.char_count,d.status,d.created_at,d.last_opened_at,
          EXISTS(SELECT 1 FROM summaries s WHERE s.doc_id=d.id) AS has_summary,
          EXISTS(SELECT 1 FROM quizzes q WHERE q.doc_id=d.id) AS has_quiz
          FROM documents d WHERE d.owner_id=%s ORDER BY d.created_at DESC""", (owner,)).fetchall()
        stats = conn.execute("""SELECT (SELECT count(*) FROM documents WHERE owner_id=%s) total_documents,
          (SELECT count(*) FROM summaries s JOIN documents d ON d.id=s.doc_id WHERE d.owner_id=%s) summaries,
          (SELECT count(*) FROM quiz_attempts WHERE owner_id=%s) quizzes_completed,
          (SELECT count(*) FROM chat_messages WHERE owner_id=%s AND role='user') questions_asked,
          (SELECT COALESCE(avg(score::float/NULLIF(total,0)*100),0) FROM quiz_attempts WHERE owner_id=%s) average_quiz_score,
          (SELECT COALESCE(sum(duration_seconds),0) FROM study_sessions WHERE owner_id=%s) study_seconds""", (owner,owner,owner,owner,owner,owner)).fetchone()
        acts = conn.execute("SELECT a.kind,a.detail,a.created_at,d.title FROM activity a LEFT JOIN documents d ON d.id=a.doc_id WHERE a.owner_id=%s ORDER BY a.created_at DESC LIMIT 10", (owner,)).fetchall()
    return {"documents": [serial(x) for x in docs], "stats": dict(stats), "activity": [serial(x) for x in acts]}


@app.get("/api/documents")
def list_documents(owner: str = Depends(auth_user)):
    with db() as conn:
        rows = conn.execute("""SELECT d.id,d.title,d.file_name,d.source_type,d.page_count,d.char_count,d.status,d.created_at,d.last_opened_at,
          EXISTS(SELECT 1 FROM summaries s WHERE s.doc_id=d.id) AS has_summary,
          EXISTS(SELECT 1 FROM quizzes q WHERE q.doc_id=d.id) AS has_quiz
          FROM documents d WHERE d.owner_id=%s ORDER BY d.created_at DESC""", (owner,)).fetchall()
    return [serial(x) for x in rows]


@app.post("/api/documents")
async def create_document(file: UploadFile | None = File(default=None), title: str = Form(default=""), text: str = Form(default=""), owner: str = Depends(auth_user)):
    settings = get_settings(); raw_pdf = None
    if file is not None:
        name = file.filename or "upload.pdf"
        raw_pdf = await file.read((settings.max_upload_mb * 1024 * 1024) + 1)
        validate_upload(raw_pdf, name, settings)
        extracted = extract_pdf(raw_pdf, settings); source_type = "pdf"; file_name = name
        final_title = title.strip() or re.sub(r"\.pdf$", "", name, flags=re.I)
    elif text.strip():
        extracted = text_to_pages(text, settings); source_type = "text"; file_name = "Pasted notes"
        final_title = title.strip() or "Pasted notes"
    else:
        raise HTTPException(400, "Choose a PDF or paste notes first.")
    chunks = chunk_document(extracted, settings); doc_id = uuid.uuid4().hex
    with db() as conn:
        if owner.startswith("guest:"):
            count = conn.execute("SELECT count(*) AS n FROM documents WHERE owner_id=%s", (owner,)).fetchone()["n"]
            if count >= GUEST_MAX_DOCS:
                raise HTTPException(429, f"Guest libraries are limited to {GUEST_MAX_DOCS} documents. Create an account to keep more.")
        conn.execute("INSERT INTO documents(id,owner_id,title,file_name,source_type,page_count,char_count,status,raw_pdf) VALUES(%s,%s,%s,%s,%s,%s,%s,'ready',%s)",
                     (doc_id, owner, final_title[:180], file_name[:240], source_type, extracted.page_count, extracted.char_count, raw_pdf))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO pages(doc_id,page_no,text) VALUES(%s,%s,%s)", [(doc_id,p.page_no,p.text) for p in extracted.pages])
            cur.executemany("INSERT INTO chunks(doc_id,chunk_index,page_start,page_end,text) VALUES(%s,%s,%s,%s,%s)", [(doc_id,c.index,c.page_start,c.page_end,c.text) for c in chunks])
        log_activity(conn, owner, "upload", doc_id, file_name)
    return {"id": doc_id, "title": final_title, "file_name": file_name, "source_type": source_type,
            "page_count": extracted.page_count, "char_count": extracted.char_count, "status": "ready"}


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        doc = owned_doc(conn, owner, doc_id, True)
        summary = conn.execute("SELECT content,created_at FROM summaries WHERE doc_id=%s", (doc_id,)).fetchone()
        quiz = conn.execute("SELECT id,questions,created_at FROM quizzes WHERE doc_id=%s ORDER BY created_at DESC LIMIT 1", (doc_id,)).fetchone()
        chat = conn.execute("SELECT role,content,created_at FROM chat_messages WHERE doc_id=%s AND owner_id=%s ORDER BY created_at", (doc_id,owner)).fetchall()
        tasks = conn.execute("SELECT id,title,due_date,priority,done,created_at,completed_at FROM study_tasks WHERE doc_id=%s AND owner_id=%s ORDER BY done,due_date NULLS LAST,created_at DESC", (doc_id,owner)).fetchall()
        reviews = conn.execute("SELECT card_key,front,back,repetitions,interval_days,ease_factor,due_at,last_reviewed_at FROM flashcard_reviews WHERE doc_id=%s AND owner_id=%s", (doc_id,owner)).fetchall()
        attempts = conn.execute("SELECT id,score,total,answers,created_at FROM quiz_attempts WHERE doc_id=%s AND owner_id=%s ORDER BY created_at DESC LIMIT 20", (doc_id,owner)).fetchall()
        conn.execute("UPDATE documents SET last_opened_at=now() WHERE id=%s AND owner_id=%s", (doc_id,owner))
    return {"document": {k:v for k,v in doc.items() if k not in ("pages","chunks")},
            "pages": [serial(x) for x in doc["pages"]], "summary": {"content":summary["content"],"created_at":serial({"d":summary["created_at"]})["d"]} if summary else None,
            "quiz": {"id":quiz["id"],"questions":[{k:v for k,v in q.items() if k != "correct_index"} for q in quiz["questions"]],"created_at":serial({"d":quiz["created_at"]})["d"]} if quiz else None,
            "chat": [serial(x) for x in chat], "tasks": [serial(x) for x in tasks], "flashcard_reviews": [serial(x) for x in reviews],
            "attempts": [serial(x) for x in attempts]}


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        cur = conn.execute("DELETE FROM documents WHERE id=%s AND owner_id=%s", (doc_id,owner))
        if cur.rowcount == 0: raise HTTPException(404, "Document not found.")
        conn.execute("DELETE FROM activity WHERE doc_id=%s AND owner_id=%s", (doc_id,owner))
    return {"deleted": True}


@app.get("/api/documents/{doc_id}/pdf")
def original_pdf(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        row = conn.execute("SELECT file_name,raw_pdf FROM documents WHERE id=%s AND owner_id=%s", (doc_id,owner)).fetchone()
    if not row or not row["raw_pdf"]: raise HTTPException(404, "Original PDF not available.")
    safe_name=re.sub(r"[^A-Za-z0-9._ -]", "_", row["file_name"] or "document.pdf")
    return Response(bytes(row["raw_pdf"]), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{safe_name}"'})


@app.post("/api/documents/{doc_id}/summary")
def make_summary(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        doc = owned_doc(conn,owner,doc_id); chunks = chunks_for(conn,doc_id)
        content = generate_summary(doc["title"], chunks)
        conn.execute("INSERT INTO summaries(doc_id,content) VALUES(%s,%s) ON CONFLICT(doc_id) DO UPDATE SET content=excluded.content,created_at=now()", (doc_id,Jsonb(content)))
        log_activity(conn,owner,"summary",doc_id)
    return {"content": content, "created_at": datetime.now(timezone.utc).isoformat()}


@app.post("/api/documents/{doc_id}/ask")
def ask_document(doc_id: str, body: AskBody, owner: str = Depends(auth_user)):
    with db() as conn:
        owned_doc(conn,owner,doc_id); result = answer_question(body.question, chunks_for(conn,doc_id))
        conn.execute("INSERT INTO chat_messages(id,doc_id,owner_id,role,content) VALUES(%s,%s,%s,'user',%s)", (uuid.uuid4().hex,doc_id,owner,Jsonb(body.question)))
        conn.execute("INSERT INTO chat_messages(id,doc_id,owner_id,role,content) VALUES(%s,%s,%s,'assistant',%s)", (uuid.uuid4().hex,doc_id,owner,Jsonb(result)))
        log_activity(conn,owner,"question",doc_id)
    return result


@app.delete("/api/documents/{doc_id}/chat")
def clear_chat(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        owned_doc(conn,owner,doc_id); conn.execute("DELETE FROM chat_messages WHERE doc_id=%s AND owner_id=%s", (doc_id,owner))
    return {"cleared": True}


@app.post("/api/documents/{doc_id}/quiz")
def make_quiz(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        owned_doc(conn,owner,doc_id); questions = generate_quiz(chunks_for(conn,doc_id)); quiz_id = uuid.uuid4().hex
        conn.execute("INSERT INTO quizzes(id,doc_id,questions) VALUES(%s,%s,%s)", (quiz_id,doc_id,Jsonb(questions)))
    safe_questions=[{k:v for k,v in q.items() if k != "correct_index"} for q in questions]
    return {"id":quiz_id,"questions":safe_questions}


@app.post("/api/quizzes/{quiz_id}/attempts")
def submit_quiz(quiz_id: str, body: AnswersBody, owner: str = Depends(auth_user)):
    with db() as conn:
        quiz = conn.execute("SELECT q.id,q.doc_id,q.questions FROM quizzes q JOIN documents d ON d.id=q.doc_id WHERE q.id=%s AND d.owner_id=%s", (quiz_id,owner)).fetchone()
        if not quiz: raise HTTPException(404,"Quiz not found.")
        if len(body.answers) != len(quiz["questions"]): raise HTTPException(400,"Submit one answer for each question.")
        result = grade_quiz(quiz["questions"], body.answers)
        result["review"] = [{"correct_index":q["correct_index"],"explanation":q["explanation"],"source_quote":q["source_quote"],"page":q.get("page"),"question":q["question"],"options":q["options"]} for q in quiz["questions"]]
        conn.execute("INSERT INTO quiz_attempts(id,quiz_id,doc_id,owner_id,score,total,answers) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                     (uuid.uuid4().hex,quiz_id,quiz["doc_id"],owner,result["score"],result["total"],Jsonb(body.answers)))
        log_activity(conn,owner,"quiz_completed",quiz["doc_id"],f'{result["score"]}/{result["total"]}')
    return result


@app.get("/api/documents/{doc_id}/tasks")
def list_tasks(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        owned_doc(conn,owner,doc_id); rows=conn.execute("SELECT id,title,due_date,priority,done,created_at,completed_at FROM study_tasks WHERE doc_id=%s AND owner_id=%s ORDER BY done,due_date NULLS LAST,created_at DESC",(doc_id,owner)).fetchall()
    return [serial(x) for x in rows]


@app.post("/api/documents/{doc_id}/tasks")
def create_task(doc_id: str, body: TaskBody, owner: str = Depends(auth_user)):
    if body.priority not in ("low","medium","high"): raise HTTPException(400,"Invalid priority.")
    task_id=uuid.uuid4().hex
    with db() as conn:
        owned_doc(conn,owner,doc_id)
        row=conn.execute("INSERT INTO study_tasks(id,owner_id,doc_id,title,due_date,priority) VALUES(%s,%s,%s,%s,%s,%s) RETURNING id,title,due_date,priority,done,created_at,completed_at",(task_id,owner,doc_id,body.title,body.due_date,body.priority)).fetchone()
    return serial(row)


@app.patch("/api/tasks/{task_id}")
def update_task(task_id: str, body: TaskPatch, owner: str = Depends(auth_user)):
    data=body.model_dump(exclude_unset=True)
    if "priority" in data and data["priority"] not in ("low","medium","high"): raise HTTPException(400,"Invalid priority.")
    with db() as conn:
        row=conn.execute("SELECT id FROM study_tasks WHERE id=%s AND owner_id=%s",(task_id,owner)).fetchone()
        if not row: raise HTTPException(404,"Task not found.")
        for key,value in data.items():
            if key == "done": conn.execute("UPDATE study_tasks SET done=%s,completed_at=CASE WHEN %s THEN now() ELSE NULL END WHERE id=%s AND owner_id=%s",(value,value,task_id,owner))
            else: conn.execute(f"UPDATE study_tasks SET {key}=%s WHERE id=%s AND owner_id=%s",(value,task_id,owner))
        result=conn.execute("SELECT id,title,due_date,priority,done,created_at,completed_at FROM study_tasks WHERE id=%s",(task_id,)).fetchone()
    return serial(result)


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        cur=conn.execute("DELETE FROM study_tasks WHERE id=%s AND owner_id=%s",(task_id,owner))
        if cur.rowcount==0: raise HTTPException(404,"Task not found.")
    return {"deleted":True}


@app.get("/api/documents/{doc_id}/flashcards")
def flashcards(doc_id: str, owner: str = Depends(auth_user)):
    with db() as conn:
        owned_doc(conn,owner,doc_id)
        summary=conn.execute("SELECT content FROM summaries WHERE doc_id=%s",(doc_id,)).fetchone()
        reviews=conn.execute("SELECT card_key,front,back,repetitions,interval_days,ease_factor,due_at,last_reviewed_at FROM flashcard_reviews WHERE doc_id=%s AND owner_id=%s",(doc_id,owner)).fetchall()
    if not summary: return {"cards":[],"reviews":[]}
    content=summary["content"]
    cards=[]
    for item in content.get("important_concepts",[]): cards.append({"front":item["name"],"back":item["explanation"]})
    for item in content.get("definitions",[]): cards.append({"front":item["term"],"back":item["definition"]})
    for i,item in enumerate(content.get("key_takeaways",[])): cards.append({"front":f"Key takeaway {i+1}","back":item})
    for c in cards: c["key"]=hashlib.sha256((c["front"]+"|"+c["back"]).encode()).hexdigest()[:32]
    return {"cards":cards,"reviews":[serial(x) for x in reviews]}


@app.post("/api/documents/{doc_id}/flashcards/review")
def review_flashcard(doc_id: str, body: ReviewBody, owner: str = Depends(auth_user)):
    if body.quality < 0 or body.quality > 5: raise HTTPException(400,"Quality must be 0-5.")
    key=hashlib.sha256((body.front+"|"+body.back).encode()).hexdigest()[:32]
    with db() as conn:
        owned_doc(conn,owner,doc_id)
        old=conn.execute("SELECT repetitions,interval_days,ease_factor FROM flashcard_reviews WHERE owner_id=%s AND doc_id=%s AND card_key=%s",(owner,doc_id,key)).fetchone()
        reps=old["repetitions"] if old else 0; interval=old["interval_days"] if old else 0; ease=old["ease_factor"] if old else 2.5
        if body.quality < 3: reps=0; interval=1
        else:
            reps+=1
            interval=1 if reps==1 else 6 if reps==2 else max(1,round(interval*ease))
        ease=max(1.3,ease+(0.1-(5-body.quality)*(0.08+(5-body.quality)*0.02)))
        due=date.today()+timedelta(days=interval)
        conn.execute("""INSERT INTO flashcard_reviews(id,owner_id,doc_id,card_key,front,back,repetitions,interval_days,ease_factor,due_at,last_reviewed_at)
          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) ON CONFLICT(owner_id,doc_id,card_key) DO UPDATE SET
          front=excluded.front,back=excluded.back,repetitions=excluded.repetitions,interval_days=excluded.interval_days,
          ease_factor=excluded.ease_factor,due_at=excluded.due_at,last_reviewed_at=now()""",
          (uuid.uuid4().hex,owner,doc_id,key,body.front,body.back,reps,interval,ease,due))
    return {"card_key":key,"repetitions":reps,"interval_days":interval,"ease_factor":round(ease,2),"due_at":due.isoformat()}


@app.post("/api/documents/{doc_id}/simplify")
def simplify(doc_id: str, body: SimplifyBody, owner: str = Depends(auth_user)):
    with db() as conn:
        owned_doc(conn,owner,doc_id)
        pages=conn.execute("SELECT text FROM pages WHERE doc_id=%s",(doc_id,)).fetchall()
        if not any(body.text.strip() in page["text"] for page in pages):
            raise HTTPException(400,"The passage must come from this uploaded document.")
    return {"simplified":simplify_passage(body.text)}


@app.get("/api/progress")
def progress(owner: str = Depends(auth_user)):
    with db() as conn:
        stats=conn.execute("""SELECT (SELECT count(*) FROM documents WHERE owner_id=%s) documents,
          (SELECT count(*) FROM summaries s JOIN documents d ON d.id=s.doc_id WHERE d.owner_id=%s) summaries,
          (SELECT count(*) FROM chat_messages WHERE owner_id=%s AND role='user') questions,
          (SELECT count(*) FROM quiz_attempts WHERE owner_id=%s) quiz_attempts,
          (SELECT COALESCE(avg(score::float/NULLIF(total,0)*100),0) FROM quiz_attempts WHERE owner_id=%s) average_score,
          (SELECT COALESCE(sum(duration_seconds),0) FROM study_sessions WHERE owner_id=%s) study_seconds""",(owner,owner,owner,owner,owner,owner)).fetchone()
        attempts=conn.execute("SELECT a.id,a.score,a.total,a.created_at,d.title FROM quiz_attempts a JOIN documents d ON d.id=a.doc_id WHERE a.owner_id=%s ORDER BY a.created_at DESC LIMIT 50",(owner,)).fetchall()
        sessions=conn.execute("SELECT duration_seconds,completed_at FROM study_sessions WHERE owner_id=%s ORDER BY completed_at DESC LIMIT 50",(owner,)).fetchall()
        activity_days=conn.execute("SELECT completed_at::date AS day FROM study_sessions WHERE owner_id=%s UNION SELECT created_at::date AS day FROM quiz_attempts WHERE owner_id=%s",(owner,owner)).fetchall()
    days={x["day"].isoformat() for x in activity_days}
    streak=0; day=date.today()
    while day.isoformat() in days: streak+=1; day-=timedelta(days=1)
    return {"stats":dict(stats),"attempts":[serial(x) for x in attempts],"sessions":[serial(x) for x in sessions],"streak_days":streak}


@app.post("/api/sessions")
def save_session(body: SessionBody, owner: str = Depends(auth_user)):
    session_id=uuid.uuid4().hex
    with db() as conn:
        if body.doc_id: owned_doc(conn,owner,body.doc_id)
        conn.execute("INSERT INTO study_sessions(id,owner_id,doc_id,duration_seconds) VALUES(%s,%s,%s,%s)",(session_id,owner,body.doc_id,body.duration_seconds))
    return {"id":session_id,"saved":True}


@app.get("/api/settings")
def settings(owner: str = Depends(auth_user)):
    providers=[p for p,k in (("Gemini","GEMINI_API_KEY"),("Groq","GROQ_API_KEY")) if os.getenv(k)]
    s=get_settings()
    return {"ai_configured":bool(providers),"providers":providers,"max_upload_mb":s.max_upload_mb,"max_pages":s.max_pages,
            "max_text_chars":s.max_text_chars,"retention_days":s.retention_days,"database":"Neon PostgreSQL","auth":"Clerk"}


@app.get("/api/exports/{doc_id}/{kind}")
def export_doc(doc_id: str, kind: str, owner: str = Depends(auth_user)):
    with db() as conn:
        doc=owned_doc(conn,owner,doc_id)
        summary=conn.execute("SELECT content FROM summaries WHERE doc_id=%s",(doc_id,)).fetchone()
        quiz=conn.execute("SELECT questions FROM quizzes WHERE doc_id=%s ORDER BY created_at DESC LIMIT 1",(doc_id,)).fetchone()
        chat=conn.execute("SELECT role,content FROM chat_messages WHERE doc_id=%s AND owner_id=%s ORDER BY created_at",(doc_id,owner)).fetchall()
    title=doc["title"]
    builders={
      "summary": lambda: summary_md(title,summary["content"]) if summary else None,
      "key-points": lambda: key_points_md(title,summary["content"]["key_takeaways"]) if summary else None,
      "quiz": lambda: quiz_md(title,quiz["questions"]) if quiz else None,
      "answer-key": lambda: answer_key_md(title,quiz["questions"]) if quiz else None,
      "explanations": lambda: explanations_md(title,quiz["questions"]) if quiz else None,
      "qa-history": lambda: qa_history_md(title,[{"role":x["role"],"content":x["content"] if x["role"]=="assistant" else x["content"]} for x in chat]) if chat else None,
    }
    if kind not in builders: raise HTTPException(404,"Unknown export type.")
    content=builders[kind]()
    if not content: raise HTTPException(404,"This study material has not been generated yet.")
    safe=re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-")[:50] or "document"
    with db() as conn: log_activity(conn,owner,"export",doc_id,kind)
    return Response(content,media_type="text/markdown; charset=utf-8",headers={"Content-Disposition":f'attachment; filename="lunara-{safe}-{kind}.md"'})
