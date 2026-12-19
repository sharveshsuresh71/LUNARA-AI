import { checkRateLimit } from "../../lib/rate-limit";
export const config = { api: { bodyParser: { sizeLimit: "4.5mb" } } };
const MAX_BYTES = 3 * 1024 * 1024;

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  const limit = checkRateLimit(req);
  if (!limit.allowed) { res.setHeader("Retry-After", String(limit.retryAfter)); return res.status(429).json({ error: "Too many uploads from this connection. Please wait a few minutes and try again." }); }
  try {
    const encoded = String(req.body?.base64 || "").replace(/^data:application\/pdf;base64,/i, "");
    if (!encoded || !/^[A-Za-z0-9+/]+={0,2}$/.test(encoded)) return res.status(400).json({ error: "No valid PDF file was received." });
    if (encoded.length > Math.ceil(MAX_BYTES * 4 / 3) + 8) return res.status(413).json({ error: "PDF is too large. The current upload limit is 3 MB." });
    const buf = Buffer.from(encoded, "base64");
    if (!buf.length || buf.length > MAX_BYTES) return res.status(413).json({ error: "PDF is too large. The current upload limit is 3 MB." });
    if (!buf.subarray(0, 5).toString("ascii").startsWith("%PDF-")) return res.status(400).json({ error: "This file does not have a valid PDF header." });
    const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
    const task = pdfjs.getDocument({ data: new Uint8Array(buf), useSystemFonts: true, disableFontFace: true, isEvalSupported: false });
    const doc = await task.promise;
    try {
      if (!doc.numPages || doc.numPages > 250) return res.status(413).json({ error: "PDFs must contain between 1 and 250 pages." });
      const pages = [];
      let total = 0;
      for (let i = 1; i <= doc.numPages; i++) {
        const page = await doc.getPage(i);
        const content = await page.getTextContent();
        const text = content.items.map((item) => item.str || "").join(" ").replace(/\s+/g, " ").trim();
        pages.push(text); total += text.length;
        if (total > 900000) return res.status(413).json({ error: "This PDF contains too much text for the current workspace. Split it into smaller files." });
      }
      if (total < 40) return res.status(400).json({ error: "No selectable text was found. Scanned PDFs need OCR before LUNARA can read them." });
      return res.status(200).json({ pages, pageCount: doc.numPages, charCount: total });
    } finally { await doc.destroy(); }
  } catch (error) {
    if (error?.name === "PasswordException") return res.status(400).json({ error: "This PDF is password-protected. Remove the password and upload it again." });
    return res.status(400).json({ error: "Could not read this PDF. It may be damaged, encrypted or unsupported." });
  }
}
