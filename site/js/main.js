import { RECORD, FOREIGN, HOURS, Source } from "./data.js";
import { SeaChart, loadLand, coastline, onLand, clock } from "./seachart.js";
import { WorldChart } from "./world.js";
import { field, atSea, best, swept, between, middle, density, answered, extent, km2 } from "./area.js";
import { cutAtDateLine, km, moveKm, place } from "./geo.js";
import { parseTrack, toCase, toInputs, TrackProblem } from "./track.js";
import { ask } from "./model.js";
import { compare, cuts } from "./trial.js";
import { champions, voters } from "./champions.js";
import { chainAsker, NODES } from "./chain.js";
import { cheat } from "./cheat.js";
import { checker } from "./check.js";
import { cell, node } from "./dom.js";
import { date, dist, farOff, FEW, fewProve, foundSilent, hid, newest, noMap, soFar, spelled, tried, trouble, waiting } from "./words.js";

const $ = id => document.getElementById(id);
const number = n => n.toLocaleString("en-US");
const FASTEST = 260;                              // km a day, nothing drifts faster
const small = matchMedia("(max-width: 900px)");      // as in style.css: everything stands in one column
const median = a => { const s = a.filter(v => v !== null).sort((x, y) => x - y); return s.length ? s[s.length >> 1] : null; };

function choice(box, options, value, change) {
  box.replaceChildren(...options.map(([v, text]) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = text; b.setAttribute("aria-pressed", v === value);
    b.onclick = () => { for (const o of box.children) o.setAttribute("aria-pressed", o === b); change(v); };
    return b;
  }));
}

// how much sea to show, decided only by the past, so that the frame gives nothing away
function reachOf(track, days) {
  const at = h => track.find(p => p[0] === -h) ?? track.at(-1);
  const day = Math.hypot(at(24)[1], at(24)[2]), past = Math.max(...track.filter(p => p[0] >= -72).map(p => Math.hypot(p[1], p[2])));
  return Math.max(18, 1.6 * day * days, Math.min(past * 1.08, 2.4 * day * Math.max(days, 1.6)));
}

// A link to one part of the page. The parts above it fill later and push it down, so the page stays with it until the reader moves.
if (location.hash.length > 1) {
  const go = () => $(location.hash.slice(1))?.scrollIntoView({ behavior: "instant" }), grown = new ResizeObserver(go), stop = () => grown.disconnect();
  grown.observe(document.querySelector("main"));
  for (const type of ["wheel", "touchstart", "pointerdown", "keydown"]) addEventListener(type, stop, { once: true, passive: true });
  setTimeout(stop, 15000);
}

$("foreign").hidden = !FOREIGN;
$("foreign").textContent = `This page now shows the record at ${RECORD}. What it says is the word of whoever publishes it there, not ours.`;

const [live, rehearsal, land50, land110] = await Promise.all([
  Source.open(RECORD), Source.open(RECORD + "rehearsal/"), loadLand("data/land-50m.json"), fetch("data/land-110m.json").then(r => r.json())]);
const sources = [live, rehearsal].filter(Boolean);
if (!sources.length) $("hero-text").textContent = "The public record cannot be reached right now. Please try again in a minute.";
else { hero(); tonight(); silent(); champions($("lines"), live, rehearsal); voters($("voters"), live); cheat($("cheat"), $("to-cheat"), rehearsal); story(); foot(); }
if (sources.length) $("so-far").textContent = live ? soFar(live.index) : "The live record cannot be reached right now. What you see here is our rehearsal on past nights.";

// --- the question ------------------------------------------------------------------------

