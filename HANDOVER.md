# LUNARA AI 3.0 — implementation handover

## Product scope

One LUNARA brand and one Next.js study workspace, with Clerk identity, Neon persistence and a FastAPI backend on Render. The previous Streamlit-only pages were ported into `/app`; there is no second Streamlit deployment target.

## Frontend

- Next.js 14 Pages Router, React 18, Clerk SDK.
- `pages/index.js` routes to the cinematic `public/landing.html`.
- `/sign-in` and `/sign-up` use Clerk prebuilt components.
- `/app` is protected by `middleware.js` and has dashboard, library, workspace, Q&A, summaries, quizzes, flashcards, planner, progress, exports and settings.
- API calls send the Clerk session JWT as `Authorization: Bearer ...` to `NEXT_PUBLIC_API_BASE_URL`.
- No document content is stored in localStorage/IndexedDB in the upgraded app.

## Backend

- `backend/main.py`: FastAPI routes and Clerk JWT verification.
- `backend/lunara/`: original page-aware PDF extraction, normalization, chunking, BM25 retrieval, quote validation, Gemini/Groq client, summary/quiz validation and Markdown exports.
- Neon PostgreSQL schema is created at service startup.
- User-owned rows are filtered by the verified Clerk `sub` claim.
- Uploaded PDF bytes are stored in PostgreSQL BYTEA; extracted page/chunk text is stored in child tables.
- `render.yaml` deploys the service from `backend/`.

## Required environment variables

Vercel: `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, `NEXT_PUBLIC_API_BASE_URL`.

Render: `DATABASE_URL`, `CLERK_ISSUER`, `CLERK_JWKS_URL`, `FRONTEND_ORIGINS`, and at least one of `GEMINI_API_KEY` / `GROQ_API_KEY`.

## Honest verification state

- Python source compiles with `py_compile`.
- Frontend tests and the original backend unit tests are included.
- The Render API was not connected to a live Neon database or Clerk instance in this build environment.
- No live Gemini/Groq generation was run because no provider credentials are supplied here.
- No Vercel production build/deployment was run because dependency installation and live external credentials are not available in this environment.
- OCR for scanned PDFs is not implemented.

## Next smoke tests

1. Add environment variables in Render and Vercel.
2. Verify `/health` reports database and Clerk ready.
3. Create account, upload a selectable PDF, refresh, and confirm persistence.
4. Verify cross-user isolation by signing in with a second test account.
5. Generate summary/Q&A/quiz; check quote/page grounding.
6. Verify flashcard review scheduling, task persistence, Pomodoro session, progress and exports.
