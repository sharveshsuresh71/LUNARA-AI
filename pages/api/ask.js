import { callJSON } from "../../lib/llm";
import { retrieve, quoteIsSupported } from "../../lib/text";

export const config = { api: { bodyParser: { sizeLimit: "8mb" } } };

const NOT_FOUND = "Not found in the uploaded document.";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const question = String(req.body?.question || "").trim().slice(0, 1000);
  const chunks = Array.isArray(req.body?.chunks) ? req.body.chunks.slice(0, 300).map((c) => ({ page: Number(c.page) || 1, text: String(c.text || "").slice(0, 5000) })) : [];
  if (!question) return res.status(400).json({ error: "Ask a question first." });
  const top = retrieve(chunks, question, 5);
  if (!top.length) return res.json({ answer: NOT_FOUND, quote: "", page: null });
  try {
    const context = top.map((c) => `[page ${c.page}] ${c.text}`).join("\n");
    const prompt = `Answer the question using ONLY the passages below. Return JSON:
{"answer": string, "quote": string, "page": number}
"quote" must be copied exactly from one passage and be the evidence for the answer.
If the passages do not answer the question, return {"answer": "${NOT_FOUND}", "quote": "", "page": null}.

PASSAGES:
${context}

QUESTION: ${question}`;
    const out = await callJSON(prompt);
    const source = top.find((c) => c.page === out.page) || top.find((c) => quoteIsSupported(out.quote, c.text));
    if (!out.quote || !source || !quoteIsSupported(out.quote, source.text)) {
      return res.json({ answer: NOT_FOUND, quote: "", page: null });
    }
    res.json({ answer: out.answer, quote: out.quote, page: source.page });
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
}
