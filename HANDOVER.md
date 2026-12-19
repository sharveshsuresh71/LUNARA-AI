# LUNARA AI — engineering handover

## Runtime

- Next.js 14 Pages Router, React 18 and Node.js serverless API routes.
- One public landing page: `public/landing.html`.
- One study application: `pages/app.js` at `/app`.
- One reusable 3D hero: `public/hero3d.html`.
- Server-only AI provider integration: `lib/llm.js`.
- Browser storage: `lib/storage.js` (IndexedDB, migrating the `lunara-library-v1` localStorage format).

## AI request pipeline

- PDF extraction validates base64, PDF magic bytes, byte size, page count and selectable text.
- `lib/text.js` normalizes/chunks pages, ranks passages with BM25-style lexical retrieval and verifies quotations with case-sensitive source matching (whitespace-normalized).
- `pages/api/summary.js` performs map/reduce notes for long documents, then validates the summary overview and exactly five takeaways.
- `pages/api/ask.js` retrieves up to five passages and derives the displayed page number from the matching source chunk, never from the model's claimed page number.
- `pages/api/quiz.js` samples across the document and requires exactly five valid questions, four distinct options, a valid answer index, an explanation and a verified source quote. It retries once and rejects an incomplete quiz.
- `lib/llm.js` supports Gemini and Groq, server-side keys, JSON parsing, timeouts and limited retries.

## Important boundaries

- Browser-local data only; no sign-in or remote database.
- PDF limit: 3 MB and 250 pages.
- AI text payload limit: 900,000 characters.
- Scanned PDFs require OCR outside this app.
- Per-instance rate limiting is only a best-effort abuse guard. A managed shared limiter is needed for high-traffic public use.
- The source quote check verifies that evidence exists in the uploaded source; it cannot mathematically prove every generated explanation is semantically correct.

## Verification commands

```bash
npm test
npm run build
```
