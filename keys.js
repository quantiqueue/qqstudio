// API keys of connected engines (type "openai"), in keys.json in the data folder: {<engine id>: "<key>"}. Kept apart from
// engines.json so it is never sent to the page or written into logs and session files; the page only gets a hint
// (••••a1b2). Plain text on disk like the rest of the data folder (encryption at rest is out of scope); owner-only
// permissions off Windows.
const fs = require("fs"), path = require("path");
const P = require("./paths");
const FILE = path.join(P.home, "keys.json");

let cache = null;
function read() {
  if (cache) return cache;
  try { cache = JSON.parse(fs.readFileSync(FILE, "utf8")) || {}; } catch { cache = {}; }
  return cache;
}
function write(data) {
  cache = data;
  fs.mkdirSync(path.dirname(FILE), { recursive: true });
  const tmp = FILE + ".tmp";
  fs.writeFileSync(tmp, JSON.stringify(data, null, 1), { mode: 0o600 });
  fs.renameSync(tmp, FILE);
  if (process.platform !== "win32") try { fs.chmodSync(FILE, 0o600); } catch {}
}
const get = (id) => read()[id] || "";
function set(id, key) {
  const d = { ...read() };
  const k = String(key || "").trim();
  if (k) d[id] = k; else delete d[id];
  write(d);
}
const remove = (id) => { if (read()[id]) set(id, ""); };
const hint = (id) => { const k = get(id); return k ? "••••" + k.slice(-4) : ""; };
const all = () => Object.values(read()).filter(Boolean); // for masking

module.exports = { get, set, remove, hint, all };
