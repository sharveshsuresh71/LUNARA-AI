"""Grounded AI features. Every model output is validated against the stored document before use."""
from __future__ import annotations

from typing import Any

from lunara.config import Settings, get_settings
from lunara.errors import MalformedOutput, ProviderError
from lunara.llm import generate_json
from lunara.pdf_processing import Chunk
from lunara.prompts import (
    QA_SCHEMA, QA_SYSTEM, QUIZ_SCHEMA, QUIZ_SYSTEM, SIMPLIFY_SCHEMA, SIMPLIFY_SYSTEM,
    NOTES_SCHEMA, NOTES_SYSTEM, SUMMARY_SCHEMA, SUMMARY_SYSTEM, format_passages,
)
from lunara.retrieval import BM25Index, find_quote

NOT_FOUND = "Not found in the uploaded document."
QUIZ_SIZE = 5


def _str(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def _str_list(v: Any) -> list[str]:
    if not isinstance(v, list):
        return []
    return [s.strip() for s in v if isinstance(s, str) and s.strip()]


# ---------- summary ----------

def _group_chunks(chunks: list[Chunk], budget: int) -> list[list[Chunk]]:
    """Split chunks into consecutive groups that each fit the character budget."""
    groups: list[list[Chunk]] = []
    current: list[Chunk] = []
    used = 0
    for c in chunks:
        n = len(c.text)
        if current and used + n > budget:
            groups.append(current)
            current, used = [], 0
        current.append(c)
        used += n
    if current:
        groups.append(current)
    return groups


def _reduce_to_notes(chunks: list[Chunk], settings: Settings) -> list[Chunk]:
    """Map step: summarise each section into notes. Repeats until the notes fit the budget."""
    budget = settings.context_budget_chars
    while sum(len(c.text) for c in chunks) > budget:
        reduced: list[Chunk] = []
        for group in _group_chunks(chunks, budget):
            passages, _ = format_passages(group)
            raw = generate_json(NOTES_SYSTEM, f"Passages:\n\n{passages}", NOTES_SCHEMA, settings)
            notes = _str_list(raw.get("notes"))
            if not notes:
                continue
            reduced.append(Chunk(index=len(reduced), page_start=None, page_end=None,
                                 text="\n".join(f"- {n}" for n in notes)))
        if not reduced or sum(len(c.text) for c in reduced) >= sum(len(c.text) for c in chunks):
            raise ProviderError("The document is too long to summarise in one pass. Try a shorter file.")
        chunks = reduced
    return chunks


def generate_summary(title: str, chunks: list[Chunk], settings: Settings | None = None) -> dict[str, Any]:
    """Summarise the whole document. Long documents are summarised section by section first."""
    settings = settings or get_settings()
    source = _reduce_to_notes(chunks, settings)
    passages, _ = format_passages(source)
    user = (f"Document title: {title}\n\nPassages covering the document:\n\n{passages}\n\n"
            "Write the summary. Exactly five key takeaways. Do not add facts that are not in the passages.")
    last: Exception | None = None
    for _ in range(2):
        try:
            raw = generate_json(SUMMARY_SYSTEM, user, SUMMARY_SCHEMA, settings)
            return validate_summary(raw)
        except MalformedOutput as exc:
            last = exc
    raise ProviderError("The summary could not be generated in a valid format. Please regenerate.",
                        detail=getattr(last, "detail", None))


def validate_summary(raw: dict[str, Any]) -> dict[str, Any]:
    takeaways = _str_list(raw.get("key_takeaways"))
    overview = _str(raw.get("overview"))
    if not overview or len(takeaways) < 5:
        raise MalformedOutput("Summary incomplete.", detail="missing overview or takeaways")

    def pairs(key: str, a: str, b: str) -> list[dict[str, str]]:
        out = []
        for item in raw.get(key) or []:
            if isinstance(item, dict) and _str(item.get(a)) and _str(item.get(b)):
                out.append({a: _str(item[a]), b: _str(item[b])})
        return out

    return {
        "overview": overview,
        "key_takeaways": takeaways[:5],
        "important_concepts": pairs("important_concepts", "name", "explanation"),
        "definitions": pairs("definitions", "term", "definition"),
        "important_facts": _str_list(raw.get("important_facts")),
        "simplified_explanation": _str(raw.get("simplified_explanation")),
        "revision_notes": _str_list(raw.get("revision_notes")),
    }


# ---------- document Q&A ----------

def answer_question(question: str, chunks: list[Chunk], settings: Settings | None = None) -> dict[str, Any]:
    """RAG answer: retrieve passages, ask the model, then keep only verified evidence.

    Returns: {"status": "answered"|"not_found", "direct_answer", "simple_explanation",
              "evidence": [{"quote", "page", "passage"}]}
    """
    settings = settings or get_settings()
    index = BM25Index(chunks)
    hits = index.search(question, top_k=settings.retrieval_top_k)
    if not hits:
        return _not_found()

    retrieved = [h.chunk for h in hits]
    passages, _ = format_passages(retrieved)
    user = f"Question: {question}\n\nPassages:\n\n{passages}"
    try:
        raw = generate_json(QA_SYSTEM, user, QA_SCHEMA, settings)
    except MalformedOutput:
        raise ProviderError("The answer could not be generated in a valid format. Please ask again.")

    if raw.get("answerable") is False:
        return _not_found()

    evidence = []
    for item in raw.get("evidence") or []:
        if not isinstance(item, dict):
            continue
        quote = _str(item.get("quote"))
        source = find_quote(quote, retrieved)  # anti-fabrication: must exist in retrieved text
        if source is None:
            continue
        if any(e["quote"] == quote for e in evidence):
            continue
        evidence.append({"quote": quote, "page": source.page_start, "passage": source.text})

    answer = _str(raw.get("direct_answer"))
    if not evidence or not answer or answer.lower().startswith(NOT_FOUND.lower()[:20]):
        # No verifiable evidence means the answer is not grounded: do not show it as fact.
        return _not_found()

    return {
        "status": "answered",
        "direct_answer": answer,
        "simple_explanation": _str(raw.get("simple_explanation")),
        "evidence": evidence[:3],
    }


def _not_found() -> dict[str, Any]:
    return {"status": "not_found", "direct_answer": NOT_FOUND, "simple_explanation": "", "evidence": []}


# ---------- quiz ----------

def generate_quiz(chunks: list[Chunk], settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    index = BM25Index(chunks)
    sample = index.spread_sample(settings.context_budget_chars)
    passages, _ = format_passages(sample)
    user = (f"Passages:\n\n{passages}\n\nWrite exactly {QUIZ_SIZE} questions. "
            "Options must be distinct. correct_index is 0-3.")
    valid: list[dict[str, Any]] = []
    for _ in range(2):  # one retry if too few questions verify
        try:
            raw = generate_json(QUIZ_SYSTEM, user, QUIZ_SCHEMA, settings)
        except MalformedOutput:
            continue
        valid = validate_quiz(raw.get("questions"), sample)
        if len(valid) >= QUIZ_SIZE:
            break
    if len(valid) < QUIZ_SIZE:
        raise ProviderError(
            f"Only {len(valid)} of {QUIZ_SIZE} questions could be verified against the document. "
            "Please generate the quiz again.")
    return valid[:QUIZ_SIZE]


def validate_quiz(items: Any, chunks: list[Chunk]) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        q = _str(it.get("question"))
        opts = [_str(o) for o in (it.get("options") or []) if isinstance(o, str)]
        ci = it.get("correct_index")
        expl = _str(it.get("explanation"))
        if not q or len(opts) != 4 or len({o.lower() for o in opts}) != 4 or any(not o for o in opts):
            continue
        if not isinstance(ci, int) or isinstance(ci, bool) or not 0 <= ci <= 3 or not expl:
            continue
        source = find_quote(_str(it.get("source_quote")), chunks)
        if source is None:
            continue  # question cannot be tied to the document text
        out.append({
            "question": q, "options": opts, "correct_index": ci, "explanation": expl,
            "source_quote": _str(it.get("source_quote")), "page": source.page_start,
            "passage": source.text,
        })
    return out


def grade_quiz(questions: list[dict[str, Any]], answers: list[int | None]) -> dict[str, Any]:
    correct = 0
    per_question = []
    for q, a in zip(questions, answers):
        is_correct = a is not None and a == q["correct_index"]
        correct += int(is_correct)
        per_question.append({"selected": a, "correct": is_correct})
    total = len(questions)
    return {"score": correct, "total": total, "incorrect": total - correct,
            "percentage": round(100 * correct / total, 1) if total else 0.0,
            "per_question": per_question}


# ---------- simplification ----------

def simplify_passage(text: str, settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    chunk = Chunk(index=0, page_start=None, page_end=None, text=text[:settings.context_budget_chars])
    passages, _ = format_passages([chunk])
    raw = generate_json(SIMPLIFY_SYSTEM, f"Passage:\n\n{passages}", SIMPLIFY_SCHEMA, settings)
    result = _str(raw.get("simplified"))
    if not result:
        raise ProviderError("The simplified explanation could not be generated. Please try again.")
    return result
