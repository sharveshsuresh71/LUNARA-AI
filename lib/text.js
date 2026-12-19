// Page-aware text processing, deterministic BM25 retrieval and quote verification.
export const norm = (value = "") => String(value).normalize("NFKC").replace(/\s+/g, " ").trim().toLowerCase();

export function chunkPages(pages, size = 1100, overlap = 140) {
  const chunks = [];
  (pages || []).forEach((raw, index) => {
    const text = String(raw || "").replace(/\s+/g, " ").trim();
    if (!text) return;
    let start = 0;
    while (start < text.length) {
      let end = Math.min(start + size, text.length);
      if (end < text.length) {
        const boundary = Math.max(text.lastIndexOf(". ", end), text.lastIndexOf("? ", end), text.lastIndexOf("! ", end), text.lastIndexOf(" ", end));
        if (boundary > start + size * 0.55) end = boundary + 1;
      }
      const piece = text.slice(start, end).trim();
      if (piece) chunks.push({ page: index + 1, text: piece });
      if (end >= text.length) break;
      start = Math.max(start + 1, end - overlap);
    }
  });
  return chunks;
}

const STOP = new Set("the a an and or of to in on for with is are was were be by as at from that this it its what how why when who which do does did can about into than then them they their these those have has had not but if so we you your our".split(" "));
const tokens = (s) => norm(s).split(/[^\p{L}\p{N}]+/u).filter((w) => w.length > 2 && !STOP.has(w));

export function retrieve(chunks, query, k = 5) {
  if (!Array.isArray(chunks) || !chunks.length) return [];
  const q = [...new Set(tokens(query))];
  if (!q.length) return [];
  const N = chunks.length;
  const df = new Map();
  const docs = chunks.map((c) => {
    const words = tokens(c.text);
    const tf = new Map();
    words.forEach((w) => tf.set(w, (tf.get(w) || 0) + 1));
    q.forEach((w) => { if (tf.has(w)) df.set(w, (df.get(w) || 0) + 1); });
    return { chunk: c, tf, len: Math.max(1, words.length) };
  });
  const avg = docs.reduce((sum, d) => sum + d.len, 0) / N || 1;
  return docs.map((d) => {
    let score = 0;
    q.forEach((w) => {
      const f = d.tf.get(w) || 0;
      if (!f) return;
      const frequency = df.get(w) || 0;
      const idf = Math.log(1 + (N - frequency + 0.5) / (frequency + 0.5));
      score += idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * d.len / avg));
    });
    return { ...d.chunk, score };
  }).filter((d) => d.score > 0).sort((a, b) => b.score - a.score).slice(0, k);
}

export function quoteIsSupported(quote, text) {
  const canonical = (value) => String(value || "").normalize("NFKC").replace(/\s+/g, " ").trim();
  const q = canonical(quote);
  return q.length >= 12 && canonical(text).includes(q);
}

export function findQuote(quote, chunks) {
  return (chunks || []).find((chunk) => quoteIsSupported(quote, chunk.text)) || null;
}

export function spreadSample(chunks, budget = 42000) {
  if (!chunks.length) return [];
  const total = chunks.reduce((sum, c) => sum + c.text.length, 0);
  if (total <= budget) return chunks;
  const count = Math.max(1, Math.floor(budget / 1000));
  const selected = [];
  for (let i = 0; i < count; i++) {
    const index = Math.round(i * (chunks.length - 1) / Math.max(1, count - 1));
    if (!selected.includes(index)) selected.push(index);
  }
  return selected.map((i) => chunks[i]);
}