async function hero() {
  const from = sources.find(s => s.nights(n => n.known[2] !== null).length), row = from?.nights(n => n.known[2] !== null).at(-1);
  if (!row) { $("hero-text").textContent = "The first night is not finished yet. Three days after its midnight you can guess here where a real buoy went."; return; }
  const night = await from.night(row.night);
  const chart = new SeaChart($("hero-chart"), { land: land50, focus: (W, H) => W > 900 ? [0.64, 0.5] : [0.5, 0.5], onTap: tap,          // the title and the menu lie on the chart
    left: () => document.querySelector(".hero .title").getBoundingClientRect().right + 21,
    top: () => small.matches ? 0 : document.querySelector(".hero nav").getBoundingClientRect().bottom - document.querySelector(".hero").getBoundingClientRect().top + 24 });
  const see = () => small.matches && $("hero-text").scrollIntoView({ block: "nearest" });           // on a phone the words stand above the chart, and the buttons below it
  let i, h = 0, guess = null, open = false, track, tries = [];
  const good = [...Array(night.count).keys()].filter(k => HOURS.every((_, j) => night.truthAt(k, j)));
  const far = k => Math.hypot(...night.truthAt(k, 0)), usual = [night.swept[0], good.map(far)].map(a => median(a));
  const odd = k => Math.abs(Math.log((night.swept[0][k] + 1) / (usual[0] + 1))) + Math.abs(Math.log((far(k) + 1) / (usual[1] + 1)));
  const typical = good.reduce((a, k) => odd(k) < odd(a) ? k : a);        // the first buoy is neither our best map nor our worst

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
    if (open) reach = Math.max(reach, 1.25 * Math.hypot(...truth), extent(map));
    chart.show({ lat: night.lat[i], lon: night.lon[i], time: start, track, reach, wind, guess, ping,
      map: open ? map : null, truth: open ? truth : null, label: `Track of buoy ${night.code[i]} before its last ping` });
    const when = `${clock(start)} UTC on ${date(new Date(start * 1000).toISOString().slice(0, 10))}`;
    const text = $("hero-text");
    if (!open) text.textContent = `A buoy sent its last ping here at ${when}. Click or tap the chart where you think it was ${HOURS[h]} hours later.`;
    else {
      const f = field(map), area = swept(f, map, ...truth), hit = density(map, ...truth) >= f.levels.at(-1);
      const you = guess ? `You were ${dist(km(guess, truth))} km off. ` : "";
      text.textContent = `${you}The model's best single guess was ${dist(km(middle(map), truth))} km off. Searching the darkest blue first, you would have found it after ${km2(area)} km².`
        + ` The model was 90% sure that it was inside the outer ring, and ${hit ? "it was" : "this time it was not"}. The buoy never really went silent, that is how we know.`;
    }
    $("hero-show").hidden = open;
    $("hero-next").classList.toggle("main", open);
    const mean = k => tries.reduce((s, t) => s + t[k], 0) / tries.length;                  // of two or three tries none is typical
    $("hero-score").textContent = (tries.length > 1 ? `After ${tries.length} tries you were ${dist(mean(0))} km off on average, the model ${dist(mean(1))} km.`
      : from.index.replay ? "A real buoy from our test on past nights. The model had learned only from nights before 22 November. " : "")
      + (i === typical && tries.length < 2 ? "This one is a typical case, the next ones are picked at random." : "");
  }

  choice($("hero-hours"), HOURS.map((v, j) => [j, `${v} hours`]), 0, v => { h = v; guess = null; open = false; draw(); see(); });
  $("hero-show").onclick = () => { open = true; draw(); see(); };
  $("hero-next").onclick = async () => { await pick(good[Math.floor(Math.random() * good.length)]); see(); };
  await pick(typical);
}

// --- night by night --------------------------------------------------------------------------

