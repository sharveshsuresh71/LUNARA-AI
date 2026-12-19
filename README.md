# LUNARA AI — Vercel study workspace

LUNARA turns a PDF or pasted notes into a personal study workspace.

## Included features

- Cinematic landing page and 3D study-app hero.
- PDF text extraction (selectable-text PDFs; scanned PDFs need OCR).
- Paste-notes workflow.
- Document-grounded summaries: overview, takeaways, concepts, definitions and revision notes.
- Document-grounded Q&A with source quotes and page references.
- Five-question multiple-choice quizzes with explanations, source quotes, scoring and local attempt history.
- Flashcards generated from summary concepts and definitions.
- Per-document study checklist.
- Learning overview with document, question, quiz and average-score metrics.
- Markdown export including notes, answers, quiz, study tasks and quiz history.
- Gemini or Groq API provider; keys stay in server environment variables.

## Run locally

```bash
npm install
npm run dev
```

Open `http://localhost:3000` and choose `/app` for the study workspace.

## Deploy to Vercel

1. Import this repository as a Next.js project.
2. Add one server-side environment variable:
   - `GEMINI_API_KEY` (optional `GEMINI_MODEL`, default `gemini-2.5-flash`), or
   - `GROQ_API_KEY` (optional `GROQ_MODEL`).
3. Deploy and test `/app` with a small selectable-text PDF.

Do not prefix provider keys with `NEXT_PUBLIC_` or `VITE_` and never commit them.

## Current product boundaries

- This is a browser-local prototype: documents, study tasks, quiz attempts and generated results use `localStorage` on the current browser/device.
- There is no sign-in, cloud database, cloud file storage, cross-device sync or multi-user workspace in this build.
- PDF upload is limited to 3 MB and 250 pages to stay below standard Vercel function request limits. Larger files need a direct-to-storage upload architecture.
- Scanned/image-only PDFs are not OCR'd.
- AI features require a valid Gemini or Groq server key. Provider availability and model access depend on the key/account.
- Do not treat generated study material as a substitute for checking the source document.

## Brand

Midnight violet `#171126`, lavender `#B9A0F5`, moonlight silver `#E7E1F2`.

Tagline: **Turn documents into knowledge. Learn beyond limits.**
