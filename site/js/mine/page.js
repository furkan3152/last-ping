// The page of the miner: it shows what work.js is doing and passes on what the person wants. What never changes stands in mine.html, and everything heavy is loaded later.
import { node } from "../dom.js";
import { DAY } from "./nights.js";
import { fate, steps } from "./steps.js";
import { WAYS } from "./plan.js";
import { way } from "./way.js";
import { room } from "../said.js";
import { complaint, less, words as w } from "./words.js";

const $ = id => document.getElementById(id), { lessons, network, netuid, ...data } = document.documentElement.dataset, BOX = data.box.split(" ");       // the first address of the box stands in the locks
const HOURS = [24, 48, 72], FAUCET = $("faucet").href;
let miner, sea, old = false, alone = true, story = null, drawn = {}, screen, planned = 0, areas = null, answers = null, newest = null;           // the lessons that are public now

// --- the button --------------------------------------------------------------------------------------------------------

async function open() {
  const [{ openMiner }, { openStore }, { proof }, wallet, chain, box, { RECORD }] = await Promise.all([import("./work.js"), import("./store.js"), import("./proof.js"), import("./wallet.js"),
    import("./send.js"), import("./box.js"), import("../data.js")]);
  alone = await new Promise(yes => navigator.locks.request("last-ping-miner", { ifAvailable: true }, lock => { yes(!!lock); return lock && new Promise(() => {}); }));
  if (!alone) {                                                          // as soon as the other tab is closed, from the beginning, and with the key of the link if there was one
    navigator.locks.request("last-ping-miner", () => { if (key) history.replaceState(null, "", `#${new URLSearchParams({ key, ...called && { name: called }, ...learn && { learn } })}`); location.reload(); });
    return draw();
  }
  const cores = navigator.hardwareConcurrency || 4, base = new URL(lessons, location.href).href;
  miner = await openMiner({ store: await openStore(), settings: { network, netuid: +netuid, lessons: base, record: RECORD, cores, threads: Math.max(1, cores - 1) }, chain, wallet,
    box: { cleanName: box.cleanName, reach: () => box.reach(BOX), address: a => box.address({ ...a, box: BOX[0] }), put: a => box.put({ ...a, box: BOX[0] }) },
    test: (body, last) => proof(body, last, RECORD), hear: () => soon() });
  if (key && key !== miner.secret()) await take(key, called, wallet);
  if (key && learn && key === miner.secret()) await miner.choose(learn);
  $("go").onclick = press;
  $("go").disabled = $("own-file").disabled = false;
  if (miner.wasOn && !story) press(); else miner.tend();
  draw();
  look(base).catch(e => {                                                // the chart shows the public record, and the training needs its lessons
    console.info("the chart", e);
    $("notice").textContent = w.noRecord;
    $("notice").hidden = false;
  });
}

// The link that was opened carries the key of a miner.
async function take(secret, name, { openWallet }) {
  try {
    await openWallet(secret);                                            // a damaged key is no choice
    if (miner.secret()) {
      $("which").showModal();
      await new Promise(yes => $("which").onclose = yes);
      if ($("which").returnValue !== "new") return;
      saveKey();                                                         // this browser holds one key, so the old one goes into a file first
    }
    await miner.adopt(secret);
    if (name) await miner.rename(name);
  } catch (e) { story = e; }
}

async function press() {
  story = null;
  if (miner.view.on) return miner.stop();
  navigator.storage?.persist?.();                                        // asks the browser not to throw the key away when the disk is full
  await miner.start();
  draw();
}

// The computer does not fall asleep while it learns. A browser forgets that whenever the page is out of sight.
const awake = async () => { screen = await navigator.wakeLock?.request("screen").catch(() => null); if (!miner.view.on) screen?.release(); };
document.addEventListener("visibilitychange", () => { if (miner?.view.on && !document.hidden) awake(); });

// --- drawing ------------------------------------------------------------------------------------------------------------

const soon = () => { planned ||= setTimeout(() => { planned = 0; draw(); }, 100); };

// Writes only what has changed, so that a reader's selection and a screen reader are left in peace.
function put(id, text, e = $(id)) { if (drawn[id] !== text) { drawn[id] = text; e.textContent = text; } }

