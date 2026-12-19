// Page-aware chunking, keyword retrieval and quote verification.
export const norm = (s) => s.replace(/\s+/g, " ").trim().toLowerCase();

export function chunkPages(pages, size = 900) {
  const chunks = [];
  pages.forEach((text, i) => {
    const t = text.replace(/\s+/g, " ").trim();
    for (let s = 0; s < t.length; s += size) chunks.push({ page: i + 1, text: t.slice(s, s + size) });
  });
  return chunks;
}

const STOP = new Set("the a an and or of to in on for with is are was were be by as at from that this it its what how why when who which do does did can".split(" "));
const tokens = (s) => norm(s).split(/[^a-z0-9]+/).filter((w) => w.length > 2 && !STOP.has(w));

// Simple BM25-style ranking over chunks.
export function retrieve(chunks, query, k = 5) {
  const q = [...new Set(tokens(query))];
  if (!q.length) return chunks.slice(0, k);
  const N = chunks.length || 1;
  const df = {};
  const docs = chunks.map((c) => {
    const tk = tokens(c.text);
    const tf = {};
    tk.forEach((w) => (tf[w] = (tf[w] || 0) + 1));
    q.forEach((w) => { if (tf[w]) df[w] = (df[w] || 0) + 1; });
    return { c, tf, len: tk.length || 1 };
  });
  const avg = docs.reduce((a, d) => a + d.len, 0) / N;
  return docs
    .map((d) => {
      let score = 0;
      q.forEach((w) => {
        const f = d.tf[w] || 0;
        if (!f) return;
        const idf = Math.log(1 + (N - (df[w] || 0) + 0.5) / ((df[w] || 0) + 0.5));
        score += idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * d.len / avg));
      });
      return { ...d.c, score };
    })
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, k);
}

// A quote is accepted only if it appears in the document text.
export function quoteIsSupported(quote, text) {
  const q = norm(quote || "");
  return q.length >= 12 && norm(text).includes(q);
}

export function findQuote(quote, chunks) {
  const needle = norm(String(quote || ""));
  if (needle.length < 12) return null;
  return (chunks || []).find((chunk) => norm(chunk.text || "").includes(needle)) || null;
}

export function spreadSample(chunks, budget = 48000) {
  if (!Array.isArray(chunks) || !chunks.length) return [];
  const total = chunks.reduce((sum, chunk) => sum + (chunk.text || "").length, 0);
  if (total <= budget) return [...chunks];
  const stride = Math.max(1, Math.ceil(total / budget));
  const picked = [];
  let used = 0;
  chunks.forEach((chunk, index) => {
    if (index % stride === 0 && used + (chunk.text || "").length <= budget) {
      picked.push(chunk);
      used += (chunk.text || "").length;
    }
  });
  return picked;
}
