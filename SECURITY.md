# Security notes

- Keep Gemini/Groq keys in server-side environment variables only.
- Never commit `.env.local`, provider credentials, uploaded files or browser database exports.
- The app stores user documents locally in IndexedDB; it does not upload them to a persistent LUNARA account database. Text is sent to the configured AI provider only when the user requests an AI feature.
- API routes validate request method, payload size, PDF signature, page count and AI response structure.
- Baseline response headers are configured in `next.config.js`.
- AI endpoint rate limiting is in-memory and per serverless instance. It is not a substitute for a managed shared rate limiter.
- Before adding accounts or cloud storage, implement authentication, ownership checks, storage access controls, deletion/export flows and a shared abuse-control layer.
