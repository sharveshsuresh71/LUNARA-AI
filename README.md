---
title: LUNARA AI
emoji: ✦
colorFrom: purple
colorTo: indigo
sdk: streamlit
sdk_version: "1.40.0"
app_file: app.py
pinned: false
short_description: Turn documents into knowledge. Learn beyond limits.
---

# LUNARA AI

**Turn documents into knowledge. Learn beyond limits.**

LUNARA is a study companion for PDFs and notes. Upload a document and get:

- **Structured summaries**: overview, five key takeaways, concepts, definitions, facts, simplified explanation, revision notes.
- **Document-grounded Ask LUNARA**: answers come with the exact quotation from your document and its page number.
- **Source verification**: every quotation is checked against the extracted text. Quotes that cannot be found are discarded, and answers without verified evidence say *Not found in the uploaded document.*
- **Five-question practice quizzes** built only from your document, with explanations and source passages.
- **Learning progress** from your real activity, and **Markdown exports** of all study material.

## How it works

1. **Intake**: PDF validation (type, header, size, page count, password), text extraction per page with PyMuPDF, Unicode and whitespace normalization, and chunking that never crosses a page boundary, so every passage has an exact page reference.
   Scanned PDFs with no selectable text are rejected with a clear message that OCR is needed.
2. **Retrieval**: BM25 lexical ranking over chunks selects the passages for each question. Summaries and quizzes sample the whole document within a context budget.
3. **Generation**: Gemini or Groq is called server-side in JSON mode with task-specific prompts and schemas. Timeouts, retries with backoff, rate-limit and auth errors are handled with friendly messages.
4. **Validation**: quotes must appear in the retrieved passages, page numbers come from stored metadata (never from the model), quiz questions need four distinct options and a verifiable source quote, and malformed output is retried or reported.

## Project structure

```
app.py                  Streamlit entry point
lunara/                 App code (views, services, storage, retrieval)
tests/                  Tests (no API key needed)
assets/                 Favicon
.streamlit/config.toml  Theme and server settings
requirements.txt        App dependencies
website/                Landing page for Vercel (static HTML, no build step)
DEPLOY.md               Step-by-step deployment guide
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add GEMINI_API_KEY and/or GROQ_API_KEY
export $(grep -v '^#' .env | xargs)
streamlit run app.py
```

Tests: `pip install -r requirements.test.txt && pytest -q`

## Environment variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | one of the two keys | — | Google Gemini API key (server-side only) |
| `GROQ_API_KEY` | one of the two keys | — | Groq API key (server-side only) |
| `LLM_PROVIDER` | no | `auto` | `auto`, `gemini` or `groq` |
| `GEMINI_MODEL` | no | `gemini-2.5-flash` | Gemini model name |
| `GROQ_MODEL` | no | `llama-3.3-70b-versatile` | Groq model name |
| `LLM_TIMEOUT_SECONDS` | no | `60` | Per-request timeout |
| `LLM_MAX_RETRIES` | no | `2` | Retries for rate limits, 5xx and timeouts |
| `LUNARA_MAX_UPLOAD_MB` | no | `20` | Upload size limit |
| `LUNARA_MAX_PAGES` | no | `600` | Page limit |
| `LUNARA_TOP_K` | no | `5` | Passages retrieved per question |
| `LUNARA_DATA_DIR` | no | `./data` | Location of the SQLite database and stored PDFs |

## Deploy to Hugging Face Spaces

1. Create a new Space with the **Streamlit** SDK.
2. Upload this repository (or push it with git).
3. In **Settings → Variables and secrets**, add `GEMINI_API_KEY` and/or `GROQ_API_KEY` as **secrets**. Do not put keys in code or in the README.
4. Optional: add `LUNARA_DATA_DIR=/data` as a variable if the Space has persistent storage enabled, so documents survive restarts.
5. The Space builds from `requirements.txt` and starts `app.py`.

## Privacy and limits

- Documents are stored in SQLite and a local folder on the server. Document text is not written to application logs.
- Text is sent to the configured AI provider only to generate summaries, answers and quizzes.
- **There are no user accounts yet.** Each workspace is identified by a random `?ws=` token in the page URL, which keeps your library across refreshes. Anyone who has the full link can open that workspace, so keep it private. Real accounts are the next step (see Architecture).
- Scanned PDFs need OCR first. Password-protected PDFs are not supported.
- AI can make mistakes. LUNARA verifies quotations against your document, but check important points against the source.

## Architecture

```
app.py                  Streamlit entry point (layout, sidebar navigation)
lunara/
  views.py              All nine pages and their UI logic
  theme.py              Brand tokens, logo SVG, global CSS
  config.py             Environment-driven settings and paths
  pdf_processing.py     Validation, PyMuPDF extraction, normalization, chunking
  retrieval.py          BM25 index, spread sampling, quote verification
  llm.py                Gemini/Groq client, JSON parsing, retries
  prompts.py            Task prompts and JSON schemas
  services.py           Summary, Q&A, quiz generation, grading (validated outputs)
  exports.py            Markdown export builders
  db.py                 SQLite schema and data access (owner-scoped)
tests/                  Pipeline and validation tests (no API key needed)
```

**Authentication-ready:** every table is keyed by `owner_id`, and every read and write in `db.py` filters on it. Adding accounts means replacing `views.owner_id()` with the signed-in user's id; the storage layer needs no change.

**Possible next steps:** user accounts, embedding-based retrieval behind the same `retrieve` interface, OCR support, and a shared Postgres database for multi-instance deployments.
