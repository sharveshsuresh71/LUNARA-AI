# LUNARA AI 3.0 — deployment checklist

The repository root is the **Vercel Next.js frontend**. The `backend/` folder is the **Render FastAPI service**. Neon is the persistent PostgreSQL database and Clerk handles user sign-in and sessions.

## 1. Create Neon database

1. Create a PostgreSQL project in Neon.
2. Copy the **pooled** connection string from the Neon dashboard (hostname includes `-pooler`) for the Render request path.
3. Keep `sslmode=require` (and Neons `channel_binding=require` parameter if supplied) in the connection string.
4. Add it to Render as `DATABASE_URL`. The API creates its tables during startup.

## 2. Configure Clerk

1. Create a Clerk application and enable the sign-in methods you want (email/password, Google, etc.).
2. Copy the **Publishable key** and **Secret key**.
3. In Clerk's instance/JWT settings, identify the session token issuer URL. It normally looks like `https://<instance>.clerk.accounts.dev` for a development instance or your Clerk production domain.
4. Set the JWKS URL to `<issuer>/.well-known/jwks.json`.

## 3. Deploy the API to Render

1. In Render, choose **New → Blueprint** and connect this repository, or create a Python Web Service manually.
2. For manual service settings use:
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - Health Check Path: `/health`
3. Add environment variables:
   - `DATABASE_URL` — Neon connection string
   - `CLERK_ISSUER` — exact issuer from Clerk session tokens
   - `CLERK_JWKS_URL` — issuer plus `/.well-known/jwks.json`
   - `FRONTEND_ORIGINS` — `https://YOUR-VERCEL-DOMAIN, http://localhost:3000` (comma-separated, no spaces required)
   - `GEMINI_API_KEY` or `GROQ_API_KEY` (or both)
   - Optional model and upload settings from `.env.example`
4. Deploy and open `https://YOUR-RENDER-SERVICE.onrender.com/health`. It must report `status: healthy`, `database: true`, `clerk: true`.

The included `render.yaml` can create the service. It intentionally marks credentials as `sync: false` so secrets are entered in the Render dashboard, not committed to Git.

## 4. Deploy the frontend to Vercel

1. Import the same GitHub repository into Vercel.
2. Root Directory: repository root (the folder containing `package.json`).
3. Framework: Next.js.
4. Add environment variables:
   - `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`
   - `CLERK_SECRET_KEY`
   - `NEXT_PUBLIC_API_BASE_URL=https://YOUR-RENDER-SERVICE.onrender.com`
5. Deploy.

In Render, set `FRONTEND_ORIGINS` to the exact production Vercel URL. If you use a Vercel preview domain, add it to the comma-separated list too, then redeploy the API.

## 5. Smoke test after deployment

- `/` — LUNARA landing page, no petal/bird/architecture-studio theme.
- `/sign-up` — Clerk sign-up.
- `/sign-in` — Clerk sign-in.
- `/app` — protected study workspace.
- Upload a selectable-text PDF and confirm it appears in My Library after refresh.
- Generate a summary, ask a question and confirm a source quotation/page appears.
- Generate and submit a quiz; confirm the score is saved.
- Review flashcards and confirm due dates change after rating.
- Add a study task, complete a focus session, and check Learning Progress.
- Delete a document and confirm its dependent content is removed.

## 6. Security and operations

- Do not put `CLERK_SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY` or `GROQ_API_KEY` in `NEXT_PUBLIC_*` variables.
- The API validates Clerk session JWT signatures using Clerk JWKS and uses the verified `sub` as the owner ID.
- Never accept a user ID supplied in a request body as authorization.
- Neon stores PDF bytes and extracted text; Render's local filesystem is not used as persistent document storage.
- Scanned PDFs still require OCR; this version reports the limitation rather than pretending it extracted text.
