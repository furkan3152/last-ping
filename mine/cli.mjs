// The miner in a console, for a computer without a screen. The same program as on the page (site/mine.html), only the face is another one.
//   node mine/cli.mjs [KEY]   with the key of a miner that already exists, or without one for a new miner. site/mine.sh fetches this program and starts it
import { execFileSync } from "node:child_process";
import { appendFileSync, existsSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { availableParallelism, homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { openMiner } from "../site/js/mine/work.js";
import { openStore } from "../site/js/mine/store.js";
import { proof } from "../site/js/mine/proof.js";
import { complaint, words as w } from "../site/js/mine/words.js";
import { WAYS } from "../site/js/mine/plan.js";
import { way } from "../site/js/mine/way.js";
import * as wallet from "../site/js/mine/wallet.js";
import * as chain from "../site/js/mine/send.js";
import * as box from "../site/js/mine/box.js";
import { picture } from "./picture.mjs";

const PAGE = "https://lastping.org/mine", RECORD = "https://furkan3152.github.io/last-ping-record/", cores = availableParallelism();
const { values: o, positionals: [key] } = parseArgs({ allowPositionals: true, options: {
  threads: { type: "string" }, name: { type: "string" }, learn: { type: "string" }, home: { type: "string", default: join(homedir(), ".last-ping") },
  record: { type: "string", default: RECORD }, lessons: { type: "string" }, box: { type: "string", default: "box.lastping.org lastping.pages.dev" }, network: { type: "string", default: "test" }, netuid: { type: "string", default: "775" },
  say: { type: "string" }, stop: { type: "boolean" }, help: { type: "boolean", short: "h" } } });

if (o.help) {
  console.log(`Last Ping miner. The same as ${PAGE}, for a console.

  curl -fsSL ${PAGE}.sh | sh -s -- [KEY] [--learn WAY] [--threads N] [--name NAME] [--home FOLDER]
  curl -fsSL ${PAGE}.sh | sh -s -- --stop
  curl -fsSL ${PAGE}.sh | sh -s -- --say "YOUR WORDS"     signs them with your miner and writes them to the chain, where everybody can read them for ever

Without a key it makes a new miner. The key of this one then stands in FOLDER/key.txt, and FOLDER is ~/.last-ping if you do not choose another.

WAY is how your networks learn. Without --learn it is quick, or what you chose last time:
${Object.keys(WAYS).map(id => `  ${id.padEnd(8)}${w.ways[id].text}`).join("\n")}`);
  process.exit();
}

if (o.learn && !Object.hasOwn(WAYS, o.learn)) { console.error(w.noWay(Object.keys(WAYS))); process.exit(1); }
process.title = "last-ping cli.mjs";                                     // so that the key does not stand in the list of programs, which everybody on the computer can read
console.info = () => {};                                                 // what went wrong stands in the picture
const at = name => join(o.home, name), boxes = o.box.split(" "), store = await openStore(at("miner")), threads = o.threads && Math.max(1, Math.min(cores, Number(o.threads) || cores));
const give = why => { console.error(why); process.exit(1); };
let planned;

// One miner at a time in one folder. A second start only looks at the first one. After a restart of the computer another program may have its number.
const program = pid => { const at = `/proc/${pid}/cmdline`; try { return existsSync(at) ? readFileSync(at, "utf8") : execFileSync("ps", ["-p", `${pid}`, "-o", "command="], { encoding: "utf8" }); } catch { return ""; } };
const running = existsSync(at("pid")) && Number(readFileSync(at("pid"), "utf8")), alive = running && running !== process.pid && /cli\.mjs/.test(program(running));
if (o.stop) { if (alive) process.kill(running); console.log(alive ? w.stopped : w.notRunning); process.exit(); }

const mine = await store.get("secret");
if (key && mine && key !== mine) give(w.otherKey(o.home));

if (o.say !== undefined) {                                               // also while the miner is at work: the chain takes one after the other
  if (!mine) give(w.sayNobody);
  console.log(w.sayBusy);
  const r = await chain.say({ network: o.network, netuid: Number(o.netuid), wallet: await wallet.openWallet(mine), text: o.say }).catch(e => ({ note: e.message }));
  if (!r.ok) give(r.note);
  console.log(w.sayDone(r.block));
  process.exit();
}

const screen = picture(process.stdout, { key: at("key.txt"), page: PAGE });
if (alive) {
  const seen = () => JSON.parse(readFileSync(at("view.json"), "utf8"));
  try { const v = seen(); if (o.name && box.cleanName(o.name) !== v.name || threads && threads !== v.threads || o.learn && o.learn !== v.chosen) give(w.atWork); } catch { /* it has just begun */ }
  setInterval(() => { try { process.kill(running, 0); screen.show(seen()); } catch (e) { if (e.code !== "ENOENT") { screen.end(); process.exit(); } } }, 1000);
  process.on("SIGINT", () => { try { process.kill(running); } catch { /* it is gone already */ } screen.end(); process.exit(); });
} else {
  writeFileSync(at("pid"), String(process.pid));
  const miner = await openMiner({ store, settings: { network: o.network, netuid: Number(o.netuid), lessons: folder(o.lessons ?? `${o.record}training/lessons/`), record: folder(o.record), cores, threads: cores }, chain, wallet,
    box: { cleanName: box.cleanName, reach: () => box.reach(boxes), address: a => box.address({ ...a, box: boxes[0] }), put: a => box.put({ ...a, box: boxes[0] }) }, test: (body, last) => proof(body, last, folder(o.record)), hear: soon });
  function soon(view) { planned ??= setTimeout(() => { planned = null; draw(view); }, 250); }
  function draw(view) {
    const small = { ...view, way: view.file ? null : way(view), glimpses: Object.fromEntries(Object.entries(view.glimpses).map(([id, g]) => [id, { ...g, last: 0 }])), team: view.team && { ...view.team, last: 0 }, file: view.file && { ...view.file, last: 0 } };
    try {                                                                // neither a full disk nor a mistake in the picture stops the miner
      writeFileSync(at("view.json~"), JSON.stringify(small)); renameSync(at("view.json~"), at("view.json"));           // for a second start that only looks
    } catch { /* the second window has to wait */ }
    try { screen.show(small); } catch (e) { try { appendFileSync(at("errors.txt"), `${e.stack}\n`); } catch { /* no room for it */ } }
  }
  const leave = () => { screen.end(); rmSync(at("pid"), { force: true }); process.exit(); };
  process.on("SIGINT", leave).on("SIGTERM", leave).on("SIGHUP", () => screen.away());           // the window may be closed, the miner goes on
  try {
    if (key && !mine) await miner.adopt(key);
    if (o.name && !await miner.rename(o.name)) throw new Error(w.nameBad);
    if (threads) await miner.threads(threads);
    if (o.learn) await miner.choose(o.learn);
    if (miner.view.rest) await miner.tend(); else await miner.start();                         // one that rests wakes up when there are new lessons
    if (!miner.secret()) throw new Error(complaint(miner.view.trouble));
    writeFileSync(at("key.txt"), miner.secret() + "\n", { mode: 0o600 });
    draw(miner.view);
    setInterval(() => {}, 1 << 30);                                      // it lives on while it rests or waits
  } catch (e) { screen.end(); rmSync(at("pid"), { force: true }); give(e.message); }
}

// A folder on this computer or on the web, as an address with a slash at the end.
function folder(where) { return (/^https?:/.test(where) ? where : pathToFileURL(where).href).replace(/\/*$/, "/"); }
