# LUNARA AI — Deployment guide

This repository holds both parts of LUNARA AI:

| Path | What it is | Where it runs |
|---|---|---|
| `app.py`, `lunara/`, `requirements.txt` | The study app (Streamlit) | Streamlit Community Cloud |
| `website/` | The landing page: static HTML plus a Three.js 3D hero (`js/hero.js`, Three.js vendored in `vendor/three/`) | Vercel |

---

## 1. Upload to GitHub
1. Sign in at github.com → **+** → **New repository** → name it `LUNARA-AI` → **Public** → **Create repository** (no README).
2. Click **uploading an existing file**. Drag in everything inside this folder, including `website/`.
3. Click **Commit changes**.

Check: `app.py` and `requirements.txt` should be listed at the top level, with `website/` beside them.

## 2. Deploy the app on Streamlit
1. Go to share.streamlit.io → **Sign in with GitHub**.
2. **Create app** → **Deploy a public app from GitHub**.
3. Repository: `https://github.com/YOUR-USERNAME/LUNARA-AI` · Branch: `main` · Main file path: `https://github.com/YOUR-USERNAME/LUNARA-AI/blob/main/app.py`
4. **Advanced settings → Secrets**, paste (with your real key):
   ```
   GEMINI_API_KEY = "paste-your-key-here"
   ```
   For Groq use `GROQ_API_KEY = "..."`.
5. Click **Deploy**. When it's running, copy the address (for example `https://lunara-ai.streamlit.app`).

## 3. Point the website at the app
1. On GitHub, open `website/index.html` → click the pencil ✏️.
2. Find `const APP_URL = "https://YOUR-APP-ADDRESS.streamlit.app";` and replace the address with yours.
3. Click **Commit changes**. The "Open the app" and "Upload" buttons stay greyed out until this is done.

## 4. Deploy the website on Vercel
1. Go to vercel.com → **Continue with GitHub**.
2. **Add New… → Project** → import `LUNARA-AI`.
3. **Root Directory:** click **Edit**, choose `website`, then **Continue**.
4. Framework Preset: **Other**. Leave build and output settings empty.
5. **Deploy**. Open the link Vercel gives you and test the buttons.

---

## About the 3D hero
The moonstone, moon and flower are generated in code (`website/js/hero.js`). They are stylised 3D objects, not photographs. For photoreal models, replace them with a licensed GLB file (see the note below). Three.js 0.170.0 is included in `website/vendor/three/`, so the site needs no CDN. Visitors whose browser has no WebGL, and visitors who prefer reduced motion, see a still image instead.

## Upgrading to photoreal models
Code-generated shapes can't match photographic realism. For a photoreal result, obtain a licensed GLB model (for example a CC0 model, or one you commission), place it in `website/models/`, and load it with `GLTFLoader` in `js/hero.js`. Check the model's licence before use.

## Updating
Edit files on GitHub. Streamlit and Vercel redeploy automatically.

## Troubleshooting
| Problem | Fix |
|---|---|
| Streamlit says the main file does not exist | Use the full `blob/main/app.py` link, and check the repository is public. |
| "No AI provider is configured" | Check the secret name is exactly `GEMINI_API_KEY` or `GROQ_API_KEY`. |
| Website buttons are greyed out or do nothing | `APP_URL` in `website/index.html` still has the placeholder. Fix step 3. |
| Vercel shows the app files instead of the website | Root Directory was not set to `website`. |
| Uploads disappear after a while | Normal on the free tier. Re-upload documents. |
