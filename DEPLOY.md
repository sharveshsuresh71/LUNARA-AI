# LUNARA AI — Vercel deployment

LUNARA is one Next.js 14 application. Do not configure a Streamlit service or a Python runtime.

## Vercel settings

- Root directory: repository root
- Framework preset: Next.js
- Install command: `npm install`
- Build command: `npm run build`
- Output directory: leave default

## Required environment variable

Set at least one:

- `GEMINI_API_KEY`
- `GROQ_API_KEY`

Optional:

- `GEMINI_MODEL` (default `gemini-2.5-flash`)
- `GROQ_MODEL` (default `llama-3.3-70b-versatile`)
- `LLM_TIMEOUT_MS` (default `12000`)

Set variables for Production and Preview as appropriate, then redeploy. Keep keys server-side; never use `NEXT_PUBLIC_`.

## Smoke test after deployment

1. Open `/` and confirm it reaches the cinematic landing page.
2. Use **Open the app** and confirm it opens `/app`.
3. Paste a paragraph of at least a few sentences and confirm it appears in the library.
4. Generate a summary, ask a question answered by the pasted notes, and generate a quiz.
5. Refresh `/app` and confirm the document and study data remain in the same browser.
6. Upload a small selectable-text PDF and confirm tutor citations show PDF page numbers.
7. Test on a mobile viewport and with reduced-motion enabled.

## Known product boundaries

Browser data is local to one browser profile and device. There is no authentication, server-side user database or cross-device sync. PDF upload is capped at 3 MB / 250 pages. Scanned PDFs need OCR. The AI rate limiter is best-effort per serverless instance.