async function tonight() {
  const seen = new Set(), first = n => !seen.has(n.night) && seen.add(n.night);           // a live night goes before its rehearsal
  const nights = sources.flatMap(s => s.nights().map(n => ({ ...n, source: s }))).filter(first).sort((a, b) => a.night < b.night ? 1 : -1);
  const world = new WorldChart($("world"), land110, choose);
  const chart = new SeaChart($("one-chart"), { land: land50 });
  let row, night, h = 0, chosen = null;

  const buttons = nights.slice(0, 14).map(n => {
    const b = document.createElement("button"), state = n.known.every(k => k !== null) ? "finished" : n.known[0] !== null ? "first results" : "answers locked";
    b.type = "button"; b.innerHTML = `<b></b><span></span>`;
    b.firstChild.textContent = date(n.night, { month: "short" }); b.lastChild.textContent = n.source.index.replay ? "rehearsal" : state;
    b.onclick = () => open(n);
    return b;
  });
  $("nights").replaceChildren(...buttons);

  async function open(n) {
    row = n;
    buttons.forEach((b, k) => b.setAttribute("aria-pressed", nights[k] === n));
    $("tonight").setAttribute("aria-busy", true);
    let its;
    try { its = await n.source.night(n.night); } catch {
      if (row === n) $("tonight-text").textContent = `The night of ${date(n.night)} could not be loaded. Press it once more to try again.`;
      return;
    }
    if (row !== n) return;                                  // another night was pressed in the meantime
    night = its; chosen = null;
    $("tonight").setAttribute("aria-busy", false);
    h = Math.max(0, n.known.filter(k => k !== null).length - 1);
    if (n.known.every(k => k !== null)) h = 0;
    draw();
    choose(null);
  }

  // What the sea has said about the night on the map: how many were found again, how far off the middle was, how many percent were inside the area.
  function result() {
    const seen = night.truth[h].filter(Boolean).length, inside = night.swept[h].filter((v, k) => v !== null && v <= night.area90[h][k]).length;
    const miss = median(night.truth[h].map((t, k) => t && answered(night.map(k, h)) ? km(t, middle(night.map(k, h))) : null));
    return { night: row.night, hours: HOURS[h], seen, asked: night.count, miss, inside: Math.round(100 * inside / seen) };
  }

  function draw() {
    world.show(night, h);
    const known = night.truth[h], text = $("tonight-text");
    if (row.known[0] === null) text.textContent = waiting(row, night.count, row.source.index.updated_at);
    else {
      const { seen, miss, inside } = result();
      text.textContent = `${row.source.index.replay ? "A rehearsal night: the files had never seen it. " : ""}${HOURS[h]} hours after the last pings of ${date(row.night)}, ${number(seen)} of ${number(night.count)} buoys were found again. `
        + `The best file, “${row.source.name(row.shown)}”, typically missed them by ${dist(miss)} km. ${inside}% of them were inside the area that it had given a 90% chance.`;
    }
    const legend = $("world-legend");
    legend.innerHTML = known
      ? `<span class="key in">inside the 90% area</span><span class="key out">outside</span><span class="key lost">not heard again</span>`
      : `<span class="key wait">map drawn and locked, answer not known yet</span>`;
    const box = document.createElement("div");
    box.className = "choice"; legend.append("Click or tap a circle to see its search area.", box);
    const can = HOURS.map((v, j) => [j, `${v} h`]).filter(([j]) => row.known[j] !== null);
    if (can.length) choice(box, can, h, v => { h = v; draw(); if (chosen !== null) choose(chosen); });
  }

  async function choose(k) {
    if (!night || row.night !== night.night) return;        // the next night is on its way
    const its = night, mine = chosen = Math.max(0, k ?? night.swept[h]?.findIndex(v => v !== null) ?? 0);
    const track = await night.track(mine);
    if (its !== night || mine !== chosen) return;
    world.mark(chosen);
    const map = night.map(chosen, h), truth = night.truthAt(chosen, h), [lat, lon] = [night.lat[chosen], night.lon[chosen]];
    const far = Math.max(reachOf(track, HOURS[h] / 24), truth ? 1.2 * Math.hypot(...truth) : 0, answered(map) ? extent(map) : 0);
    chart.show({ lat, lon, time: night.start[chosen], track, map, truth, reach: far, label: `Buoy ${night.code[chosen]}, search area after ${HOURS[h]} hours` });
    $("one-text").textContent = `Buoy ${night.code[chosen]}, last ping at ${place(lat, lon)}. The file ${truth ? "was" : "is"} 90% sure that ${HOURS[h]} hours later the buoy ${truth ? "would be" : "is"} inside the outer ring, an area of ${km2(night.area90[h][chosen])} km².`
      + (truth ? ` It was ${dist(km(truth, middle(map)))} km from the middle of the map.` : row.known[h] === null ? " Where it really is, nobody knows yet." : " It was not heard again.");
  }

  const told = nights.find(n => n.source === live && n.known[0] !== null);                // the newest live night of which something is known
  if (nights.length) await open(told ?? nights[0]);
  if (told && row === told && night) $("newest").textContent = newest(result());
}

