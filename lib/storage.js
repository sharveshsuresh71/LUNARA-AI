const DB_NAME = "lunara-study-v2";
const STORE = "workspace";
const KEY = "lunara-library-v1";
let writeQueue = Promise.resolve();

function openDB() {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") return reject(new Error("IndexedDB is unavailable in this browser."));
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => { if (!request.result.objectStoreNames.contains(STORE)) request.result.createObjectStore(STORE); };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Could not open local study storage."));
    request.onblocked = () => reject(new Error("Local study storage is blocked by another browser tab."));
  });
}

async function getValue(db) {
  return new Promise((resolve, reject) => {
    const request = db.transaction(STORE, "readonly").objectStore(STORE).get(KEY);
    request.onsuccess = () => resolve(request.result || null);
    request.onerror = () => reject(request.error || new Error("Could not read local study storage."));
  });
}
async function setValue(db, value) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).put(value, KEY);
    tx.oncomplete = resolve;
    tx.onerror = () => reject(tx.error || new Error("Could not save your study workspace."));
    tx.onabort = () => reject(tx.error || new Error("Saving your study workspace was interrupted."));
  });
}

export async function loadWorkspace() {
  try {
    const db = await openDB();
    const saved = await getValue(db);
    if (saved && Array.isArray(saved.docs)) return saved;
    let legacy = null;
    try { legacy = JSON.parse(localStorage.getItem(KEY) || "null"); } catch {}
    const initial = legacy && Array.isArray(legacy.docs) ? legacy : { docs: [], activeId: null };
    await setValue(db, initial);
    return initial;
  } catch (error) {
    // Legacy localStorage remains a compatibility fallback for browsers without IndexedDB.
    try { return JSON.parse(localStorage.getItem(KEY) || "null") || { docs: [], activeId: null }; }
    catch { throw error; }
  }
}

export async function saveWorkspace(value) {
  try {
    const db = await openDB();
    const write = writeQueue.then(() => setValue(db, value));
    writeQueue = write.catch(() => {});
    await write;
    return "indexeddb";
  } catch (error) {
    try {
      localStorage.setItem(KEY, JSON.stringify(value));
      return "localstorage";
    } catch {
      throw new Error("Your browser could not save this workspace. Export your study notes before closing this tab, then free browser storage and try again.");
    }
  }
}
