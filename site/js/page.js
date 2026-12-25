// What the pages of the site have in common.
import { answered, extent, middle } from "./area.js";
import { blockNamed } from "./chain.js";
import { FOREIGN, HOURS, RECORD, Source } from "./data.js";
import { km } from "./geo.js";
import { date } from "./words.js";

export const $ = id => document.getElementById(id);
export const number = n => n.toLocaleString("en-US");
export const small = matchMedia("(max-width: 900px)");      // as in style.css: everything stands in one column
const median = a => { const s = a.filter(v => v !== null).sort((x, y) => x - y); return s.length ? s[s.length >> 1] : null; };
export const finished = n => n.known.every(k => k !== null);

// The line at the top of a page: what the reader has to know about everything below it.
const say = text => { $("notice").textContent = text; $("notice").hidden = !text; };
if (FOREIGN) {
  say(`This page now shows the record at ${RECORD}. What it says is the word of whoever publishes it there, not ours.`);
  for (const a of document.querySelectorAll("a[href]")) if (/^(\.\/|\w+(#\w+)?)$/.test(a.getAttribute("href"))) a.search = location.search;           // the other pages go on with the same record
}
for (const type of ["error", "unhandledrejection"]) addEventListener(type, e => {
  if ($("notice").hidden && !/ResizeObserver/.test(e.message)) say("A part of this page could not be loaded. Please load the page again in a minute.");                // browsers call a harmless delay of a ResizeObserver an error
});

// Opens the public record, and says so if it cannot be reached.
export async function openRecord() {
  const [live, rehearsal] = await Promise.all([Source.open(RECORD), Source.open(RECORD + "rehearsal/")]), sources = [live, rehearsal].filter(Boolean), { index } = sources[0] ?? {};
  if (!index) say("The public record cannot be reached right now. Please try again in a minute.");
  else if (!live && !FOREIGN) say("The live record cannot be reached right now. What you see here is our rehearsal on past nights.");
  if (index) $("updated").textContent = `Record updated ${index.updated_at.replace("T", " ").replace(/:\d\dZ/, " UTC")}.` + (live?.index.netuid ? ` Subnet ${live.index.netuid} on the Bittensor ${live.index.network === "test" ? "testnet" : live.index.network}.` : "");
  return { live, rehearsal, sources };
}

// A link to one part of a page. The parts above it fill later and push it down, so the page stays with it until the reader moves.
if (location.hash.length > 1) {
  const go = () => $(location.hash.slice(1))?.scrollIntoView({ behavior: "instant" }), grown = new ResizeObserver(go), stop = () => grown.disconnect();
  grown.observe(document.querySelector("main"));
  for (const type of ["wheel", "touchstart", "pointerdown", "keydown"]) addEventListener(type, stop, { once: true, passive: true });
  setTimeout(stop, 15000);
}

// A row of buttons of which one is pressed.
export function choice(box, options, value, change) {
  box.replaceChildren(...options.map(([v, text]) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = text; b.setAttribute("aria-pressed", v === value);
    b.onclick = () => { for (const o of box.children) o.setAttribute("aria-pressed", o === b); change(v); };
    return b;
  }));
}

// The best file that anybody can download: the leader of the race, or the last of our own free ones.
export function bestFile(sources) {
  const from = sources.find(s => s.nights(n => n.world).length), best = from?.entry(from.index.best) ?? from?.index.line.filter(e => e.base).at(-1);
  if (best) $("best-file").href = `${from.base}files/${best.sha256}.onnx`;
}

// When the answers of a night were sealed. The time is the one of the block, not ours.
export function sealed({ night, on_chain: { at, extrinsic } }, network) {
  const day = at.slice(0, 10);
  return [`${day === night ? "" : `${date(day)}, `}${at.slice(11, 16)} UTC, `, blockNamed(network, +extrinsic.split("-")[0])];
}

// How much sea to show, decided only by the past, so that the frame gives nothing away.
export function reachOf(track, days) {
  const at = h => track.find(p => p[0] === -h) ?? track.at(-1);
  const day = Math.hypot(at(24)[1], at(24)[2]), past = Math.max(...track.filter(p => p[0] >= -72).map(p => Math.hypot(p[1], p[2])));
  return Math.max(18, 1.6 * day * days, Math.min(past * 1.08, 2.4 * day * Math.max(days, 1.6)));
}

// What the sea has said about a night: how many buoys were found again, how far off the middle of the map was, how many percent were inside the area.
export function resultOf(night, h) {
  const seen = night.truth[h].filter(Boolean).length, inside = night.swept[h].filter((v, k) => v !== null && v <= night.area90[h][k]).length;
  const miss = median(night.truth[h].map((t, k) => t && answered(night.map(k, h)) ? km(t, middle(night.map(k, h))) : null));
  return { night: night.night, hours: HOURS[h], seen, asked: night.count, miss, inside: Math.round(100 * inside / seen) };
}

// The buoys of a finished night that were found all three times, the most typical first: neither our best map nor our worst.
export function typical(night) {
  const good = [...Array(night.count).keys()].filter(k => HOURS.every((_, h) => night.truthAt(k, h))), far = k => Math.hypot(...night.truthAt(k, 0));
  const swept = median(night.swept[0]), way = median(good.map(far)), odd = k => Math.abs(Math.log((night.swept[0][k] + 1) / (swept + 1))) + Math.abs(Math.log((far(k) + 1) / (way + 1)));
  return [...good].sort((a, b) => odd(a) - odd(b));
}

// Of the most typical ones, except the first, the one that a small picture shows best: its map fills the frame, and it has left the place of its last ping.
export async function clearest(night) {
  const looks = await Promise.all(typical(night).slice(1).filter(i => night.start[i] % 86400 === 0).slice(0, 40).map(async i => {             // its last ping came right at midnight
    const track = await night.track(i), map = night.map(i, 0), way = Math.hypot(...night.truthAt(i, 0)), wide = extent(map), reach = Math.max(reachOf(track, 1), 1.25 * way, 1.2 * wide);
    return { i, track, map, reach, fills: way > 0.45 * wide ? wide / reach : 0 };
  }));
  return looks.reduce((a, b) => b.fills > a.fills ? b : a);
}