// --- the tool ----------------------------------------------------------------------------------

const when = t => `${date(new Date(t * 1000).toISOString().slice(0, 10))} at ${clock(t)} UTC`;

async function silent() {
  const drop = $("drop"), say = (text, bad = false) => { $("tool-text").textContent = text; $("tool-text").classList.toggle("bad", bad); };
  const from = sources.find(s => s.nights(n => n.world).length);
  const ours = from?.index.line.filter(e => e.base).at(-1), leader = from?.entry(from.index.best) ?? ours;
  const empty = $("tool-chart").firstElementChild, called = file => `“${from.name(file.key)}”`;
  const look = () => small.matches ? $("tool-text").scrollIntoView({ block: "start" }) : $("tool-chart").scrollIntoView({ block: "nearest" });           // on a phone the words stand above the chart and the numbers below it
  if (leader) $("best-file").href = `${from.base}files/${leader.sha256}.onnx`;
  let chart, answer, c, ground, turn = 0;                    // `turn` counts what was asked for: only the newest wish is shown

  $("file").onchange = e => {
    const [file] = e.target.files;
    if (file) read(file);
    e.target.value = "";                          // so that the same file can be chosen again
  };
  for (const type of ["dragover", "dragleave", "drop"]) drop.addEventListener(type, e => {
    e.preventDefault();
    drop.classList.toggle("over", type === "dragover");
    if (type === "drop" && e.dataTransfer.files[0]) read(e.dataTransfer.files[0]);
  });
  const read = async file => run(() => file.text(), file.name);
  let pasted = "";
  const paste = () => { if ($("paste").value.trim() && $("paste").value !== pasted) run(() => pasted = $("paste").value, "your lines"); };
  $("paste").oninput = e => e.inputType === "insertFromPaste" && paste();
  $("paste").onchange = paste;                    // somebody has typed them in
  gone();
  loose();
  $("example").onclick = () => run(async () => {
    const night = await from.night(from.nights(n => n.world).at(-1).night), i = Math.floor(Math.random() * night.count);
    const track = await night.track(i), lines = track.map(([h, e, n]) => {
      const [lat, lon] = moveKm(night.lat[i], night.lon[i], e, n);
      return `${new Date((night.start[i] + h * 3600) * 1000).toISOString().slice(0, 19)}Z,${lat.toFixed(5)},${lon.toFixed(5)}`;
    });
    return ["time,latitude,longitude", ...lines.reverse()].join("\n");
  }, "a real buoy");

  async function run(text, name) {
    const mine = ++turn;
    try {
      if (!from) throw new TrackProblem("No wind and current maps have been published yet.");
      say(`Reading ${name}…`);
      pressed(null);
      $("tool-out").hidden = $("watch").hidden = $("tested").hidden = true;         // the numbers and the chart of the question before are no answer to this one
      $("tool-chart").replaceChildren(empty);
      look();
      const lines = await text();
      if (mine !== turn) return;
      const points = parseTrack(lines), asked = toCase(points);
      const nights = from.nights(n => n.world).map(n => [n.night, Date.parse(n.night + "T00:00:00Z") / 1000]).reverse();
      const [last] = nights, first = nights.at(-1);
      if (asked.time > Date.now() / 1000 + 3600) throw new TrackProblem("This track ends in the future. Please check the dates, and that the times are in UTC.");
      if (asked.time > last[1] + 36 * 3600) throw new TrackProblem(`The newest wind and current maps are from ${date(last[0])}, and this track ends later. Try again after 07:00 UTC, when the next maps are in.`);
      if (asked.time < first[1] - 24 * 3600) throw new TrackProblem(`This track is too old. The oldest wind and current maps that we keep are from ${date(first[0])}. For older tracks there is a script: docs/your-trackers.md in our repository.`);
      const own = nights.find(n => n[1] <= asked.time) ?? first;
      const wanted = [...new Set([nights.find(n => n[1] <= asked.time + 72 * 3600) ?? last, own].map(n => n[0]))];
      say("Fetching the winds and currents…");
      const worlds = await Promise.all(wanted.map(n => from.world(n)));
      if (mine !== turn) return;
      const inputs = toInputs(asked, worlds), ahead = [21, 22, 23, 24].map(k => inputs.wind[0].slice(k * 2, k * 2 + 2));
      asked.wind = [0, 1].map(j => ahead.reduce((a, w) => a + w[j], 0) / ahead.length);
      say("Starting the model. The first time this takes a few seconds…");
      const rare = asked.every > 3, file = rare ? ours : leader;        // the exam is about trackers that report every hour
      const got = await ask(from, file.sha256, inputs);
      if (mine !== turn) return;
      if (got.maps.some((m, k) => !(Math.hypot(...middle(m)) < FASTEST * HOURS[k] / 24)))
        throw new TrackProblem("The model has no believable answer for this track.");
      c = asked; answer = got;
      if (coast(50)) throw new TrackProblem("By our coastline this last position lies more than 50 km from the sea. Are latitude and longitude in the right order?");
      const since = (Date.now() / 1000 - c.time) / 3600;
      $("elapsed").value = Math.max(1, Math.min(72, Math.round(since)));
      $("tool-out").hidden = false;
      say(`${file.status === "champion" ? `The champion, ${called(file)},` : `Our public file ${called(file)}`} answered in ${Math.max(1, Math.round(answer.ms))} ms on your device. It is exactly the published file.`
        + (rare ? ` This tracker reports ${c.every < 20 ? `about every ${Math.round(c.every)} hours` : "about once a day"}, so the area is usually larger than for one that reports every hour.` : "")
        + (file !== leader ? ` The champion is examined on hourly trackers only, so ${called(file)} was used, which also learned from tracks like this one.` : "")
        + (since > 72 ? " The last ping is more than three days old, which is as far as the model looks." : "")
        + (c.ashore ? " By our simplified coastline the last ping lies on land, but that line is coarse." : ""));
      draw();
      offer(cuts(points, nights), file);
      look();
    } catch (e) {
      if (mine !== turn) return;
      $("tool-out").hidden = true;
      if (!(e instanceof TrackProblem)) console.error(e);
      say(e instanceof TrackProblem ? e.message : `The model could not run here: ${trouble(e)}`, true);
    }
  }

  // How good would the map have been for this very thing? The end of its track is hidden, and the same file draws the map from the rest.
  function offer(parts, file) {
    const button = $("test"), now = { c, answer, hour: $("elapsed").value, said: $("tool-text").textContent };
    const show = (what, hour, said) => { ({ c, answer } = what); coast(); $("elapsed").value = hour; say(said); draw(); look(); };
    const ready = () => { $("tested").hidden = true; button.textContent = "Test it: hide the last day of this track"; button.onclick = test; };
    button.hidden = !parts.length;
    ready();

    async function test() {
      const mine = ++turn;
      say("Fetching the winds and currents of those days, about 4 MB each…");
      look();
      try {
        const worlds = await Promise.all(parts.map(part => from.world(part.night))), answers = [];
        for (const [k, part] of parts.entries()) answers.push(await ask(from, file.sha256, toInputs(part.known, [worlds[k]])));
        if (mine !== turn) return;
        const rows = parts.map((part, k) => compare(part, answers[k].maps));
        $("tested-rows").replaceChildren(...asRows(tried(rows)));
        $("tested").hidden = false;
        button.textContent = "Back to the map from the whole track";
        button.onclick = () => { turn++; ready(); show(now, now.hour, now.said); };
        show({ c: parts[0].known, answer: answers[0] }, Math.round(rows[0].hours), hid(rows[0]));
      } catch (e) {
        if (mine === turn) say(`The test could not run here: ${trouble(e)}`, true);
      }
    }
  }

  function asRows(off) {
    return off.map(({ name, more, far, best, inside }) => node("tr", {}, node("th", { scope: "row" }, name, ...more ? [node("small", {}, more)] : []),
      ...far.map((v, i) => cell(["Last place", "Old speed", "Our map"][i], i === best ? node("b", {}, v) : v)), cell("Inside our 90% area", inside)));
  }

  function pressed(button) { for (const o of document.querySelectorAll("#gone-list button, #loose-list button")) o.setAttribute("aria-pressed", o === button); }
  function choice(title, text, go) {
    const button = document.createElement("button");
    button.type = "button"; button.innerHTML = "<b></b><span></span>"; button.setAttribute("aria-pressed", false);
    button.firstChild.textContent = title; button.lastChild.textContent = text;
    button.onclick = () => { pressed(button); go(); };
    return button;
  }

  // Anchored buoys that broke loose and still report: src/lastping/adrift.py draws one map a night for each of them that moves, and compares it later with where the buoy was.
  async function loose() {
    const s = sources.find(v => v.index.adrift?.now.length);
    if (!s) return;
    const { now, marks, since } = s.index.adrift, one = now.length === 1, heard = now.filter(b => b.why !== "silent").length;
    const drawn = now.filter(b => b.i !== null).sort((a, b) => (b.since ?? "").localeCompare(a.since ?? ""));           // the latest loss first
    $("loose-text").textContent = `${now.length} anchored ${one ? "buoy" : "buoys"} of the US National Data Buoy Center tore loose and ${one ? "is" : "are"} adrift today. ${heard === now.length ? "They still report" : `${heard} of them still report${heard === 1 ? "s" : ""}`}, so that somebody can go and get them. But a ship needs a day or two, and by then they are somewhere else. Every night the best public file draws where.`;
    $("loose-list").replaceChildren(...drawn.map(b => choice(`Buoy ${b.code}`, `${number(b.far)} km from its anchor${loosened(b)}`, () => adrift(s, b))));
    $("loose").hidden = !drawn.length;
    if (drawn.length) { pressed($("loose-list").firstChild); adrift(s, drawn[0], false); }                                // so that the chart shows a real case at once
    const upTo = async b => Math.max(...(await s.adrift(b.night)).map(r => r.last));                                      // what the maps of that night knew. Its built_at moves when the night is written again, the maps stay
    const none = await Promise.all(now.filter(b => b.i === null).map(async b => noMap(b, ...b.why ? [] : [await s.places(b.code), await upTo(b)])));
    $("loose-text").append(none.map(v => " " + v).join(""));
    const drew = n => s.adrift(n.night).catch(e => { if (!/^404/.test(e.message)) throw e; return []; });                 // the list could not be read that night, so nothing was drawn
    const nights = marks[24].n < FEW ? s.nights(n => n.night >= since) : [], rows = await Promise.all(nights.map(drew)), counted = new Set();
    const first = ({ code, last }) => !counted.has(code + last) && counted.add(code + last);                              // a report of which two nights drew a map counts once, as in src/lastping/adrift.py
    const off = farOff(marks[24], rows.flatMap((r, k) => r.filter(v => v.later?.[24] && first(v)).map(v => ({ code: v.code, night: nights[k].night, ...v.later[24] }))));
    $("loose-off").replaceChildren(...asRows(off));
    $("loose-few").textContent = fewProve(marks[24].n);
  }

  function loosened(b) { return b.since ? `, adrift since ${date(b.since, +b.since.slice(0, 4) === new Date().getUTCFullYear() ? {} : { year: "numeric" })}` : ""; }

  async function adrift(source, b, asked = true) {
    const mine = ++turn, row = (await source.adrift(b.night))[b.i];
    if (mine !== turn) return;
    const later = Object.values(row.later ?? {}).filter(Boolean), last = later.at(-1);
    say(`Buoy ${row.code}${b.name.startsWith("Adrift") ? "" : ` was anchored ${spelled(b.name)}. It`} is ${number(b.far)} km from its anchor now${loosened(b)}. The map starts at its report of ${when(row.last)} and was drawn by the file “${source.name(row.file)}” before anyone knew the rest. `
      + (last ? `${Math.round(last.after)} hours later the buoy was ${dist(last.miss)} km from the middle of the map, ${last.inside ? "inside" : "outside"} the 90% area.` : "One day after that report the buoy itself shows how good the map was."));
    show(row, later, last ? last.after : 24);
    $("watch").hidden = !source.index.adrift.watch;
    $("watch-map").href = `${source.base}watch/${row.code}.geojson`;
    $("watch-feed").href = `${source.base}watch/feed.xml`;
    if (asked) look();
  }

  // Buoys of the public list that really stopped: src/lastping/watch.py finds them every night, and compares its own maps with where they were when they are back.
  function gone() {
    const rows = sources.flatMap(s => [...(s.index.silent?.now ?? []).map(b => ({ ...b, source: s })), ...(s.index.silent?.back ?? []).slice().reverse().map(b => ({ ...b, source: s }))]);
    if (!rows.length) return;
    $("gone-text").textContent = "In the nightly exam the buoys never really stop. These did. Every night the public list is searched for buoys that have sent nothing for a whole day, and the best public file maps them. "
      + sources.filter(s => s.index.silent?.asked).map(s => foundSilent(s.index.silent, s.index.replay)).join(" ") + " A buoy can also fall silent because it was picked up, sank or washed ashore. Then there is nothing to find.";
    $("gone-list").replaceChildren(...rows.slice(0, 24).map(b => choice(`Buoy ${b.code}`,
      b.after ? `heard again after ${Math.round(b.after)} h, ${b.inside ? "inside" : "outside"} our 90% area` : `silent for ${Math.round((Date.now() / 1000 - b.last) / 3600)} h`, () => real(b))));
    $("gone").hidden = false;
  }

  async function real(b) {
    const mine = ++turn, row = (await b.source.silent(b.night))[b.i], back = row.heard, since = (Date.now() / 1000 - row.last) / 3600;
    if (mine !== turn) return;
    say(`Buoy ${row.code} sent its last ping on ${when(row.last)} and then nothing for more than a day. The map is from the file “${b.source.name(row.file)}”, ${b.source.index.replay ? "made later in our rehearsal, but only from what was known at that moment" : "drawn before anyone knew where it was"}. `
      + (back ? `It was heard again ${Math.round(back.after)} hours later, ${dist(back.miss)} km from the middle of the map of that hour, ${back.inside ? "inside" : "outside"} the 90% area.`
        : since > 72 ? "It has not been heard again." : "Where it is now, nobody knows yet."));
    show(row, back ? [back] : [], back ? back.after : since);
    $("watch").hidden = true;
    look();
  }

  // A map that the nightly job has drawn: no model runs here.
  function show(row, seen, hour) {
    const hours = Array.from({ length: 121 }, () => [0, 0]), ok = Array(121).fill(0);
    for (const [h, e, n] of row.track) { hours[-h] = [e, n]; ok[-h] = 1; }
    c = { time: row.last, lat: row.lat, lon: row.lon, track: hours, ok, seen };
    answer = { maps: row.maps };
    coast();
    $("elapsed").value = Math.max(1, Math.min(72, Math.round(hour)));
    $("tool-out").hidden = false;
    $("test").hidden = $("tested").hidden = true;             // the record marks these maps itself
    draw();
  }

  // Is there nothing but land within so many km?
  function coast(within = 0) {
    ground = new Path2D(coastline(land50, c.lat, c.lon));
    [c.ashore] = onLand(ground, { west: -0.05, north: 0.05, cell: 0.1, size: 1 });                                         // the last ping itself
    return within > 0 && onLand(ground, { west: -within, north: within, cell: within / 10, size: 20 }).every(Boolean);
  }

  function draw() {
    const h = +$("elapsed").value, map = between(answer.maps, HOURS, h), all = field(map), f = atSea(all, onLand(ground, all), c.ashore);
    const track = c.track.map((p, k) => [-k, ...p]).filter((_, k) => c.ok[k]), [e, n] = best(f, map), [lat, lon] = moveKm(c.lat, c.lon, e, n);
    chart ??= new SeaChart($("tool-chart"), { land: land50 });
    if (empty.isConnected) $("tool-chart").replaceChildren(chart.svg);
    const reach = Math.max(reachOf(track, 1), extent(answer.maps[2]));
    const likely = [[0, 0], ...HOURS.filter(v => v < h).map((v, k) => middle(answer.maps[k])), [e, n]];
    const truth = c.seen?.find(p => Math.round(p.after) === h)?.xy ?? null, after = `${h} ${h === 1 ? "hour" : "hours"} after the last ping${c.hidden ? " that the file saw" : ""}`;
    chart.show({ lat: c.lat, lon: c.lon, time: c.time, track, map, field: f, reach: truth ? Math.max(reach, 1.2 * Math.hypot(...truth)) : reach, likely, wind: c.wind, truth,
      label: `Search area ${after}` });
    $("elapsed-label").textContent = `${after}, ${clock(c.time + h * 3600)} UTC on ${date(new Date((c.time + h * 3600) * 1000).toISOString().slice(0, 10))}`;
    const water = f.land ? " of water" : "";
    $("facts").innerHTML = "";
    for (const [k, v] of [["Look here first", place(lat, lon)], ["Drifted", `about ${dist(Math.hypot(e, n))} km since the last ping`],
      ["1 in 2 chance", `within ${km2(f.areas[1])} km²${water}`], ["9 in 10 chance", `within ${km2(f.areas[3])} km²${water}`],
      ...f.land && f.dry > 0.5 ? [["Or ashore", `${Math.round(100 * f.dry)}% of the map lies on land`]] : []]) {
      const [a, b] = [document.createElement("dt"), document.createElement("dd")];
      a.textContent = k; b.textContent = v; $("facts").append(a, b);
    }
    $("save").onclick = () => save(f, h);
  }
  $("elapsed").oninput = draw;

  function save(f, h) {
    const make = d3.contours().size([f.size, f.size]);
    const features = f.levels.map((level, k) => ({ type: "Feature", properties: { probability: f.shares[k], hours_after_last_ping: h, water_km2: Math.round(f.areas[k]) },
      geometry: { type: "MultiPolygon", coordinates: make.contour(f.values, level).coordinates.flatMap(poly => cutAtDateLine(poly.map(ring => ring.map(([a, b]) => {
        const [lat, lon] = moveKm(c.lat, c.lon, f.west + a * f.cell, f.north - b * f.cell);
        return [+(c.lon + ((lon - c.lon + 540) % 360 - 180)).toFixed(5), +lat.toFixed(5)];                // runs on over the date line
      })))) } })).reverse();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ type: "FeatureCollection", features })], { type: "application/geo+json" }));
    a.download = `last-ping-${h}h.geojson`;
    a.click();
  }
}

