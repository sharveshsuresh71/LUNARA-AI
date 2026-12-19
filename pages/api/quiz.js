import { checkRateLimit } from "../../lib/rate-limit";
import { callJSON } from "../../lib/llm";
import { chunkPages, spreadSample } from "../../lib/text";
import { validateQuizQuestions } from "../../lib/validation";
export const config = { api: { bodyParser: { sizeLimit: "4.5mb" } } };
const SYSTEM = "You are LUNARA AI, a document-grounded educational quiz writer. Use only supplied passages. Do not invent facts. Return JSON only.";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const limit = checkRateLimit(req);
  if (!limit.allowed) { res.setHeader("Retry-After", String(limit.retryAfter)); return res.status(429).json({ error: "Too many AI requests from this connection. Please wait a few minutes and try again." }); }
  try {
    const pages = Array.isArray(req.body?.pages) ? req.body.pages.map((p) => String(p || "")) : [String(req.body?.text || "")];
    if (pages.length > 250) return res.status(413).json({ error: "Documents are limited to 250 pages." });
    if (pages.reduce((n, p) => n + p.length, 0) > 900000) return res.status(413).json({ error: "Document is too large for this request. Split it into smaller parts." });
    const chunks = chunkPages(pages, 1600, 100).map((c) => ({ ...c, page: req.body?.hasPageNumbers === false ? null : c.page }));
    if (!chunks.length) return res.status(400).json({ error: "Document text is empty." });
    const sample = spreadSample(chunks, 42000);
    const context = sample.map((c, i) => `[P${i + 1}${c.page ? ` | page ${c.page}` : " | pasted notes"}] ${c.text}`).join("\n\n");
    let valid = [];
    for (let attempt = 0; attempt < 2 && valid.length !== 5; attempt++) {
      const out = await callJSON(`Create exactly five multiple-choice questions from ONLY the passages. JSON shape: {"questions":[{"question":"string","options":["four distinct options"],"answer_index":0,"explanation":"document-supported explanation","source_quote":"exact verbatim quote"}]}. Exactly one option must be correct. Every question must be supported by its source quote.\n${attempt ? "Previous response was invalid; return five complete valid questions." : ""}\n\nPASSAGES:\n${context}`, SYSTEM);
      valid = validateQuizQuestions(out.questions, sample);
    }
    if (valid.length !== 5) return res.status(502).json({ error: `Only ${valid.length} of 5 questions could be verified against the document. Please regenerate.` });
    return res.status(200).json({ questions: valid });
  } catch (error) { return res.status(500).json({ error: error?.message?.slice(0, 500) || "The quiz could not be generated. Please try again." }); }
}
