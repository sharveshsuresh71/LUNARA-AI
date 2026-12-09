# LUNARA AI — Handover Prompt

Paste this into a new session to continue the work.

---

You are continuing development of **LUNARA AI**, a Streamlit study companion that turns PDFs and pasted notes into summaries, source-verified answers and practice quizzes. Project root: `lunara/`. Entry point: `app.py`. Read `README.md` and `lunara/` first.

**Non-negotiable rules (from the product spec):**
1. Answers are grounded only in the uploaded document. If no verified evidence exists, show `Not found in the uploaded document.`
2. Quotations must pass `retrieval.find_quote` against stored text before display. Page numbers come from stored chunk metadata, never from the model.
3. Quiz questions must be verifiable against the document and have 4 distinct options.
4. API keys are read from environment variables on the server only. Never render or log them.
5. Document text is not written to logs.
6. Do not add third-party branding or credits. The brand is LUNARA only.

**Current state:**
- Working: PDF/text intake and validation, PyMuPDF extraction with page numbers, scanned-PDF detection (OCR message), normalization, chunking, BM25 retrieval, Gemini/Groq client with timeouts/retries, validated summary/Q&A/quiz services, quiz grading, six Markdown exports, SQLite persistence with owner scoping and cascading delete, all nine pages, responsive CSS, logo and favicon.
- Tests: `pytest -q` (18 tests, no API key needed). Headless UI flows were run with stubbed model responses.
- NOT yet verified: live calls to Gemini or Groq, a real browser upload through the file widget, and a Hugging Face Space deployment.

**Known gaps / next steps (priority order):**
1. Run a live end-to-end test with a real `GEMINI_API_KEY` or `GROQ_API_KEY`; confirm JSON mode and model names in `lunara/config.py` still exist.
2. Add user accounts (replace `views.owner_id()`); the storage layer already filters by `owner_id`.
3. The workspace token lives in the `?ws=` URL parameter, so anyone with the link can open that workspace. Accounts fix this.
4. Summaries send spread-sampled passages (`LUNARA_CONTEXT_BUDGET`). Very long documents are represented by sampling, not full map-reduce.
5. Optional: embedding retrieval behind `BM25Index.search`, OCR support, Postgres for multi-instance deployment.
6. Mobile layout checked at 390px width only; test on real devices.
