import { checkRateLimit } from "../../lib/rate-limit";
import { callJSON } from "../../lib/llm";
import { chunkPages } from "../../lib/text";
import { validateSummary } from "../../lib/validation";

export const config = { api: { bodyParser: { sizeLimit: "4.5mb" } } };
const BUDGET = 60000;
const SYSTEM = "You are LUNARA AI, a careful study assistant. Use only the supplied document passages. Never invent facts. Return JSON only.";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const limit = checkRateLimit(req);
  if (!limit.allowed) { res.setHeader("Retry-After", String(limit.retryAfter)); return res.status(429).json({ error: "Too many AI requests from this connection. Please wait a few minutes and try again." }); }
  try {
    const pages = readPages(req.body);
    const chunks = chunkPages(pages, 3600, 140);
    if (!chunks.length || chunks.reduce((n, c) => n + c.text.length, 0) < 40) return res.status(400).json({ error: "Document text is empty or too short." });
    let notes = chunks.map((c) => c.text);
    let rounds = 0;
    while (notes.reduce((n, t) => n + t.length, 0) > BUDGET && rounds < 4) {
      const groups = groupText(notes, BUDGET);
      const reduced = [];
      for (let offset = 0; offset < groups.length; offset += 5) {
        const batch = await Promise.all(groups.slice(offset, offset + 5).map(async (group) => {
          const out = await callJSON(`Extract concise study notes from these passages. Preserve important definitions, facts, figures and relationships. Do not add information.\n\nPASSAGES:\n${group.join("\n\n")}`, SYSTEM);
          const items = Array.isArray(out.notes) ? out.notes.filter((x) => typeof x === "string" && x.trim()).slice(0, 100) : [];
          return items.length ? items.map((x) => `- ${x}`).join("\n") : "";
        }));
        reduced.push(...batch.filter(Boolean));
      }
      if (!reduced.length || reduced.join("\n").length >= notes.join("\n").length) throw new Error("This document is too long to summarize reliably in one pass. Try splitting it into smaller sections.");
      notes = reduced; rounds++;
    }
    if (notes.reduce((n, t) => n + t.length, 0) > BUDGET) throw new Error("This document is too long to summarize reliably. Try a smaller section.");
    const source = notes.join("\n\n");
    const prompt = `Create a structured study summary using ONLY this source. Return exactly five key_takeaways. Use empty arrays/strings for unsupported sections.\nJSON shape: {"overview":"string","key_takeaways":["5 strings"],"concepts":[{"name":"string","explanation":"string"}],"definitions":[{"term":"string","meaning":"string"}],"important_facts":["string"],"simplified_explanation":"string","revision_notes":["string"]}\n\nSOURCE:\n${source}`;
    let summary = null;
    for (let attempt = 0; attempt < 2 && !summary; attempt++) {
      const out = await callJSON(`${prompt}${attempt ? "\n\nThe previous output was incomplete. Return a complete summary with an overview and exactly five non-empty key takeaways." : ""}`, SYSTEM);
      summary = validateSummary(out);
    }
    if (!summary) throw new Error("The AI summary was incomplete. It must include an overview and exactly five key takeaways. Please regenerate it.");
    return res.status(200).json(summary);
  } catch (error) { return res.status(500).json({ error: publicError(error) }); }
}

function readPages(body) {
  const pages = Array.isArray(body?.pages) ? body.pages : [body?.text || ""];
  if (pages.length > 250) throw new Error("Documents are limited to 250 pages.");
  const cleanPages = pages.map((p) => String(p || ""));
  const total = cleanPages.reduce((n, p) => n + p.length, 0);
  if (total > 900000) throw new Error("This document is too large for the current web workspace. Split it into smaller parts.");
  return cleanPages;
}
function groupText(items, budget) { const groups = []; let group = [], used = 0; for (const item of items) { if (group.length && used + item.length > budget) { groups.push(group); group = []; used = 0; } group.push(item); used += item.length; } if (group.length) groups.push(group); return groups; }
function publicError(error) { return error?.message?.slice(0, 500) || "The summary could not be generated. Please try again."; }
