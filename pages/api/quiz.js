import { callJSON } from "../../lib/llm";
import { quoteIsSupported } from "../../lib/text";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const text = String(req.body?.text || "").slice(0, 60000);
  if (text.length < 20) return res.status(400).json({ error: "Document text is empty." });
  try {
    const prompt = `Create exactly 5 multiple-choice questions using ONLY the document. Return JSON:
{"questions": [{"question": string, "options": [4 distinct strings], "answer_index": 0-3, "explanation": string, "source_quote": string}]}
"source_quote" must be copied exactly from the document and support the correct answer.

DOCUMENT:
${text}`;
    const out = await callJSON(prompt);
    const qs = (out.questions || []).filter(
      (q) => q.question && Array.isArray(q.options) && new Set(q.options).size === 4 &&
        Number.isInteger(q.answer_index) && q.answer_index >= 0 && q.answer_index <= 3 &&
        quoteIsSupported(q.source_quote, text)
    );
    if (!qs.length) return res.status(500).json({ error: "Could not build verified questions. Try again." });
    res.json({ questions: qs.slice(0, 5) });
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
}
