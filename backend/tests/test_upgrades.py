"""Tests for full-document summaries, retention purge and the summary budget logic."""
from datetime import datetime, timedelta, timezone

import pytest

from lunara import db, services
from lunara.config import Settings
from lunara.pdf_processing import Chunk, ExtractedDocument, PageText


def _chunks(n: int, size: int) -> list[Chunk]:
    return [Chunk(index=i, page_start=i + 1, page_end=i + 1, text=("word " * (size // 5))[:size]) for i in range(n)]


def test_group_chunks_respects_budget():
    chunks = _chunks(10, 100)
    groups = services._group_chunks(chunks, 250)
    assert sum(len(g) for g in groups) == 10
    assert all(sum(len(c.text) for c in g) <= 250 for g in groups)


def test_short_document_summarised_in_one_call(monkeypatch):
    calls = []

    def fake(system, user, schema, settings=None):
        calls.append(system)
        return {"overview": "ok", "key_takeaways": ["a", "b", "c", "d", "e"], "important_concepts": [],
                "definitions": [], "important_facts": [], "simplified_explanation": "x", "revision_notes": []}

    monkeypatch.setattr(services, "generate_json", fake)
    settings = Settings(context_budget_chars=10_000)
    services.generate_summary("T", _chunks(3, 200), settings)
    assert len(calls) == 1


def test_long_document_is_mapped_before_summary(monkeypatch):
    seen_notes_calls = []

    def fake(system, user, schema, settings=None):
        if schema == services.NOTES_SCHEMA:
            seen_notes_calls.append(user)
            return {"notes": ["fact about section"]}
        assert "fact about section" in user  # final summary is built from notes, not raw text
        return {"overview": "ok", "key_takeaways": ["a", "b", "c", "d", "e"], "important_concepts": [],
                "definitions": [], "important_facts": [], "simplified_explanation": "x", "revision_notes": []}

    monkeypatch.setattr(services, "generate_json", fake)
    settings = Settings(context_budget_chars=1_000)
    result = services.generate_summary("T", _chunks(20, 300), settings)
    assert len(seen_notes_calls) >= 2  # every section was summarised, not just a sample
    assert len(result["key_takeaways"]) == 5


def test_purge_removes_only_expired_documents(tmp_path, monkeypatch):
    doc = ExtractedDocument(pages=[PageText(1, "hello world")], page_count=1, char_count=11)
    old_id = db.save_document("owner-retention", "Old", "old.txt", "text", doc, [], None)
    new_id = db.save_document("owner-retention", "New", "new.txt", "text", doc, [], None)
    long_ago = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat(timespec="seconds")
    with db.connect() as c:
        c.execute("UPDATE documents SET created_at=? WHERE id=?", (long_ago, old_id))

    removed = db.purge_expired(30)
    assert removed == 1
    assert db.get_document("owner-retention", old_id) is None
    assert db.get_document("owner-retention", new_id) is not None


def test_purge_disabled_when_zero():
    assert db.purge_expired(0) == 0
