import { callJSON } from "../../lib/llm";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const text = String(req.body?.text || "").slice(0, 60000);
  if (text.length < 20) return res.status(400).json({ error: "Document text is empty." });
  try {
    const prompt = `You are a study assistant. Use ONLY the document below. Return JSON with keys:
"overview" (string), "key_takeaways" (array of 5 strings), "concepts" (array of {"name","explanation"}),
"definitions" (array of {"term","meaning"}), "revision_notes" (array of strings).
If a section cannot be filled from the document, use an empty array or empty string. Do not invent facts.

DOCUMENT:
${text}`;
    res.json(await callJSON(prompt));
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
}