// --- ninety buoys once, more than a thousand every night ----------------------------------------------------

function story() {
  const night = (live ?? rehearsal).nights().at(-1), cases = Number(night.cases) || 0, canvas = $("dots"), per = 46, rows = Math.ceil(cases / per), step = 22;
  canvas.width = per * step; canvas.height = rows * step;
  const g = canvas.getContext("2d");
  for (let k = 0; k < cases; k++) {
    g.beginPath();
    g.arc((k % per + 0.5) * step, (Math.floor(k / per) + 0.5) * step, 6.5, 0, 7);
    g.fillStyle = k < 90 ? "#b3186d" : "#7db1d4";
    g.fill();
  }
  const key = (kind, text) => Object.assign(document.createElement("span"), { className: `key ${kind}`, textContent: text });
  $("dots-text").replaceChildren(key("then", "90 buoys, asked about once in 2021"), key("now", `${number(cases)} buoys, asked about on ${date(night.night)}`));
  canvas.setAttribute("aria-label", `90 dots of ${number(cases)} are coloured`);
}

function foot() {
  const s = live ?? rehearsal, done = s.nights(n => n.known.every(k => k !== null)).at(-1);
  $("updated").textContent = `Record updated ${s.index.updated_at.replace("T", " ").replace(/:\d\dZ/, " UTC")}.` + (live?.index.netuid ? ` Subnet ${live.index.netuid} on the Bittensor ${live.index.network === "test" ? "testnet" : live.index.network}.` : "");
  $("check-night").textContent = (done ?? s.nights().at(-1))?.night ?? "all";
  const finished = n => n.known.every(k => k !== null), from = sources.find(v => v.nights(finished).length), night = from?.nights(finished).at(-1).night;
  $("check-run").hidden = !night;
  if (night) {
    $("check-run").textContent = `Recompute ${date(night)} here`;
    checker($("check-run"), $("check-out"), from, night);
  }
  $("chain-run").hidden = !(live?.index.last_payment && NODES[live.index.network]);
  if (!$("chain-run").hidden) chainAsker($("chain-run"), $("chain-out"), live);
}