function draw() {
  const v = miner?.view;
  put("go", v?.on ? w.pause : v?.nets.length ? w.on : w.go);
  $("go").classList.toggle("main", !v?.rest);                            // nobody has to press it any more
  put("now", said(v));
  put("trouble", old ? w.trouble.old : story ? String(story.message ?? story) : v?.trouble ? complaint(v.trouble) : "");
  if (!v) return;
  if (drawn.on !== v.on) { drawn.on = v.on; if (v.on) awake(); else screen?.release(); }          // also when it wakes or rests by itself
  power(v); ways(v); way4(v); yours(v); files(v); area(v);
  if (drawn.say !== (v.uid !== null)) { drawn.say = v.uid !== null; $("say-box").disabled = !drawn.say; $("say-send").disabled = !$("say-text").value.trim() || left() < 0; $("say-note").textContent = drawn.say ? "" : w.sayLater; }
  strip(v);
}

// What the computer is doing, in one line.
function said(v) {
  if (!alone) return w.elsewhere;
  if (!v || old) return "";
  if (v.on && v.loading !== null) return w.loading(v.loading);
  if (v.on) return v.work.some(Boolean) ? w.busy(v.work.filter(Boolean).length) : w.opening;
  if (v.rest) return `${w.rest(v.chosen)} ${v.next?.do === "wait" ? w.mayWait(v.next.until) : w.mayClose}`;
  if (v.nets.length && !v.open && newest && v.nets.every(n => n.lessons !== newest)) return `${w.renewed} ${w.first(WAYS[v.chosen])}`;
  if (v.nets.length) return !v.open ? w.again(v.nets.length) : v.file && !v.next?.weak && !v.locks.length && !v.last ? w.pausedReady : w.paused;
  return `${w.first(WAYS[v.chosen])}${matchMedia("(pointer: coarse) and (max-width: 900px)").matches ? ` ${w.phone}` : ""}`;
}

function power({ cores, threads }) {
  const box = $("power-choice"), list = [[Math.max(1, cores - 1), w.all], [cores >> 1, w.half], [cores >> 2, w.quarter]].filter(([n], i, all) => n && all.findIndex(x => x[0] === n) === i);
  $("power").hidden = list.length < 2;
  if (!box.childElementCount) box.append(...list.map(([n, text]) => node("button", { type: "button", onclick: () => miner.threads(n) }, text)));
  if (drawn.power === threads) return;
  drawn.power = threads;
  choose(box, list.findIndex(([n]) => n === threads));
}

// How the networks learn is the choice of the person. All ways stand there with their words, so that nobody has to choose one to read about it.
function ways({ chosen }) {
  const box = $("way-choice"), names = Object.keys(WAYS);
  if (!box.childElementCount) box.append(...names.map(id => node("button", { type: "button", onclick: () => miner.choose(id) }, node("strong", {}, w.ways[id].name), " ", node("span", {}, w.ways[id].text))));
  if (drawn.way === chosen) return;
  drawn.way = chosen;
  choose(box, names.indexOf(chosen));
}

// Of the buttons in a box one is chosen. Older browsers know the attribute only, not the property.
const choose = (box, i) => [...box.children].forEach((b, k) => b.setAttribute("aria-pressed", k === i));

function way4(v) {
  const all = steps({ ...v, way: v.file ? null : way(v) });
  if (v.loading !== null) all.learn.text = w.learn0;                     // how much has been loaded stands beside the button already
  for (const [id, { state, text }] of Object.entries(all)) {
    const e = $(id), look = ["", "now-on", "done"][state];
    if (e.className !== look) e.className = look;
    put(`${id}-text`, text, e.querySelector("p"));
  }
  const bar = $("learn").querySelector("progress"), ask = all.coins.ask && !!v.chain;
  bar.hidden = all.learn.bar === null;
  if (!bar.hidden) bar.value = all.learn.bar;
  document.querySelector(".address").hidden = !ask;
  put("address", v.coldkey ?? "");
  $("copy-address").classList.toggle("main", ask);
  if (v.chain) put("coins-now", `${w.coinsNow} ${w.coinsWait(v.chain.at, v.coins > 0)}`);
  const named = v.locks.length || v.last;                                // a file that has been handed in keeps its name
  $("called").hidden = named || !v.coldkey;
  put("called-name", w.called(v.name));
  $("tell").hidden = !v.locks.some(l => l.sent);
  $("backup-now").hidden = !named || localStorage.getItem("last-ping-key-kept") === v.hotkey;
}

