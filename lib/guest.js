// Guest identity for users who are not signed in.
// A random UUID is generated once per browser and sent as X-Guest-Id.
// The backend scopes guest data to that id only; it never grants access to account data.
const KEY = "lunara-guest-id";
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
let cached = "";

function newId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  const b = new Uint8Array(16);
  globalThis.crypto.getRandomValues(b);
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

export function getGuestId() {
  if (cached) return cached;
  if (typeof window === "undefined") return "";
  let id = "";
  try { id = (window.localStorage.getItem(KEY) || "").toLowerCase(); } catch {}
  if (!UUID.test(id)) {
    id = newId();
    try { window.localStorage.setItem(KEY, id); } catch {}
  }
  cached = id;
  return id;
}
