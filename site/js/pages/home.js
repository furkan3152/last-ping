// The home page: a guess about a real buoy, the four steps of the exam on another one, and how things stand.
import { HOURS } from "../data.js";
import { SeaChart, clock, loadLand } from "../seachart.js";
import { WorldChart } from "../world.js";
import { density, extent, field, km2, middle, swept } from "../area.js";
import { blockNamed } from "../chain.js";
import { km } from "../geo.js";
import { node } from "../dom.js";
import { date, dist, newest, soFar, tie } from "../words.js";
import { $, bestFile, choice, clearest, finished, number, openRecord, reachOf, resultOf, sealed, small, typical } from "../page.js";

// The question comes first, and what it needs is loaded side by side. The map of the world further down waits for it.
const coasts = loadLand("data/land-50m.json"), { live, sources } = await openRecord();
let land50;
const from = sources.find(s => s.nights(finished).length), row = from?.nights(finished).at(-1), last = live?.nights(n => n.on_chain?.ok).at(-1);
bestFile(sources, true);
if (live) $("so-far").textContent = soFar(live.index);
if (last) $("sealed").replaceChildren(`The answers of ${date(last.night)} were sealed on the chain at `, ...sealed(last, live.index.network), ".");
if (row) {
  const coming = from.night(row.night);
  from.tracks(row.night).catch(() => {});                   // whoever needs them asks again
  land50 = await coasts;
  const night = await coming;
  await hero(night);
  await Promise.all([steps(night), world(night)]);
} else $("hero-text").textContent = sources.length ? "The first night is not finished yet. Three days after its midnight you can guess here where a real buoy went." : "";

// --- the question ------------------------------------------------------------------------

async function hero(night) {
  const chart = new SeaChart($("hero-chart"), { land: land50, focus: W => [W > 900 ? ((document.querySelector(".hero .title").getBoundingClientRect().right + 20) / W + 1) / 2 : 0.5, 0.5], onTap: tap,          // the title lies on the chart
    left: () => document.querySelector(".hero .title").getBoundingClientRect().right + 21 });
  const see = () => small.matches && $(open ? "hero-next" : "hero-text").scrollIntoView({ block: "nearest" });           // on a phone the question stands above the chart, and the answer and then the buttons below it
  const good = typical(night), [usual] = good;
  let i, h = 0, guess = null, open = false, track, tries = [];

  async function pick(k) {
    i = k; guess = null; open = false;
    const its = await night.track(k);
    if (i !== k) return;                                    // another buoy was asked for in the meantime
    track = its;
    draw(true);
  }

  function tap(at) {
    if (open) return;
    guess = at; open = true;
    const map = night.map(i, h);
    tries.push([km(at, night.truthAt(i, h)), km(middle(map), night.truthAt(i, h))]);
    draw();
    see();
  }

  function draw(ping = false) {
    if (!track) return;                                     // still on its way, then it is drawn with what was pressed until then
    const map = night.map(i, h), truth = night.truthAt(i, h), start = night.start[i], wind = [0, 0];
    for (let j = 0; j <= h; j++) night.windAt(i, j).forEach((v, c) => { wind[c] += v / (h + 1); });
    let reach = reachOf(track, HOURS[h] / 24);
    if (open) reach = Math.max(reach, 1.25 * Math.hypot(...truth), 1.2 * extent(map));
    chart.show({ lat: night.lat[i], lon: night.lon[i], time: start, track, reach, wind, guess, ping, map: open ? map : null, truth: open ? truth : null,
      label: open ? `Buoy ${night.code[i]}: its track, the search area after ${HOURS[h]} hours, and the place where it really was` : `Track of buoy ${night.code[i]} before its last ping` });
    const when = `${clock(start)} UTC on ${date(new Date(start * 1000).toISOString().slice(0, 10))}`;
    $("hero-text").textContent = tie(`This buoy sent its last ping at ${when}. Click or tap the chart where you think it was ${HOURS[h]} hours later.`);
    $("hero-text").className = open ? "answered" : "";
    if (!open) $("hero-answer").textContent = "";
    else {
      const f = field(map), area = swept(f, map, ...truth), hit = density(map, ...truth) >= f.levels.at(-1);
      const you = guess ? `You were ${dist(km(guess, truth))} km off. ` : "";
      $("hero-answer").textContent = tie(`${you}The model's best single guess was ${dist(km(middle(map), truth))} km off. Searching the darkest blue first, you would have found it after ${km2(area)} km².`
        + ` The model was 90% sure that it was inside the outer ring, and ${hit ? "it was" : "this time it was not"}. The buoy never really went silent, that is how we know.`);
    }
    $("hero-show").hidden = open;
    $("hero-next").hidden = !open;
    const mean = k => tries.reduce((s, t) => s + t[k], 0) / tries.length;                  // of two or three tries none is typical
    $("hero-score").textContent = (tries.length > 1 ? `After ${tries.length} tries you were ${dist(mean(0))} km off on average, the model ${dist(mean(1))} km.`
      : night.source.index.replay ? "A real buoy from our rehearsal on past nights. The model had learned only from nights before 22 November. " : "")
      + (i === usual && tries.length < 2 ? "This one is a typical case, the next ones are picked at random." : "");
  }

  choice($("hero-hours"), HOURS.map((v, j) => [j, `${v} hours`]), 0, v => { h = v; guess = null; open = false; draw(); see(); });
  // The button that was pressed gives its place to the other one, and whoever uses the keyboard goes on from there.
  const next = button => button.focus({ preventScroll: true });
  $("hero-show").onclick = () => { open = true; draw(); see(); next($("hero-next")); };
  $("hero-next").onclick = async () => { const others = good.filter(k => k !== i); await pick(others[Math.floor(Math.random() * others.length)]); see(); next($("hero-show")); };
  await pick(usual);
}

