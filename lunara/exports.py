"""Markdown export builders. Output contains only stored, verified content."""
from __future__ import annotations

from typing import Any


def _page(p: int | None) -> str:
    return f"Page {p}" if p else "Page not available"


def summary_md(title: str, s: dict[str, Any]) -> str:
    out = [f"# Summary: {title}", "", "## Overview", s["overview"], "", "## Five key takeaways"]
    out += [f"{i}. {t}" for i, t in enumerate(s["key_takeaways"], 1)]
    out += ["", "## Important concepts"]
    out += [f"- **{c['name']}**: {c['explanation']}" for c in s["important_concepts"]] or ["_None identified._"]
    out += ["", "## Definitions"]
    out += [f"- **{d['term']}**: {d['definition']}" for d in s["definitions"]] or ["_None identified._"]
    out += ["", "## Important facts"]
    out += [f"- {f}" for f in s["important_facts"]] or ["_None identified._"]
    out += ["", "## Simplified explanation", s["simplified_explanation"] or "_Not generated._", "",
            "## Revision notes"]
    out += [f"- {n}" for n in s["revision_notes"]] or ["_None._"]
    return "\n".join(out) + "\n"


def key_points_md(title: str, takeaways: list[str]) -> str:
    out = [f"# Key points: {title}", ""]
    out += [f"{i}. {t}" for i, t in enumerate(takeaways, 1)]
    return "\n".join(out) + "\n"


def quiz_md(title: str, questions: list[dict[str, Any]]) -> str:
    out = [f"# Practice quiz: {title}", ""]
    for i, q in enumerate(questions, 1):
        out.append(f"## Question {i}")
        out.append(q["question"])
        out.append("")
        for j, opt in enumerate(q["options"]):
            out.append(f"- {'ABCD'[j]}. {opt}")
        out.append("")
    return "\n".join(out) + "\n"


def answer_key_md(title: str, questions: list[dict[str, Any]]) -> str:
    out = [f"# Answer key: {title}", ""]
    for i, q in enumerate(questions, 1):
        out.append(f"{i}. **{'ABCD'[q['correct_index']]}. {q['options'][q['correct_index']]}** "
                   f"({_page(q.get('page'))})")
    return "\n".join(out) + "\n"


def explanations_md(title: str, questions: list[dict[str, Any]]) -> str:
    out = [f"# Explanations: {title}", ""]
    for i, q in enumerate(questions, 1):
        out += [f"## Question {i}", q["question"], "",
                f"**Correct answer:** {'ABCD'[q['correct_index']]}. {q['options'][q['correct_index']]}", "",
                f"**Explanation:** {q['explanation']}", "",
                f"> {q['source_quote']}", f"> — {_page(q.get('page'))}", ""]
    return "\n".join(out) + "\n"


def qa_history_md(title: str, messages: list[dict[str, Any]]) -> str:
    out = [f"# Question and answer history: {title}", ""]
    pending_q = None
    for m in messages:
        if m["role"] == "user":
            pending_q = m["content"]
            continue
        content = m["content"] if isinstance(m["content"], dict) else {"direct_answer": str(m["content"]),
                                                                       "evidence": []}
        out += [f"## Q: {pending_q or '(question not recorded)'}", "",
                f"**Answer:** {content.get('direct_answer', '')}", ""]
        if content.get("simple_explanation"):
            out += [f"**Explanation (AI-generated):** {content['simple_explanation']}", ""]
        for ev in content.get("evidence", []):
            out += [f"**Source quotation ({_page(ev.get('page'))}):**", f"> {ev['quote']}", ""]
    return "\n".join(out) + "\n"
