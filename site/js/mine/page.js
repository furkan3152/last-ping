// The page of the miner: it shows what miner.js is doing and passes on what the person wants. The words come first, everything heavy later.
import { WORDS, complaint, less } from "./words.js";
import { way } from "./way.js";

const $ = id => document.getElementById(id), { lessons, network, netuid, ...data } = document.documentElement.dataset, BOX = data.box.split(" ");       // the first address of the box stands in the locks
const HOURS = [24, 48, 72], FAUCET = $("faucet").href;
const node = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
const MEGABYTES = 60;                                                    // of the first download
let w, miner, sea, old = false, alone = true, story = null, listed = [], drawn = {}, screen, planned = 0, areas = null, answers = null;
const copies = { "copy-address": () => w.copy, "copy-link": () => w.link, "copy-console": () => w.console };

// --- the language ----------------------------------------------------------------------------------------------------

$("lang").onclick = () => {
  speak(w.locale === "tr" ? "en" : "tr");
  history.replaceState(null, "", `?lang=${w.locale}`);
};

function speak(lang) {
  w = WORDS[lang];
  document.documentElement.lang = lang;
  for (const e of document.querySelectorAll("[data-word]")) e.textContent = w[e.dataset.word];
  document.title = `${w.title}: Last Ping`;
  $("lang").textContent = w.other; $("lang").lang = lang === "tr" ? "en" : "tr";
  $("files-head").replaceChildren(...[w.handed, w.mark, w.state].map(t => node("th", { scope: "col" }, t)));
  $("ask").replaceChildren(...w.ask.map(([q, a, more]) => node("div", {}, node("dt", {}, q), node("dd", {}, a, ...more ? [" ", node("a", { href: `https://github.com/furkan3152/last-ping/blob/main/docs/miner${lang === "tr" ? ".tr" : ""}.md` }, more), "."] : []))));
  for (const id of ["copy-address", "copy-link", "copy-console"]) $(id).textContent = copies[id]();
  drawn = {};
  draw(); area();
}

// --- the button --------------------------------------------------------------------------------------------------------

async function open() {
  const [{ openMiner }, { openStore }, { proof }, wallet, chain, box, { RECORD }] = await Promise.all([import("./miner.js"), import("./store.js"), import("./proof.js"), import("./wallet.js"),
    import("./send.js"), import("./box.js"), import("../data.js")]);
  alone = await new Promise(yes => navigator.locks.request("last-ping-miner", { ifAvailable: true }, lock => { yes(!!lock); return lock && new Promise(() => {}); }));
  if (!alone) { navigator.locks.request("last-ping-miner", () => location.reload()); return draw(); }            // as soon as the other tab is closed
  const cores = navigator.hardwareConcurrency || 4, base = new URL(lessons, location.href).href;
  miner = await openMiner({ store: await openStore(), settings: { network, netuid: +netuid, lessons: base, cores, threads: Math.max(1, cores - 1) }, chain, wallet,
    box: { cleanName: box.cleanName, reach: () => box.reach(BOX), address: a => box.address({ ...a, box: BOX[0] }), put: a => box.put({ ...a, box: BOX[0] }) },
    test: (body, last) => proof(body, last, RECORD), hear: () => soon() });
  if (key && key !== miner.secret()) await take(key, called);
  $("go").onclick = press;
  $("go").disabled = false;
  if (miner.wasOn) press();
  draw();
  look(base).catch(e => console.info("the chart", e));
  setInterval(listing, 600000); listing();
}

async function take(secret, name) {
  if (miner.secret()) {
    $("which").showModal();
    await new Promise(yes => $("which").onclose = yes);
    if ($("which").returnValue !== "new") return;
  }
  await miner.adopt(secret).then(() => name && miner.rename(name), e => { story = e; });
}

async function press() {
  story = null;
  if (miner.view.on) { screen?.release(); return miner.stop(); }
  navigator.storage?.persist?.();                                        // asks the browser not to throw the key away when the disk is full
  awake();
  await miner.start().catch(e => { story = e; });
  draw();
}

// The computer does not fall asleep while it learns. A browser forgets that whenever the page is out of sight.
const awake = async () => { screen = await navigator.wakeLock?.request("screen").catch(() => null); };
document.addEventListener("visibilitychange", () => { if (miner?.view.on && !document.hidden) awake(); });

// --- drawing ------------------------------------------------------------------------------------------------------------

const soon = () => { planned ||= setTimeout(() => { planned = 0; draw(); }, 100); };

// Writes only what has changed, so that a reader's selection and a screen reader are left in peace.
function put(id, text, e = $(id)) { if (drawn[id] !== text) { drawn[id] = text; e.textContent = text; } }

function draw() {
  const v = miner?.view;
  put("go", v?.on ? w.pause : v?.nets.length ? w.on : w.go);
  put("now", said(v));
  put("trouble", old ? w.trouble.old : story ? String(story.message ?? story) : v?.trouble ? complaint(w, v.trouble) : "");
  if (!v) return;
  power(v); steps(v); yours(v); files(v);
  strip(v);
}

