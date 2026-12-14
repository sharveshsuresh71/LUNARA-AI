# LUNARA AI (Vercel)

Upload a PDF or paste notes, then get:
- Structured summaries (overview, five key takeaways, concepts, definitions, revision notes)
- Ask questions with exact quotes and page numbers (quotes not in the document are rejected)
- Five-question quizzes built from the document, each with an explanation and source
- Markdown export

Pages: `/` (3D landing, redirects to `/landing.html`), `/app` (study app).

## Deploy on Vercel
1. Push this folder to a GitHub repo, or import it in Vercel.
2. Vercel: Add New -> Project -> import the repo. Framework: Next.js. Keep the defaults.
3. Settings -> Environment Variables, add ONE of:
   - GEMINI_API_KEY = your Gemini key (optional GEMINI_MODEL, default gemini-2.5-flash)
   - GROQ_API_KEY = your Groq key (optional GROQ_MODEL)
4. Redeploy, then open your Vercel URL and go to /app.

Keys are only read on the server. Never put them in the code.
Documents are stored in the visitor's browser (localStorage).
