import pytest

from lunara import db, services
from lunara.config import get_settings
from lunara.errors import DocumentError, MalformedOutput
from lunara.exports import qa_history_md, quiz_md, summary_md
from lunara.llm import parse_json_object
from lunara.pdf_processing import chunk_document, extract_pdf, normalize_text, text_to_pages, validate_upload
from lunara.retrieval import BM25Index, find_quote
from tests.helpers import make_blank_pdf, make_pdf

S = get_settings()
PHOTO = ("Photosynthesis is the process through which green plants use sunlight to produce food. "
         "Chlorophyll absorbs light energy in the chloroplasts of leaf cells.")
RESP = ("Cellular respiration releases energy from glucose. Mitochondria carry out most of this process "
        "in animal and plant cells alike.")


def test_normalize_joins_wraps_and_keeps_paragraphs():
    raw = "Photo-\nsynthesis is   a\nprocess.\r\n\r\nSecond  para."
    out = normalize_text(raw)
    assert out == "Photosynthesis is a process.\n\nSecond para."


def test_upload_validation_rejects_bad_files():
    with pytest.raises(DocumentError, match="empty"):
        validate_upload(b"", "a.pdf", S)
    with pytest.raises(DocumentError, match="Unsupported"):
        validate_upload(b"%PDF-1.4 x", "a.docx", S)
    with pytest.raises(DocumentError, match="valid PDF"):
        validate_upload(b"not a pdf at all", "a.pdf", S)


def test_extract_preserves_page_numbers_and_chunks_stay_on_page():
    data = make_pdf([PHOTO, RESP])
    doc = extract_pdf(data, S)
    assert doc.page_count == 2
    assert [p.page_no for p in doc.pages] == [1, 2]
    chunks = chunk_document(doc, S)
    assert chunks[0].page_start == 1
    assert chunks[-1].page_start == 2
    assert "Photosynthesis" in doc.pages[0].text


def test_scanned_pdf_reports_ocr_needed():
    with pytest.raises(DocumentError, match="OCR"):
        extract_pdf(make_blank_pdf(2), S)


def test_corrupted_pdf_is_a_clear_error():
    bad = b"%PDF-1.4\n" + b"\x00garbage" * 50
    with pytest.raises(DocumentError):
        extract_pdf(bad, S)


def test_pasted_text_has_no_page_numbers():
    doc = text_to_pages(PHOTO + " " + RESP, S)
    chunks = chunk_document(doc, S)
    assert all(c.page_start is None for c in chunks)


def test_long_text_is_split_into_overlapping_chunks():
    text = " ".join(f"Sentence number {i} explains concept {i}." for i in range(400))
    doc = text_to_pages(text, S)
    chunks = chunk_document(doc, S)
    assert len(chunks) > 3
    assert all(len(c.text) <= S.chunk_chars + 5 for c in chunks)


def test_find_quote_is_the_anti_fabrication_check():
    doc = extract_pdf(make_pdf([PHOTO]), S)
    chunks = chunk_document(doc, S)
    assert find_quote("use sunlight to produce food", chunks) is not None
    assert find_quote("Plants also breathe fire at night", chunks) is None
    assert find_quote("short", chunks) is None  # too short to verify


def test_bm25_ranks_relevant_passage_first():
    doc = extract_pdf(make_pdf([PHOTO, RESP]), S)
    chunks = chunk_document(doc, S)
    idx = BM25Index(chunks)
    hits = idx.search("How do mitochondria release energy?", top_k=2)
    assert hits and hits[0].chunk.page_start == 2
    assert idx.search("quantum chromodynamics gluon", top_k=3) == []


def test_answer_with_verified_quote_returns_page(monkeypatch):
    doc = extract_pdf(make_pdf([PHOTO, RESP]), S)
    chunks = chunk_document(doc, S)

    def fake(system, user, schema, settings=None):
        return {"answerable": True, "direct_answer": "Plants use sunlight to make food.",
                "simple_explanation": "Plants turn light into food.",
                "evidence": [{"quote": "use sunlight to produce food", "passage_id": "P1", "page": 99}]}

    monkeypatch.setattr(services, "generate_json", fake)
    out = services.answer_question("What is photosynthesis?", chunks)
    assert out["status"] == "answered"
    assert out["evidence"][0]["page"] == 1  # page comes from metadata, not the model's 99


