import { findQuote } from "./text.js";

export function validateSummary(raw) {
  const overview = typeof raw?.overview === "string" ? raw.overview.trim().slice(0, 12000) : "";
  const key_takeaways = cleanList(raw?.key_takeaways, 5);
  if (!overview || key_takeaways.length !== 5) return null;
  const concepts = cleanPairs(raw?.concepts || raw?.important_concepts, "name", "explanation");
  const definitions = cleanPairs(raw?.definitions, "term", "meaning", "definition");
  return {
    overview, key_takeaways, concepts, definitions,
    important_facts: cleanList(raw?.important_facts, 30),
    simplified_explanation: typeof raw?.simplified_explanation === "string" ? raw.simplified_explanation.trim().slice(0, 12000) : "",
    revision_notes: cleanList(raw?.revision_notes, 40),
  };
}

export function validateQuizQuestions(items, chunks) {
  if (!Array.isArray(items)) return [];
  const out = [];
  for (const q of items) {
    const question = typeof q?.question === "string" ? q.question.trim().slice(0, 1000) : "";
    const options = Array.isArray(q?.options) ? q.options.filter((x) => typeof x === "string").map((x) => x.trim().slice(0, 500)) : [];
    const answer = q?.answer_index;
    const explanation = typeof q?.explanation === "string" ? q.explanation.trim().slice(0, 2000) : "";
    const source = findQuote(q?.source_quote, chunks);
    if (!question || options.length !== 4 || options.some((x) => !x) || new Set(options.map((x) => x.toLowerCase())).size !== 4 || !Number.isInteger(answer) || answer < 0 || answer > 3 || !explanation || !source) continue;
    out.push({ question, options, answer_index: answer, explanation, source_quote: q.source_quote.trim(), page: source.page });
    if (out.length === 5) break;
  }
  return out;
}

function cleanList(value, max) {
  return Array.isArray(value) ? value.filter((x) => typeof x === "string" && x.trim()).slice(0, max).map((x) => x.trim().slice(0, 2000)) : [];
}
function cleanPairs(value, first, second, alternate) {
  if (!Array.isArray(value)) return [];
  return value.filter((item) => item && typeof item[first] === "string" && typeof (item[second] ?? (alternate ? item[alternate] : "")) === "string" && item[first].trim() && (item[second] ?? (alternate ? item[alternate] : "")).trim())
    .slice(0, 60).map((item) => ({ [first]: item[first].trim().slice(0, 300), [second]: (item[second] ?? item[alternate] ?? "").trim().slice(0, 4000) }));
}