// What the computer is doing, in one line.
function said(v) {
  if (!alone) return w.elsewhere;
  if (!v || old) return "";
  if (v.on && v.loading !== null) return w.loading(v.loading);
  if (v.on) return v.work.some(Boolean) ? w.busy(v.work.filter(Boolean).length) : w.opening;
  if (v.rest) return `${w.rest} ${w.mayClose}`;
  if (v.nets.length) return v.open ? w.paused : w.again(v.nets.length);
  return `${w.first(MEGABYTES)}${matchMedia("(pointer: coarse) and (max-width: 900px)").matches ? ` ${w.phone}` : ""}`;
}

function power({ cores, threads }) {
  const list = [[Math.max(1, cores - 1), w.all], [cores >> 1, w.half], [cores >> 2, w.quarter]].filter(([n], i, all) => n && all.findIndex(x => x[0] === n) === i), id = `${threads} ${w.locale}`;
  $("power").hidden = list.length < 2;
  if (drawn.power === id) return;
  drawn.power = id;
  $("power-choice").replaceChildren(...list.map(([n, text]) => node("button", { type: "button", ariaPressed: String(n === threads), onclick: () => miner.threads(n) }, text)));
}

function step(id, state, text) {
  const e = $(id), look = state === "done" ? "done" : state ? "now-on" : "";
  if (e.className !== look) e.className = look;
  put(`${id}-text`, text, e.querySelector("p"));
}

function steps(v) {
  const good = v.file && !v.next?.weak, last = v.locks.at(-1) ?? (v.last && { ...v.last, sent: true }), working = v.on && v.loading === null, bar = $("learn").querySelector("progress");
  const { done, minutes } = v.file ? {} : way(v);
  bar.hidden = !(working && !v.file);
  if (!bar.hidden) bar.value = done;
  step("learn", v.file ? good ? "done" : "on" : v.on, v.file ? good ? w.learnDone(v.file.ahead, v.on) : w.learnWeak(v.file.ahead) : working ? minutes === null ? w.learnFirst : w.learnLeft(minutes) : w.learn0);

  const need = v.coldkey && v.uid === null && v.chain, enough = v.need && v.coins >= v.need;
  step("coins", v.uid !== null ? "done" : v.coldkey, v.uid !== null ? w.coinsDone(v.uid) : v.busy === "place" ? w.place : enough ? w.coinsHere(v.coins) : w.coins0);
  document.querySelector(".address").hidden = !need || enough;
  put("address", v.coldkey ?? "");
  $("copy-address").classList.toggle("main", !!need);
  if (v.chain) put("coins-now", `${w.coinsNow} ${w.coinsWait(v.chain.at)}`);

  const wait = v.next?.do === "wait" && v.next.until;
  step("enter", last?.sent ? "done" : v.uid !== null && good ? "on" : "", v.busy === "lock" ? w.enterLock : v.busy === "box" ? w.enterBox : last?.sent ? `${w.enterDone(last.at, last.ahead)}${wait ? ` ${w.enterWait(wait)}` : ""}` : wait ? w.enterWait(wait) : w.enter0);
  step("sea", last?.sent ? "on" : "", last?.sent ? w.seaWait(Math.ceil(last.at / 864e5) * 864e5, Math.ceil(last.at / 864e5) * 864e5 + 4 * 864e5 + 78 * 36e5) : w.sea0);
}

function yours(v) {
  $("yours").hidden = !v.coldkey;
  if (!v.coldkey) return;
  const rows = [[w.address, v.coldkey], [w.hotkey, v.hotkey], [w.coinsLeft, v.coins === null ? "…" : v.coins.toLocaleString(w.locale === "tr" ? "tr-TR" : "en-US", { maximumFractionDigits: 4 })]], id = JSON.stringify(rows);
  if (drawn.facts !== id) { drawn.facts = id; $("facts").replaceChildren(...rows.flatMap(([k, x]) => [node("dt", {}, k), node("dd", {}, x)])); }
  if (drawn.name !== v.name) { drawn.name = v.name; if (document.activeElement !== $("name")) $("name").value = v.name; }
}

$("naming").onsubmit = async e => {
  e.preventDefault();
  const kept = await miner.rename($("name").value);
  if (kept) $("name").value = miner.view.name;
  $("name-note").textContent = kept ? w.nameKept : w.nameBad;
};

// --- the files, as the public record sees them ----------------------------------------------------------------------------

async function listing() {
  if (!miner?.view.hotkey) return;
  const { RECORD } = await import("../data.js"), index = await fetch(`${RECORD}index.json`, { cache: "no-cache" }).then(r => r.json()).catch(() => null);
  if (index) { listed = index.line.filter(e => e.hotkey === miner.view.hotkey); drawn.files = null; draw(); }
}

