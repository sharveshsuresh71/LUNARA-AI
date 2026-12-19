import { checkRateLimit } from "../../lib/rate-limit";
import { callJSON } from "../../lib/llm";
import { chunkPages, retrieve, findQuote } from "../../lib/text";
export const config = { api: { bodyParser: { sizeLimit: "4.5mb" } } };
const NOT_FOUND = "Not found in the uploaded document.";
const SYSTEM = "You are LUNARA AI, a document-grounded tutor. Use ONLY the supplied passages. If they do not answer the question, say so. Do not use outside knowledge. Return JSON only.";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const limit = checkRateLimit(req);
  if (!limit.allowed) { res.setHeader("Retry-After", String(limit.retryAfter)); return res.status(429).json({ error: "Too many AI requests from this connection. Please wait a few minutes and try again." }); }
  const question = String(req.body?.question || "").trim().slice(0, 1000);
  if (!question) return res.status(400).json({ error: "Ask a question first." });
  try {
    const pages = Array.isArray(req.body?.pages) ? req.body.pages.map((p) => String(p || "")) : [String(req.body?.text || "")];
    if (pages.length > 250) return res.status(413).json({ error: "Documents are limited to 250 pages." });
    if (pages.reduce((n, p) => n + p.length, 0) > 900000) return res.status(413).json({ error: "Document is too large for this request. Split it into smaller parts." });
    const chunks = chunkPages(pages, 1100, 140).map((c) => ({ ...c, page: req.body?.hasPageNumbers === false ? null : c.page }));
    const top = retrieve(chunks, question, 5);
    if (!top.length) return res.status(200).json({ answer: NOT_FOUND, quote: "", page: null });
    const context = top.map((c, i) => `[P${i + 1}${c.page ? ` | page ${c.page}` : " | pasted notes"}] ${c.text}`).join("\n\n");
    const out = await callJSON(`Answer the question using ONLY the passages below. JSON: {"answerable":true|false,"answer":"string","quote":"exact verbatim supporting quote or empty string"}. The quote must directly support the answer. If unsupported, set answerable false.\n\nPASSAGES:\n${context}\n\nQUESTION: ${question}`, SYSTEM);
    const source = findQuote(out.quote, top);
    const answer = typeof out.answer === "string" ? out.answer.trim().slice(0, 8000) : "";
    if (out.answerable !== true || !source || !answer || answer.toLowerCase().startsWith(NOT_FOUND.toLowerCase())) return res.status(200).json({ answer: NOT_FOUND, quote: "", page: null });
    return res.status(200).json({ answer, quote: String(out.quote).trim(), page: source.page });
  } catch (error) { return res.status(500).json({ error: error?.message?.slice(0, 500) || "The answer could not be generated. Please try again." }); }
}
