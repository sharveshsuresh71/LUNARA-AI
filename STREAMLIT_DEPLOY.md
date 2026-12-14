# Deploy LUNARA AI on Streamlit Community Cloud (free)

You do NOT need to create anything in Streamlit. The code is already in this project
(app.py and requirements.txt). Streamlit only runs it.

## Step 1: Put the project on GitHub
1. Go to https://github.com/new and create a repository named LUNARA-AI (public or private).
2. On the new repo page, click "uploading an existing file".
3. Unzip lunara-ai-upgrade-v13.zip on your computer and drag ALL the files and folders
   inside it into the upload box. Click "Commit changes".
   (Make sure app.py and requirements.txt are at the top level of the repo.)

## Step 2: Create the Streamlit app
1. Go to https://share.streamlit.io and click "Sign in with GitHub". Allow access.
2. Click "Create app" then "Deploy a public app from GitHub".
3. Fill in:
   - Repository: your-username/LUNARA-AI
   - Branch: main
   - Main file path: app.py
4. Click "Advanced settings" and choose Python 3.11 or 3.12.

## Step 3: Add your AI key (secrets)
Still in Advanced settings, open the "Secrets" box and paste this, replacing the value
with YOUR key. Never put the key in GitHub or in chat.

    GEMINI_API_KEY = "your-gemini-key-here"

(If you use Groq instead, use GROQ_API_KEY = "...". Check config.py for the exact name.)

Click "Save", then "Deploy". The first build takes 2 to 5 minutes.

## Step 4: Connect the website
1. When the app is live, Streamlit shows a URL like https://lunara-ai-yourname.streamlit.app
2. Open website/index.html and replace https://lunara-ai-vn2fqjkkm4d38xszeodryu.streamlit.app with that URL.
3. Deploy the website folder on Vercel (Root Directory = website, no build step).

## Common problems
- "ModuleNotFoundError": a package is missing from requirements.txt. Add it, commit, and the app redeploys.
- "API key not found": the secret name is wrong or missing. Check the Secrets box.
- App sleeps after no use on the free plan: the first visit takes about 30 seconds to wake it.