function yours(v) {
  $("yours").hidden = !v.coldkey;
  if (!v.coldkey) return;
  const rows = [[w.address, v.coldkey], [w.hotkey, v.hotkey], [w.coinsLeft, v.coins === null ? "…" : v.coins.toLocaleString("en-US", { maximumFractionDigits: 4 })]], id = JSON.stringify(rows);
  if (drawn.facts !== id) { drawn.facts = id; $("facts").replaceChildren(...rows.flatMap(([k, x]) => [node("dt", {}, k), node("dd", {}, x)])); }
  if (drawn.name !== v.name) { drawn.name = v.name; if (document.activeElement !== $("name")) $("name").value = v.name; }
}

$("naming").onsubmit = async e => {
  e.preventDefault();
  const kept = await miner.rename($("name").value);
  if (kept) $("name").value = miner.view.name;
  $("name-note").textContent = kept ? w.nameKept(!miner.view.locks.length && !miner.view.last) : w.nameBad;
};
$("rename").onclick = () => { $("name").focus(); $("name").select(); };

// --- a file of one's own ---------------------------------------------------------------------------------------------------

const APART = 0.05;                                                        // a mark in the notes that lies so far from the live nights does not count
let chosen;                                                                // stays in the picker when the next choice is called off
$("own-file").onclick = () => { chosen = new DataTransfer(); for (const f of $("own-file").files) chosen.items.add(f); $("own-file").value = ""; };            // so the same file can be chosen again
$("own-file").oncancel = () => { if (chosen) $("own-file").files = chosen.files; };

$("own-file").onchange = async () => {
  const [file] = $("own-file").files, say = (...parts) => { $("own-text").textContent = parts.filter(Boolean).join(" "); };
  $("own-give").hidden = true;
  if (!file) return say();
  $("own-file").disabled = true;
  say(w.ownBusy(0));
  try {
    const body = await file.arrayBuffer(), { examine } = await import("./own.js"), { DOOR } = await import("./work.js"), { RECORD } = await import("../data.js");
    const r = await examine(body, { lessons: new URL(lessons, location.href).href, record: RECORD }, p => say(w.ownBusy(p))), claim = !r.fair && r.practice !== null && !(r.live && Math.abs(r.practice - r.ahead) > APART), mark = claim ? r.practice : r.ahead, sound = r.fair || r.live || claim, plan = await miner.give(body, mark);
    const refused = plan => plan.weak || r.live && r.ahead > -DOOR ? w.ownWeak : plan.do === "race" ? w.ownRace(miner.view.last?.ahead ?? mark) : plan.do === "keep" ? w.ownKeep(plan.ahead) : undefined;
    say(r.live ? w.ownLive(r.ahead, r.nights, r.until) : claim ? w.ownClaim(mark, r.until) : w.ownMark(mark, r.nights), r.live && r.practice !== null && w.ownNote(r.practice, claim), !r.live && !claim && (r.fair ? !r.until && w.ownTrust(r.last) : w.ownEasy(r.until, r.last)), r.pace > 8 && w.ownSlow(r.pace),
      sound && (refused(plan) ?? (plan.do === "wait" ? w.ownWait(plan.until) : w.ownGood)));
    $("own-give").hidden = !sound || Boolean(refused(plan));
    $("own-give").onclick = async () => {
      $("own-give").hidden = true;
      navigator.storage?.persist?.();                                    // as for the button: the key must not get lost
      try { say(refused(await miner.give(body, mark, true)) ?? w.ownGiven); } catch (e) { say(e.message); }
    };
  } catch (e) { say(e.wrong ? w.ownBad(e.message) : w.ownFailed(e.message)); }
  $("own-file").disabled = false;
};

// --- a word to everybody --------------------------------------------------------------------------------------------------------

const left = () => room($("say-text").value);
$("say-text").oninput = () => { $("say-note").textContent = $("say-text").value ? w.sayRoom(left()) : ""; $("say-send").disabled = !$("say-text").value.trim() || left() < 0; };
$("say-form").onsubmit = async e => {
  e.preventDefault();
  const note = $("say-note"), box = $("say-box");
  box.disabled = true;
  note.textContent = w.sayBusy;
  try {
    const block = await miner.say($("say-text").value);
    $("say-text").value = "";
    note.replaceChildren(w.sayDone(block), " ", node("a", { href: "feedback" }, w.sayRead));
  } catch (e) { note.textContent = e.message; }
  box.disabled = false;
  $("say-send").disabled = !$("say-text").value.trim();
};

// --- the files, as the public record sees them ----------------------------------------------------------------------------

