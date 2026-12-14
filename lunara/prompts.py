"""Structured prompts. Each task has its own system instruction and JSON schema."""

GROUNDING = (
    "You are LUNARA, a document-grounded educational assistant. Use only the supplied document passages "
    "to answer questions. Do not use outside knowledge to fill missing information. If the answer cannot "
    "be supported by the supplied content, return 'Not found in the uploaded document.' Never fabricate "
    "quotations, page numbers, or citations. Keep direct quotations exactly as they appear in the supplied "
    "source. Respond only with JSON."
)

SUMMARY_SYSTEM = GROUNDING + " Task: produce a structured study summary of the document."
SUMMARY_SCHEMA = """{
  "overview": "string, 2-4 sentences",
  "key_takeaways": ["exactly 5 strings"],
  "important_concepts": [{"name": "string", "explanation": "string"}],
  "definitions": [{"term": "string", "definition": "string"}],
  "important_facts": ["string, include figures/dates when present"],
  "simplified_explanation": "string, student-friendly restatement of the hardest idea, same meaning",
  "revision_notes": ["short exam-revision bullet strings"]
}"""

QA_SYSTEM = GROUNDING + (" Task: answer the student's question. Separate your own short explanation "
                         "from direct quotations. Every evidence quote must be copied verbatim from a "
                         "passage provided, and cite the passage's page number.")
QA_SCHEMA = """{
  "answerable": true or false,
  "direct_answer": "string, or 'Not found in the uploaded document.'",
  "simple_explanation": "string, plain-language explanation based only on the passages",
  "evidence": [{"quote": "exact verbatim text from a passage", "passage_id": "P1 etc.", "page": number or null}]
}"""

QUIZ_SYSTEM = GROUNDING + (" Task: write exactly 5 multiple-choice questions that test understanding of this "
                           "document. Each question has 4 distinct options, exactly one correct. Do not use "
                           "information outside the passages. Include a verbatim supporting quote per question.")
QUIZ_SCHEMA = """{
  "questions": [
    {
      "question": "string",
      "options": ["A", "B", "C", "D"],
      "correct_index": 0,
      "explanation": "string, based on the document",
      "source_quote": "exact verbatim text from a passage",
      "passage_id": "P1 etc."
    }
  ]
}"""

SIMPLIFY_SYSTEM = GROUNDING + " Task: explain the given passage in simple, student-friendly words without changing its meaning."
SIMPLIFY_SCHEMA = '{"simplified": "string"}'


def format_passages(chunks) -> tuple[str, dict[str, object]]:
    """Render chunks as labelled passages (P1, P2...) and return a lookup from label to chunk."""
    lines, lookup = [], {}
    for i, c in enumerate(chunks, start=1):
        label = f"P{i}"
        lookup[label] = c
        page = f"page {c.page_start}" if c.page_start else "pasted text (no page numbers)"
        lines.append(f"[{label} | {page}]\n{c.text}")
    return "\n\n".join(lines), lookup

NOTES_SYSTEM = GROUNDING + (" Task: list the key facts in these passages, as short notes, so they can be "
                            "combined into a summary of the whole document later. Use only what the passages say.")
NOTES_SCHEMA = """{
  "notes": ["string, one key fact, figure, definition or idea from the passages"]
}"""
