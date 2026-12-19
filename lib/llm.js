// Server-only Gemini/Groq client. Provider keys must never be exposed to the browser.
const RETRYABLE = new Set([408, 429, 500, 502, 503, 504]);

export async function callJSON(prompt, system = "You are LUNARA AI, a careful document-grounded study assistant.") {
  const providers = [];
  if (process.env.GEMINI_API_KEY) providers.push("gemini");
  if (process.env.GROQ_API_KEY) providers.push("groq");
  if (!providers.length) throw new Error("AI is not configured yet. Add GEMINI_API_KEY or GROQ_API_KEY to your Vercel environment variables.");
  let lastError;
  for (const provider of providers) {
    try { return await callProvider(provider, prompt, system); }
    catch (error) { lastError = error; }
  }
  throw new Error(lastError?.message || "The AI service is temporarily unavailable. Please try again.");
}

async function callProvider(provider, prompt, system) {
  const timeoutMs = Math.min(90000, Math.max(8000, Number(process.env.LLM_TIMEOUT_MS) || 12000));
  const model = provider === "gemini" ? (process.env.GEMINI_MODEL || "gemini-2.5-flash") : (process.env.GROQ_MODEL || "llama-3.3-70b-versatile");
  for (let attempt = 0; attempt < 2; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      let response;
      if (provider === "gemini") {
        response = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`, {
          method: "POST", signal: controller.signal,
          headers: { "Content-Type": "application/json", "x-goog-api-key": process.env.GEMINI_API_KEY },
          body: JSON.stringify({ systemInstruction: { parts: [{ text: system }] }, contents: [{ role: "user", parts: [{ text: `${prompt}\n\nReturn ONLY a valid JSON object. Do not include markdown fences.` }] }], generationConfig: { responseMimeType: "application/json", temperature: 0.2 } }),
        });
      } else {
        response = await fetch("https://api.groq.com/openai/v1/chat/completions", {
          method: "POST", signal: controller.signal,
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${process.env.GROQ_API_KEY}` },
          body: JSON.stringify({ model, temperature: 0.2, response_format: { type: "json_object" }, messages: [{ role: "system", content: system }, { role: "user", content: `${prompt}\n\nReturn ONLY a valid JSON object.` }] }),
        });
      }
      if (!response.ok) {
        if (RETRYABLE.has(response.status) && attempt < 1) { await delay(500 * (2 ** attempt)); continue; }
        if ([401, 403].includes(response.status)) throw new Error("The AI provider rejected its API key. Check the server environment variables.");
        if (response.status === 404) throw new Error(`The configured ${provider === "gemini" ? "Gemini" : "Groq"} model was not found. Check ${provider === "gemini" ? "GEMINI_MODEL" : "GROQ_MODEL"}.`);
        if (response.status === 429) throw new Error("The AI provider is rate-limited. Wait a moment and try again.");
        throw new Error("The AI provider could not process this request. Try again shortly.");
      }
      let data;
      try { data = await response.json(); }
      catch { throw new Error("The AI provider returned an invalid response."); }
      const raw = provider === "gemini" ? data?.candidates?.[0]?.content?.parts?.map((p) => p.text || "").join("") : data?.choices?.[0]?.message?.content;
      return parseJSON(raw || "");
    } catch (error) {
      if (error.name === "AbortError") {
        if (attempt < 1) { await delay(500 * (2 ** attempt)); continue; }
        throw new Error("The AI request timed out. Try again with a shorter question or document section.");
      }
      if (attempt < 1 && (/fetch|network/i.test(error.message || "") || /invalid response/i.test(error.message || ""))) { await delay(500 * (2 ** attempt)); continue; }
      throw error;
    } finally { clearTimeout(timer); }
  }
  throw new Error("The AI service is temporarily unavailable.");
}

function delay(ms) { return new Promise((resolve) => setTimeout(resolve, ms)); }
function parseJSON(raw) {
  const text = String(raw).replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "").trim();
  try {
    const parsed = JSON.parse(text);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error();
    return parsed;
  } catch {
    const start = text.indexOf("{"); const end = text.lastIndexOf("}");
    if (start >= 0 && end > start) {
      try { const parsed = JSON.parse(text.slice(start, end + 1)); if (parsed && !Array.isArray(parsed) && typeof parsed === "object") return parsed; } catch {}
    }
    throw new Error("The AI returned an invalid response. Please regenerate.");
  }
}