function files(v) {
  const mine = v.locks.filter(l => l.block), known = new Set(mine.map(l => l.block)), rows = [...mine.map(l => ({ at: l.at, ahead: l.ahead, block: l.block, entry: v.listed.find(e => e.block === l.block) })),
    ...v.listed.filter(e => !known.has(e.block)).map(e => ({ at: e.locked_at * 1000, block: e.block, entry: e }))].sort((a, b) => b.at - a.at), id = JSON.stringify([rows, Math.floor(Date.now() / DAY)]);
  $("files").hidden = !rows.length;
  if (drawn.files === id) return;
  drawn.files = id;
  $("files-body").replaceChildren(...rows.map(r => node("tr", {}, node("th", { scope: "row" }, new Date(r.at).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }),
    ...r.block ? [node("small", {}, node("a", { href: `https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/${r.block}`, target: "_blank", rel: "noopener" }, w.see))] : []),
    node("td", {}, r.ahead === undefined ? "" : less(r.ahead)), node("td", {}, fate(r.entry, r.at)))));
}

// --- what the networks see ----------------------------------------------------------------------------------------------------

async function look(base) {
  const { openSea } = await import("./sea.js");
  fetch(`${base}index.json`).then(r => r.json()).then(r => { newest = r.id; soon(); }, () => {});
  sea = await openSea($("chart"), base, a => { areas = a; soon(); });
  $("hours").replaceChildren(...HOURS.map((h, i) => node("button", { type: "button", onclick: () => { choose($("hours"), i); sea.hour(i); } }, w.hours(h))));
  choose($("hours"), 1);
  $("another").onclick = () => sea.another();
  $("another").hidden = false;
  draw();
}

function area(v) {
  if (!areas) return;
  const { yours, free, code, heard, hours } = areas;
  put("chart-area", yours ? w.chartYou(yours, free) : [w.chartNone(free), ...v.rest ? [] : [w.chartSoon]].join(" "));         // a computer that rests draws nothing
  put("chart-text", [w.chart(code, heard, hours), ...yours ? [w.chartNew] : []].join(" "));
}

async function strip(v) {
  const id = JSON.stringify([v.nets.length, v.team?.members, Object.values(v.glimpses).map(g => [g.id, g.done]), innerWidth, !!sea]);
  if (drawn.strip === id) return;
  drawn.strip = id;
  (await import("./strip.js")).strip($("nets"), v, { ...w, less });
  // On the chart stands the best team so far. Before there is one, all networks that are learning.
  const now = v.team?.last ?? Object.values(v.glimpses).map(g => g.last);
  if (sea && now.length && now !== answers) sea.learned(answers = now);
}
addEventListener("resize", soon);

// --- things to take along --------------------------------------------------------------------------------------------------------

const here = () => new URL(location.pathname, location.href).href;
function copyButton(id, what) {
  const button = $(id), name = button.textContent;
  button.onclick = async () => {
    await navigator.clipboard.writeText(what()).catch(() => prompt("", what()));
    button.textContent = w.copied;
    setTimeout(() => { button.textContent = name; }, 2500);
  };
}
copyButton("copy-address", () => miner.view.coldkey);
const link = () => `${here()}#key=${miner.secret()}&name=${miner.view.name}&learn=${miner.view.chosen}`;
copyButton("copy-link", link);
copyButton("copy-console", () => `curl -fsSL ${new URL("mine.sh", here())} | sh -s -- ${miner.secret()} --name ${miner.view.name} --learn ${miner.view.chosen}`);
$("backup").onclick = $("backup-now").onclick = saveKey;
function saveKey() {
  const { coldkey, hotkey } = miner.view, words = miner.words();
  const text = `Last Ping miner\n\nLink with the key:  ${link()}\nAddress (coldkey):  ${coldkey}\nMiner key (hotkey): ${hotkey}\n\nWords of the coldkey: ${words.coldkey}\nWords of the hotkey:  ${words.hotkey}\n\nWhoever has this file has this miner.\n`;
  node("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: `last-ping-${miner.view.name}.txt` }).click();
  localStorage.setItem("last-ping-key-kept", hotkey);
  soon();
}

// --- the beginning -------------------------------------------------------------------------------------------------------------------

const [key, called, learn] = ["key", "name", "learn"].map(k => new URLSearchParams(location.hash.slice(1)).get(k));
if (location.hash) history.replaceState(null, "", location.pathname + location.search);          // the key does not stay in the address

old = !(navigator.locks && [].with && globalThis.indexedDB && globalThis.DecompressionStream && globalThis.WebAssembly?.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11])));
if (old) draw(); else await open().catch(e => { story = /module/i.test(e.message) ? w.broken : e; draw(); });
