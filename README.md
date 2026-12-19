# LUNARA AI

**Turn documents into knowledge. Learn beyond limits.**

LUNARA AI is a single Next.js application: a cinematic public landing page connected directly to a browser-local study workspace. It turns selectable-text PDFs and pasted notes into structured summaries, document-grounded answers, five-question quizzes, flashcards and study plans.

## Product features

- Cinematic Three.js landing page with GSAP/ScrollTrigger and Lenis motion.
- Responsive learning dashboard with document library, recent documents and activity metrics.
- PDF text extraction with per-page source references (selectable-text PDFs; scanned PDFs require OCR).
- Paste-notes workflow.
- Structured summaries: overview, exactly five takeaways, concepts, definitions, important facts and revision notes.
- Long-document map/reduce summarization instead of silently truncating at a fixed 60,000-character limit.
- Document-grounded AI tutor using page-aware chunking, BM25-style retrieval and exact source-quote verification.
- Five-question multiple-choice quizzes; each question must have four distinct options and a quote verified against the document. Incomplete quizzes are rejected rather than silently returned.
- Flashcards generated from summary concepts and definitions.
- Per-document study checklist, quiz-attempt history and Markdown export.
- Gemini and Groq provider support, server-side keys, request timeouts and retries.
- IndexedDB for larger browser-local workspaces, with migration from the existing `lunara-library-v1` localStorage data and a compatibility fallback.
- API request limits, best-effort per-instance AI rate limiting and baseline security headers.

## One application / route map

| Route | Purpose |
|---|---|
| `/` | Redirects to the cinematic landing page |
| `/landing.html` | Public cinematic landing page |
| `/app` | Main study dashboard and workspace |
| `/hero3d.html` | Reusable 3D workspace hero iframe |
| `/api/extract` | PDF extraction |
| `/api/summary` | Grounded summary generation |
| `/api/ask` | Document-grounded question answering |
| `/api/quiz` | Verified five-question quiz generation |

The Streamlit/Python implementation and duplicate landing-page experiments have been removed from the production project. The production app is Next.js only.

## Local development

Requirements: Node.js 20 or newer.

```bash
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Add at least one AI key to `.env.local` to use summary, tutor and quiz generation. The landing page and local document library can be explored without an AI key.

## Vercel deployment

1. Import this repository into Vercel. Use the repository root as the project root.
2. Framework preset: **Next.js**. Build command: `npm run build`.
3. Add at least one server-side key:
   - `GEMINI_API_KEY` (default model: `gemini-2.5-flash`), or
   - `GROQ_API_KEY` (default model: `llama-3.3-70b-versatile`).
4. Optional overrides: `GEMINI_MODEL`, `GROQ_MODEL`, `LLM_TIMEOUT_MS`.
5. Deploy, then verify `/`, `/landing.html`, `/app`, PDF extraction and each AI route with a small test document.

Never use `NEXT_PUBLIC_` for provider keys. Do not commit `.env.local` or real secrets.

## Data, privacy and current limits

- Documents, summaries, tutor history, quiz attempts and study plans are stored in the user's browser using IndexedDB. Existing `lunara-library-v1` localStorage workspaces are migrated on first load.
- Data does not automatically sync across browsers or devices. Clearing browser site data can delete the local workspace. Export important work regularly.
- This build has no user accounts, server-side document database or cross-device sync. Do not describe it as a cloud-synced multi-user service.
- PDF upload is limited to 3 MB and 250 pages. Text sent to AI endpoints is limited to 900,000 characters. Larger documents should be split into sections.
- Scanned/image-only PDFs are not OCR'd. Run OCR externally and upload a searchable PDF.
- AI generation requires a working Gemini or Groq key and an available model. Provider output is validated, but AI-generated explanations should still be checked against the source.
- The in-memory rate limiter is best-effort per serverless instance, not a global quota system. Add a managed shared rate-limit store before exposing a high-traffic public service.
- The browser-local model is suitable for a single-user prototype. Add authentication and managed private storage before introducing accounts, team workspaces or remote document access.

## Tests

```bash
npm test
npm run build
```

Unit tests cover page-aware chunking, retrieval ranking, exact quote checks, source mapping, quiz validation, summary validation and long-document sampling.

## Brand

- Midnight violet: `#171126`
- Panel: `#211A32`
- Secondary surface: `#2B2340`
- Lavender: `#B9A0F5`
- Moonlight silver: `#E7E1F2`