def test_answer_with_fabricated_quote_becomes_not_found(monkeypatch):
    doc = extract_pdf(make_pdf([PHOTO]), S)
    chunks = chunk_document(doc, S)

    def fake(*a, **k):
        return {"answerable": True, "direct_answer": "Plants breathe fire.", "simple_explanation": "",
                "evidence": [{"quote": "Plants breathe fire at night and glow", "page": 1}]}

    monkeypatch.setattr(services, "generate_json", fake)
    out = services.answer_question("Do plants breathe fire?", chunks)
    assert out["status"] == "not_found"
    assert out["direct_answer"] == "Not found in the uploaded document."


def test_unsupported_question_skips_model_entirely(monkeypatch):
    doc = extract_pdf(make_pdf([PHOTO]), S)
    chunks = chunk_document(doc, S)
    monkeypatch.setattr(services, "generate_json", lambda *a, **k: pytest.fail("model must not be called"))
    assert services.answer_question("quantum chromodynamics gluon spin", chunks)["status"] == "not_found"


def _q(i, quote="use sunlight to produce food", ci=1):
    return {"question": f"Q{i}?", "options": ["Respiration", "Photosynthesis", "Fermentation", "Digestion"],
            "correct_index": ci, "explanation": "Per the document.", "source_quote": quote}


def test_quiz_validation_drops_bad_questions():
    doc = extract_pdf(make_pdf([PHOTO]), S)
    chunks = chunk_document(doc, S)
    items = [
        _q(1),
        _q(2, quote="A made up sentence that is not in the text."),
        {**_q(3), "options": ["A", "A", "B", "C"]},
        {**_q(4), "correct_index": 7},
        _q(5, ci=1),
    ]
    valid = services.validate_quiz(items, chunks)
    assert [v["question"] for v in valid] == ["Q1?", "Q5?"]
    assert valid[0]["page"] == 1


def test_grading_scores_and_percentage():
    qs = [_q(i) for i in range(5)]
    result = services.grade_quiz(qs, [1, 1, 0, None, 1])
    assert result["score"] == 3 and result["total"] == 5 and result["incorrect"] == 2
    assert result["percentage"] == 60.0


def test_summary_requires_five_takeaways():
    good = {"overview": "o", "key_takeaways": ["a", "b", "c", "d", "e", "f"], "important_concepts": [],
            "definitions": [], "important_facts": [], "simplified_explanation": "s", "revision_notes": []}
    assert len(services.validate_summary(good)["key_takeaways"]) == 5
    with pytest.raises(MalformedOutput):
        services.validate_summary({**good, "key_takeaways": ["a", "b"]})


def test_parse_json_tolerates_fences_and_prose():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('Here you go: {"a": 2} thanks') == {"a": 2}
    with pytest.raises(MalformedOutput):
        parse_json_object("no json here")


def test_storage_isolation_and_cascading_delete():
    owner_a, owner_b = "owner-a-test", "owner-b-test"
    doc = extract_pdf(make_pdf([PHOTO]), S)
    chunks = chunk_document(doc, S)
    doc_id = db.save_document(owner_a, "Bio", "bio.pdf", "pdf", doc, chunks, raw_pdf=make_pdf([PHOTO]))
    assert db.get_document(owner_b, doc_id) is None          # other users cannot see it
    assert db.get_document(owner_a, doc_id) is not None
    db.save_summary(owner_a, doc_id, {"overview": "x"})
    qid = db.save_quiz(owner_a, doc_id, [_q(i) for i in range(5)])
    db.save_attempt(owner_a, qid, doc_id, 3, 5, [1, 1, 0, 0, 1])
    assert db.delete_document(owner_b, doc_id) is False       # other users cannot delete it
    assert db.delete_document(owner_a, doc_id) is True
    assert db.get_summary(doc_id) is None
    assert db.latest_quiz(doc_id) is None
    assert db.load_chunks(doc_id) == []
    assert not db.raw_pdf_path(doc_id).exists()


def test_exports_contain_stored_content():
    s = {"overview": "Overview text", "key_takeaways": [f"t{i}" for i in range(5)], "important_concepts": [],
         "definitions": [], "important_facts": [], "simplified_explanation": "Simple", "revision_notes": ["n"]}
    md = summary_md("Bio", s)
    assert "## Five key takeaways" in md and "1. t0" in md and "5. t4" in md
    qs = [_q(0)]
    assert "A. Respiration" in quiz_md("Bio", qs)
    hist = qa_history_md("Bio", [{"role": "user", "content": "What?"},
                                 {"role": "assistant", "content": {"direct_answer": "Food.", "simple_explanation": "",
                                  "evidence": [{"quote": "use sunlight", "page": 1}]}}])
    assert "## Q: What?" in hist and "> use sunlight" in hist and "Page 1" in hist