function files(v) {
  const known = new Set(v.locks.map(l => l.sha)), rows = [...v.locks.map(l => ({ at: l.at, ahead: l.ahead, url: l.url, block: l.block, entry: listed.find(e => e.sha256 === l.sha) })),
    ...listed.filter(e => !known.has(e.sha256)).map(e => ({ at: e.locked_at * 1000, url: e.url, block: e.block, entry: e }))].sort((a, b) => b.at - a.at), id = JSON.stringify([rows, w.locale]);
  $("files").hidden = !rows.length;
  if (drawn.files === id) return;
  drawn.files = id;
  const state = ({ entry: e, at }) => !e || !e.days.length && e.status !== "failed" ? w.states.before(Math.ceil(at / 864e5) * 864e5) : e.status === "champion" ? w.states.champion(e.share)
    : e.status === "waiting" ? w.states.waiting(e.days.length, e.ratio, e.asks ?? 0.02) : w.states.failed(e.why || e.note || "");
  $("files-body").replaceChildren(...rows.map(r => node("tr", {}, node("th", { scope: "row" }, new Date(r.at).toLocaleString(w.locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }),
    ...r.block ? [node("small", {}, node("a", { href: `https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/${r.block}`, target: "_blank", rel: "noopener" }, w.see))] : []),
    node("td", {}, r.ahead === undefined ? "" : less(r.ahead, w.locale)), node("td", {}, state(r)))));
}

// --- what the networks see ----------------------------------------------------------------------------------------------------

async function look(base) {
  const { openSea } = await import("./sea.js");
  sea = await openSea($("chart"), base, a => { areas = a; area(); });
  $("hours").replaceChildren(...HOURS.map((h, i) => node("button", { type: "button", ariaPressed: String(i === 1), onclick: e => { for (const b of $("hours").children) b.ariaPressed = String(b === e.target); sea.hour(i); } }, w.hours(h))));
  $("another").onclick = () => sea.another();
  draw();
}

function area() {
  [...$("hours").children].forEach((b, i) => { b.textContent = w.hours(HOURS[i]); });
  if (!areas) return;
  $("chart-area").textContent = areas.yours ? w.chartYou(areas.yours, areas.free) : w.chartNone(areas.free);
  $("chart-text").textContent = w.chart(areas.code, areas.heard, areas.hours);
}

async function strip(v) {
  const id = JSON.stringify([v.nets.length, v.team?.members, Object.values(v.glimpses).map(g => [g.id, g.done]), innerWidth, w.locale, !!sea]);
  if (drawn.strip === id) return;
  drawn.strip = id;
  (await import("./strip.js")).strip($("nets"), v, { ...w, less: x => less(x, w.locale) });
  // On the chart stands the best team so far. Before there is one, all networks that are learning.
  const now = v.team?.last ?? Object.values(v.glimpses).map(g => g.last);
  if (sea && now.length && now !== answers) sea.learned(answers = now);
}
addEventListener("resize", soon);

// --- things to take along --------------------------------------------------------------------------------------------------------

const here = () => new URL(location.pathname, location.href).href;
function copyButton(id, what) {
  $(id).onclick = async () => {
    await navigator.clipboard.writeText(what()).catch(() => prompt("", what()));
    $(id).textContent = w.copied;
    setTimeout(() => { $(id).textContent = copies[id](); }, 2500);
  };
}
copyButton("copy-address", () => miner.view.coldkey);
const link = () => `${here()}#key=${miner.secret()}&name=${miner.view.name}`;
copyButton("copy-link", link);
copyButton("copy-console", () => `curl -fsSL ${new URL("mine.sh", here())} | sh -s -- ${miner.secret()} --name ${miner.view.name}${w.locale === "en" ? "" : ` --lang ${w.locale}`}`);
$("backup").onclick = () => {
  const { coldkey, hotkey } = miner.view, words = miner.words();
  const text = `Last Ping miner\n\nLink with the key:  ${link()}\nAddress (coldkey):  ${coldkey}\nMiner key (hotkey): ${hotkey}\n\nWords of the coldkey: ${words.coldkey}\nWords of the hotkey:  ${words.hotkey}\n\nWhoever has this file has this miner.\n`;
  const a = node("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: `last-ping-${miner.view.name}.txt` });
  a.click();
};

// --- the beginning -------------------------------------------------------------------------------------------------------------------

const wanted = new URLSearchParams(location.search).get("lang");
speak(wanted in WORDS ? wanted : navigator.language.toLowerCase().startsWith("tr") ? "tr" : "en");
const [key, called] = ["key", "name"].map(k => new URLSearchParams(location.hash.slice(1)).get(k));
if (location.hash) history.replaceState(null, "", location.pathname + location.search);          // the key does not stay in the address

old = !(navigator.locks && globalThis.indexedDB && globalThis.DecompressionStream && WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11])));
if (old) draw(); else await open().catch(e => { story = e; draw(); });
