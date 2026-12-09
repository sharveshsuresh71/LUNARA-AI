# LUNARA AI — One repository: app + website

This single repository holds both parts:
- `app.py` and the `lunara/` folder → the **app** (runs on Streamlit Community Cloud)
- `website/` → the **landing page** (runs on Vercel)

---

## Step 1 — Upload to GitHub
1. Sign in at **github.com** → **+** → **New repository** → name it `lunara` → **Public** → **Create repository** (no README).
2. Click **uploading an existing file**. Drag in **everything inside this folder** (including `website/`).
3. Click **Commit changes**.

## Step 2 — Deploy the app on Streamlit
1. Go to **share.streamlit.io** → **Sign in with GitHub**.
2. **Create app** → **Deploy a public app from GitHub**.
3. Repository: `lunara` · Branch: `main` · Main file path: `app.py`.
4. **Advanced settings → Secrets**, paste (with your real key):
   ```
   GEMINI_API_KEY = "paste-your-key-here"
   ```
   (For Groq use `GROQ_API_KEY = "..."`.)
5. **Deploy**. When it's running, copy the address (for example `https://lunara.streamlit.app`).

## Step 3 — Set the app address in the website
1. On GitHub, open `website/index.html` → click the pencil ✏️ to edit.
2. Replace `https://YOUR-APP-ADDRESS.streamlit.app` with your address from Step 2.
3. Click **Commit changes**.

## Step 4 — Deploy the website on Vercel
1. Go to **vercel.com** → **Continue with GitHub**.
2. **Add New… → Project** → find `lunara` → **Import**.
3. **Important:** click **Edit** next to **Root Directory** → choose `website` → **Continue**.
4. Framework Preset: **Other**. Leave build and output settings empty.
5. **Deploy**. Open the link Vercel gives you and click **Upload your first document**.

---

## Updating later
Edit any file on GitHub → Streamlit (app) and Vercel (website) redeploy automatically.

## Troubleshooting
| Problem | Fix |
|---|---|
| Streamlit "ModuleNotFoundError" | Make sure `requirements.txt` is at the top level of the repository, not inside a folder. |
| "No AI provider is configured" | Check the Secret name is exactly `GEMINI_API_KEY`. |
| Vercel button does nothing | `YOUR-APP-ADDRESS` is still in `website/index.html`. Fix Step 3. |
| Vercel shows the app's files, not the website | Root Directory was not set to `website` (Step 4.3). |
| Uploads disappear after a while | Normal on the free tier. Re-upload documents. |
