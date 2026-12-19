# LUNARA AI 3.0

**Turn documents into knowledge. Learn beyond limits.**

LUNARA is a document-first study workspace. Upload a PDF or paste notes, then turn the material into source-grounded explanations, revision material, quizzes and active-recall reviews. The application is split into a Next.js frontend on Vercel and a FastAPI backend on Render, with Clerk authentication and Neon PostgreSQL persistence. Use the pooled Neon connection string (the hostname includes `-pooler`) for the Render request path.

## Product features carried forward from the original ZIP

The original ZIP contained a fuller Streamlit study application than the earlier Next.js prototype. The upgrade carries those study workflows into the single `/app` workspace:

- **Dashboard:** document totals, generated summaries, questions asked, quiz averages, recent activity and continue-learning shortcuts.
- **My Library:** upload PDFs, paste notes, filter by ready/summary/quiz status, open and permanently delete documents.
- **Document Workspace:** page-aware extracted text, in-document search, original PDF download and explain-this-page simplification.
- **Ask LUNARA:** document-only Q&A, saved chat history, source quotations checked against stored text and page references where available.
- **AI Summaries:** overview, exactly five takeaways, important concepts, definitions, facts, simplified explanation and revision notes.
- **Practice Quizzes:** five multiple-choice questions, four distinct options, verified source quotations, explanations, scoring and saved attempt history.
- **Flashcards:** generated from concepts, definitions and key takeaways; Again/Hard/Good/Easy review ratings use an SM-2-style interval scheduler.
- **Study Planner:** per-document tasks with due dates, priority and completion state.
- **Learning Progress:** quiz performance, study time, recent attempts and consecutive study-day streak.
- **Focus timer:** 25-minute Pomodoro-style timer; completed sessions are stored against the signed-in account.
- **Export Center:** Markdown exports for summaries, key points, quiz questions, answer key, explanations and Q&A history.
- **Settings:** provider configuration and processing limits.

## Architecture

```text
Browser
  └─ Next.js 14 + React + Clerk (Vercel)
       └─ Bearer session JWT from Clerk
            └─ FastAPI (Render)
                 ├─ Clerk JWKS / RS256 verification
                 ├─ PyMuPDF page extraction
                 ├─ BM25 retrieval + quote verification
                 ├─ Gemini / Groq structured generation
                 └─ Neon PostgreSQL (documents, pages, chunks, summaries,
                    quizzes, attempts, chats, tasks, flashcard reviews, sessions)
```

All data reads and writes are scoped by the verified Clerk `sub` claim. The backend never accepts an owner ID from the browser. Uploaded PDF bytes and extracted page/chunk text are stored in Neon so Render's ephemeral filesystem is not the document store. AI provider keys exist only in Render environment variables.

## Local development

### Frontend

```bash
npm install
cp .env.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, and `NEXT_PUBLIC_API_BASE_URL` in `.env.local`.

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Set `DATABASE_URL`, `CLERK_ISSUER`, `CLERK_JWKS_URL`, `FRONTEND_ORIGINS`, and at least one AI key in the backend environment. The backend creates its tables at startup.

## Deployment

See [DEPLOY.md](DEPLOY.md). Vercel serves the Next.js frontend from the repository root. Render deploys `backend/` using the included `render.yaml`. Neon supplies the PostgreSQL connection string.

## Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Vercel | Clerk browser SDK |
| `CLERK_SECRET_KEY` | Vercel | Clerk server-side middleware |
| `NEXT_PUBLIC_API_BASE_URL` | Vercel | Render API URL |
| `DATABASE_URL` | Render | Neon PostgreSQL connection string (`sslmode=require`) |
| `CLERK_ISSUER` | Render | Clerk session JWT issuer URL |
| `CLERK_JWKS_URL` | Render | Clerk public signing keys URL |
| `FRONTEND_ORIGINS` | Render | Comma-separated Vercel + localhost origins |
| `GEMINI_API_KEY` / `GROQ_API_KEY` | Render | At least one AI provider |

Use the placeholders in `.env.example`; never commit real credentials. The Clerk publishable key is designed to be public. The Clerk secret key, database URL and AI keys must remain server-side.

## Important boundaries

- **Scanned PDFs:** the original extraction pipeline detects image-only/scanned PDFs and reports that OCR is needed. OCR is not included in this release.
- **PDF limits:** default 20 MB and 600 pages; configurable on Render. Very large documents may need a dedicated object store and background processing queue.
- **AI grounding:** Q&A answers are only accepted when at least one quoted passage is found in the retrieved source text. If no verified evidence exists, LUNARA returns `Not found in the uploaded document.` Quiz questions are also rejected unless their source quote is present in the document.
- **Long summaries:** the original map/reduce notes pipeline is retained for long documents within the configured context budget.
- **AI keys:** at least one Gemini or Groq key is required for generated study material.
- **Free hosting:** Render free web services may spin down when idle; Neon and Render free-tier limits/retention are controlled by those providers and can change.

## Study-app patterns referenced

The feature design uses common, independently implemented patterns seen in open-source study products: document-grounded study sessions and planner workflows (StudyOS), plus SM-2-style spaced-repetition reviews and multi-mode recall (Memori). No external repository code is vendored into LUNARA.

- https://github.com/kavindamihiran/AI-Study-Assistant
- https://github.com/DoradoDevs/ai-study-flashcards-app

## Test commands

```bash
npm test
cd backend
pip install -r requirements-dev.txt
pytest -q
```

The frontend tests cover source retrieval/validation, product branding, authentication wiring and the workspace feature surface. Backend source tests cover PDF parsing, page references, retrieval, quote verification and long-document summary logic. Live Clerk, Neon, Render and Gemini/Groq credentials are required for full deployment smoke tests.

## Guest mode and accounts

- **Guest mode (default):** `/app` works without signing in. The browser keeps a random guest ID (`lunara-guest-id` in localStorage) and sends it as `X-Guest-Id`. Guest data is stored in Neon under `guest:<id>` and is limited to `LUNARA_GUEST_MAX_DOCS` documents (default 10). Anyone who clears browser storage starts a new guest library, and guest libraries are not merged into an account when the user signs up.
- **Accounts (optional):** when Clerk keys are set, a signed-in request sends `Authorization: Bearer <session JWT>`, which the backend verifies against Clerk JWKS. A bearer token that fails verification is rejected; it never falls back to guest mode.
- Guest IDs and Clerk user IDs use separate owner prefixes, so guest data cannot be read through an account and vice versa.
