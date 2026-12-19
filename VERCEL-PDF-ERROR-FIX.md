# Vercel PDF build error fix

The failing deployment log refers to `pages/api/extract.js` importing `pdfjs-dist/legacy/build/pdf.mjs`. That API route is not part of this corrected project. PDF extraction is performed by the Python FastAPI service in `backend/` using PyMuPDF (`pymupdf`), so the Next.js/Vercel frontend does not need `pdfjs-dist` at all.

## Important deployment step

Replace the deployed project with the complete contents of this ZIP at the Vercel project root. Do not copy only `package.json` or merge this over an old checkout while leaving stale files behind. In particular, remove any old `pages/api/extract.js` and any old `pdfjs-dist` import from the deployed source.

In Vercel, set the Root Directory to the folder containing this `package.json`, Framework Preset to Next.js, and Node.js Version to 20.x. Then redeploy with **Clear Build Cache** enabled.

The backend is separate: deploy `backend/` to Render using the included `render.yaml`. PDF uploads go to `POST /api/documents` on that backend.

## Verification

`node --test tests/*.test.js` passes 15/15 tests in this source tree. A production `next build` was not verified in this environment because dependency installation timed out; do not treat the archive as a confirmed successful Vercel deployment until the clean Vercel build completes.
