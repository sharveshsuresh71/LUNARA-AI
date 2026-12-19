# LUNARA AI 3.0 — deployment error correction

This package is the full-stack source, not a patch to merge over an old checkout. Replace the deployed repository contents with this package and commit the replacement. Do not leave old `pages/api/extract.js` files in the Vercel project.

## Vercel — fix `pdfjs-dist/legacy/build/pdf.mjs`

The current LUNARA 3.0 frontend does not depend on `pdfjs-dist`; PDF parsing is done by the FastAPI backend with PyMuPDF. There is no `pages/api/extract.js` route in this package. If Vercel still reports that exact route/import, it is building a different or stale commit/root directory.

Set Vercel:
- Git repository: the repository containing this package
- Production branch: the branch you actually replaced
- Root Directory: `.` (repository root; it must contain this `package.json`)
- Framework preset: Next.js
- Build command: `npm run build`
- Install command: `npm install`
- Node.js: 20.x
- Environment variables:
  - `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`
  - `CLERK_SECRET_KEY`
  - `NEXT_PUBLIC_API_BASE_URL` = your Render service URL

Then redeploy the newest commit with **Clear Build Cache** enabled. Check the deployment's commit SHA and source file list. If `pages/api/extract.js` appears, the deployment is not using this package's source.

## Render — fix `ModuleNotFoundError: No module named 'app'`

The Python entry point in this package is `backend/main.py`, not `backend/app/main.py`.

For a manual Render Python Web Service set:
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Health Check Path: `/health`

Do **not** use `uvicorn app.main:app` with Root Directory `backend`. That module path does not exist in this project.

If deploying from the included `render.yaml`, use the Blueprint settings from that file. It already declares `rootDir: backend` and `startCommand: uvicorn main:app --host 0.0.0.0 --port $PORT`. Remove any conflicting manual start-command override in the Render dashboard.

Set Render environment variables:
- `DATABASE_URL` — Neon PostgreSQL connection string with SSL required
- `CLERK_ISSUER` — exact Clerk issuer URL
- `CLERK_JWKS_URL` — `<issuer>/.well-known/jwks.json`
- `FRONTEND_ORIGINS` — exact Vercel production origin (comma-separated if multiple)
- `GEMINI_API_KEY` and/or `GROQ_API_KEY`

After deploy, `/health` must report a healthy API with database and Clerk configuration. A successful `pip install` alone does not mean the app started successfully.

## Deployment order

1. Replace the Git repository contents with this ZIP and push the deployment branch.
2. Deploy Render with `uvicorn main:app` and verify `/health`.
3. Add the Render URL and Clerk public/secret keys to Vercel environment variables.
4. Deploy Vercel from the same repository root and verify `/`, `/sign-in`, `/sign-up`, and `/app`.
5. Upload a text-based PDF in the study workspace and verify it is stored in the Neon-backed library.

Never put Neon credentials, Clerk secret key, Gemini key, or Groq key in `NEXT_PUBLIC_*` variables or source control.
