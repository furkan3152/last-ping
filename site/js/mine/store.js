// What the miner keeps between two visits: its wallet, its name and every finished network. In a browser that is a small database
// of this page, under Node a folder. Nothing of it is ever sent anywhere.
import { NODE } from "./thread.js";

export const openStore = where => NODE ? folder(where) : database(where ?? "last-ping-miner");

// get(key), set(key, value); value undefined deletes. all(prefix) gives the values of all keys that begin like this.
async function database(name) {
  const db = await new Promise((yes, no) => {
    const r = indexedDB.open(name, 1);
    r.onupgradeneeded = () => r.result.createObjectStore("things");
    r.onsuccess = () => yes(r.result);
    r.onerror = () => no(r.error);
  });
  const run = (mode, what) => new Promise((yes, no) => {
    const t = db.transaction("things", mode), r = what(t.objectStore("things"));
    t.oncomplete = () => yes(r.result);
    t.onerror = t.onabort = () => no(t.error);
  });
  return {
    get: key => run("readonly", s => s.get(key)),
    set: (key, value) => run("readwrite", s => value === undefined ? s.delete(key) : s.put(value, key)),
    all: prefix => run("readonly", s => s.getAll(IDBKeyRange.bound(prefix, prefix + "\uffff"))),
  };
}

// One file for each key. The values go through the same copying that the browser's database uses, so lists of numbers stay what they are.
async function folder(where) {
  const [fs, path, v8] = await Promise.all([import("node:fs/promises"), import("node:path"), import("node:v8")]);
  await fs.mkdir(where, { recursive: true, mode: 0o700 });
  const at = key => path.join(where, encodeURIComponent(key)), read = async file => v8.deserialize(await fs.readFile(file));
  async function write(key, value) {
    if (value === undefined) return fs.rm(at(key), { force: true });
    await fs.writeFile(at(key) + "~", v8.serialize(value), { mode: 0o600 });             // first beside it, so that a power cut never leaves half a wallet
    await fs.rename(at(key) + "~", at(key));
  }
  let before = null;
  return {
    get: key => read(at(key)).catch(e => { if (e.code !== "ENOENT") throw e; }),
    set: (key, value) => before = Promise.allSettled([before]).then(() => write(key, value)),              // one after the other, as in a database
    async all(prefix) {
      const names = (await fs.readdir(where)).filter(n => !n.endsWith("~") && decodeURIComponent(n).startsWith(prefix));
      return Promise.all(names.sort().map(n => read(path.join(where, n))));
    },
  };
}