// --- the four steps ------------------------------------------------------------------------

async function steps(night) {
  const { index } = night.source, { i, track, map, reach } = await clearest(night), truth = night.truthAt(i, 0), file = night.source.entry(row.shown), scene = { lat: night.lat[i], lon: night.lon[i], time: night.start[i], track, reach };
  $("step-lock").replaceChildren(...[["The file", `“${night.source.name(file.key)}”`], ["Its fingerprint", node("code", {}, `${file.sha256.slice(0, 20)}…`)], ...index.replay && file.locked_at ? [["Locked on", `${date(new Date(1000 * file.locked_at).toISOString().slice(0, 10))}, in our rehearsal`]] : file.block > 0 ? [["Locked in", blockNamed(index.network, file.block)]] : []]
    .flatMap(([name, what]) => [node("dt", {}, name), node("dd", {}, what)]));
  for (const [id, more, label] of [["step-ask", {}, "The track of a buoy up to its last ping"], ["step-answer", { map }, "The same track, and the search area that the file drew"], ["step-pay", { map, truth }, "The same search area, and the place where the buoy really was"]])
    new SeaChart($(id), { land: land50, bare: true }).show({ ...scene, ...more, label });
  $("steps-text").textContent = tie(`One real question${index.replay ? " from our rehearsal on past nights" : ""}: buoy ${night.code[i]} in the night of ${date(night.night)}, and where it was 24 hours later. Searching the darkest blue first, it was found after ${km2(night.swept[0][i])} km².`
    + (index.replay ? " The rehearsal wrote nothing to the real chain." : file.base ? " The file is one of our free ones. It was published before the start, so it has no lock on the chain." : ""));
}

// --- how things stand ------------------------------------------------------------------------

async function world(night) {
  const known = live?.nights(n => n.known[0] !== null).at(-1), its = known ? await live.night(known.night) : night, h = known ? known.known.filter(k => k !== null).length - 1 : 0;           // the newest night of which the sea has said something
  new WorldChart($("world"), await (await fetch("data/land-110m.json")).json()).show(its, h);
  const result = resultOf(its, h);
  if (known) $("newest").textContent = newest(result);
  $("world-legend").replaceChildren(node("span", {}, `The ${number(its.count)} buoys of ${date(its.night)}, ${HOURS[h]} hours later:`),
    ...[["in", "inside the 90% area"], ["out", "outside"], ["lost", "not heard again"]].map(([kind, text]) => node("span", { className: `key ${kind}` }, text)));
}
