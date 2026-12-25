// The miner in a console, for a computer without a screen. The same program as on the page (site/mine.html), only the face is another one.
//   node mine/cli.mjs [KEY]   with the key of a miner that already exists, or without one for a new miner
import { execFileSync } from "node:child_process";
import { appendFileSync, existsSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { availableParallelism, homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { openMiner } from "../site/js/mine/miner.js";
import { openStore } from "../site/js/mine/store.js";
import { proof } from "../site/js/mine/proof.js";
import { WORDS } from "../site/js/mine/words.js";
import { way } from "../site/js/mine/way.js";
import * as wallet from "../site/js/mine/wallet.js";
import * as chain from "../site/js/mine/send.js";
import * as box from "../site/js/mine/box.js";
import { picture } from "./picture.mjs";

const PAGE = "https://furkan3152.github.io/last-ping/mine.html", RECORD = "https://furkan3152.github.io/last-ping-record/", cores = availableParallelism();
const { values: o, positionals: [key] } = parseArgs({ allowPositionals: true, options: {
  threads: { type: "string" }, name: { type: "string" }, lang: { type: "string", default: /^tr/i.test(process.env.LANG ?? "") ? "tr" : "en" }, home: { type: "string", default: join(homedir(), ".last-ping") },
  record: { type: "string", default: RECORD }, lessons: { type: "string" }, box: { type: "string", default: "lastping.pages.dev" }, network: { type: "string", default: "test" }, netuid: { type: "string", default: "775" },
  stop: { type: "boolean" }, help: { type: "boolean", short: "h" } } });

if (o.help) {
  console.log(`Last Ping miner. The same as ${PAGE}, for a console.

  node mine/cli.mjs [KEY] [--threads N] [--name NAME] [--lang en|tr] [--home FOLDER]
  node mine/cli.mjs --stop

Without a key it makes a new miner. The key of this one then stands in FOLDER/key.txt, and FOLDER is ~/.last-ping if you do not choose another.`);
  process.exit();
}

const w = WORDS[o.lang] ?? WORDS.en, at = name => join(o.home, name), boxes = o.box.split(" "), store = await openStore(at("miner"));
let planned;

// One miner at a time in one folder. A second start only looks at the first one. After a restart of the computer another program may have its number.
const program = pid => { const at = `/proc/${pid}/cmdline`; try { return existsSync(at) ? readFileSync(at, "utf8") : execFileSync("ps", ["-p", `${pid}`, "-o", "command="], { encoding: "utf8" }); } catch { return ""; } };
const running = existsSync(at("pid")) && Number(readFileSync(at("pid"), "utf8")), alive = running && running !== process.pid && /cli\.mjs/.test(program(running));
if (o.stop) { if (alive) process.kill(running); console.log(alive ? w.stopped : w.notRunning); process.exit(); }

const screen = picture(process.stdout, w, { key: at("key.txt"), page: PAGE });
if (alive) {
  setInterval(() => { try { screen.show(JSON.parse(readFileSync(at("view.json"), "utf8"))); process.kill(running, 0); } catch { screen.end(); process.exit(); } }, 1000);
} else {
  writeFileSync(at("pid"), String(process.pid));
  const miner = await openMiner({ store, settings: { network: o.network, netuid: Number(o.netuid), lessons: folder(o.lessons ?? `${o.record}training/columns/`), cores, threads: cores }, chain, wallet,
    box: { cleanName: box.cleanName, reach: () => box.reach(boxes), address: a => box.address({ ...a, box: boxes[0] }), put: a => box.put({ ...a, box: boxes[0] }) }, test: (body, last) => proof(body, last, folder(o.record)), hear: soon });
  function soon(view) { planned ??= setTimeout(() => { planned = null; try { draw(view); } catch (e) { appendFileSync(at("errors.txt"), `${e.stack}\n`); } }, 250); }        // a picture that fails does not stop the miner
  function draw(view) {
    const small = { ...view, way: view.file ? null : way(view), glimpses: Object.fromEntries(Object.entries(view.glimpses).map(([id, g]) => [id, { ...g, last: 0 }])), team: view.team && { ...view.team, last: 0 }, file: view.file && { ...view.file, last: 0 } };
    writeFileSync(at("view.json~"), JSON.stringify(small)); renameSync(at("view.json~"), at("view.json"));             // for a second start that only looks
    screen.show(small);
  }
  const leave = () => { screen.end(); rmSync(at("pid"), { force: true }); process.exit(); };
  process.on("SIGINT", leave).on("SIGTERM", leave).on("SIGHUP", () => screen.away());           // the window may be closed, the miner goes on
  try {
    if (key && key !== miner.secret()) {
      if (miner.secret()) throw new Error(w.otherKey(o.home));
      await miner.adopt(key);
    }
    if (o.name && !await miner.rename(o.name)) throw new Error(w.nameBad);
    if (o.threads) await miner.threads(Math.max(1, Math.min(cores, Number(o.threads) || cores)));
    await miner.start();
    writeFileSync(at("key.txt"), miner.secret() + "\n", { mode: 0o600 });
    draw(miner.view);
  } catch (e) { screen.end(); console.error(e.message); rmSync(at("pid"), { force: true }); process.exit(1); }
}

// A folder on this computer or on the web, as an address with a slash at the end.
function folder(where) { return (/^https?:/.test(where) ? where : pathToFileURL(where).href).replace(/\/*$/, "/"); }
