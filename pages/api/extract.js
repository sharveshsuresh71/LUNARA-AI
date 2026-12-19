export const config = { api: { bodyParser: { sizeLimit: "12mb" } } };

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Use POST" });
  try {
    const encoded = String(req.body?.base64 || "");
    // Keep the Base64 request comfortably below Vercel's standard function payload cap.
    if (encoded.length > 4_200_000) return res.status(413).json({ error: "PDF is too large. Please upload a file under 3 MB." });
    const buf = Buffer.from(encoded, "base64");
    if (!buf.length) return res.status(400).json({ error: "No file received." });
    if (buf.slice(0, 4).toString() !== "%PDF") return res.status(400).json({ error: "This is not a PDF file." });
    const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
    const doc = await pdfjs.getDocument({ data: new Uint8Array(buf), useSystemFonts: true, disableFontFace: true }).promise;
    if (doc.numPages > 250) return res.status(413).json({ error: "This PDF has more than 250 pages. Split it into smaller files and try again." });
    const pages = [];
    for (let i = 1; i <= doc.numPages; i++) {
      const tc = await (await doc.getPage(i)).getTextContent();
      pages.push(tc.items.map((x) => x.str).join(" "));
    }
    const total = pages.join(" ").replace(/\s+/g, "").length;
    if (total < 20) return res.status(400).json({ error: "No selectable text found. Scanned PDFs need OCR first." });
    res.json({ pages });
  } catch (e) {
    res.status(500).json({ error: "Could not read this PDF: " + e.message });
  }
}
