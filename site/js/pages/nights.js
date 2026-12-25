// Night by night: a world map of every question, and the log of all nights.
import { json } from "../bytes.js";
import { CLOSED, HOURS } from "../data.js";
import { SeaChart, loadLand } from "../seachart.js";
import { WorldChart } from "../world.js";
import { answered, extent, km2, middle } from "../area.js";
import { km, place } from "../geo.js";
import { cell, node } from "../dom.js";
import { date, dist, soFar, tie, waiting } from "../words.js";
import { $, choice, finished, number, openRecord, reachOf, resultOf, sealed, small } from "../page.js";

const [{ live, sources }, land50, land110] = await Promise.all([openRecord(), loadLand("data/land-50m.json"), json("data/land-110m.json")]);
if (live) { $("so-far").textContent = soFar(live.index); log(live); }
if (sources.length) tonight();

async function tonight() {
  const seen = new Set(), first = n => !seen.has(n.night) && seen.add(n.night);           // a live night goes before its rehearsal
  const nights = sources.flatMap(s => s.nights().map(n => ({ ...n, source: s }))).filter(first).sort((a, b) => a.night < b.night ? 1 : -1);
  const see = async k => { await choose(k); if (small.matches) $("one-chart").scrollIntoView({ block: "nearest" }); };           // on a phone the chart of one buoy stands below the map
  const world = new WorldChart($("world"), land110, see);
  const chart = new SeaChart($("one-chart"), { land: land50 });
  let wanted, row, night, h = 0, chosen = null;              // the night that was pressed last, and the one that is shown

  const shown = nights.filter((n, i) => i < 14 || !n.source.index.replay), buttons = shown.map(n => {                     // no live night ever goes, only those of the rehearsal
    const b = document.createElement("button"), state = finished(n) ? "finished" : n.known[0] !== null ? "first results" : n.on_chain?.ok ? "answers sealed" : "answers published";
    b.type = "button"; b.innerHTML = `<b></b><span></span>`;
    b.firstChild.textContent = date(n.night, { month: "short" }); b.lastChild.textContent = n.source.index.replay ? "rehearsal" : state;
    b.onclick = () => open(n);
    return b;
  });
  $("nights").replaceChildren(...buttons);

  async function open(n) {
    wanted = n;
    buttons.forEach((b, k) => b.setAttribute("aria-pressed", shown[k] === n));
    $("tonight").setAttribute("aria-busy", true);
    let its;
    try { its = await n.source.night(n.night); } catch {
      if (wanted !== n) return;
      $("tonight").setAttribute("aria-busy", false);
      buttons.forEach((b, k) => b.setAttribute("aria-pressed", shown[k] === row));
      $("tonight-text").textContent = `The night of ${date(n.night)} could not be loaded. Press it once more to try again.`;
      return;
    }
    if (wanted !== n) return;                               // another night was pressed in the meantime
    row = n; night = its; chosen = null;
    $("tonight").setAttribute("aria-busy", false);
    h = Math.max(0, n.known.filter(k => k !== null).length - 1);
    if (finished(n)) h = 0;
    draw();
    choose(null);
  }

  function draw() {
    world.show(night, h);
    const known = night.truth[h], text = $("tonight-text");
    if (row.known[0] === null) text.textContent = tie(waiting(row, night.count, row.source.index.updated_at));
    else {
      const { seen, miss, inside } = resultOf(night, h);
      text.textContent = tie(`${row.source.index.replay ? "This is a rehearsal: we asked about this past night afterwards, with files that had never seen it. " : ""}${HOURS[h]} hours after the last pings of ${date(row.night)}, ${number(seen)} of ${number(night.count)} buoys were heard again. `
        + `The best prediction program, “${row.source.name(row.shown)}”, typically missed them by ${dist(miss)} km. ${inside}% of them were inside the area that it had given a 90% chance.`
        + (row.source.entry(row.shown).sha256 === CLOSED ? " It is not in the live race yet, so that there is still a step to win." : ""));
    }
    const legend = $("world-legend");
    legend.innerHTML = known
      ? `<span class="key in">inside the 90% area</span><span class="key out">outside</span><span class="key lost">not heard again</span>`
      : `<span class="key wait">map drawn${row.on_chain?.ok ? " and sealed" : ""}, true place not known yet</span>`;
    const box = document.createElement("div");
    box.className = "choice"; legend.append("Click or tap a dot to see its search area.", node("button", { type: "button", textContent: "Another buoy", onclick: () => see(Math.floor(Math.random() * night.count)) }), box);
    const can = HOURS.map((v, j) => [j, `${v} hours`]).filter(([j]) => row.known[j] !== null);
    if (can.length > 1) choice(box, can, h, v => { h = v; draw(); $("world-legend").querySelector("[aria-pressed=true]").focus({ preventScroll: true }); if (chosen !== null) choose(chosen); });
  }

  async function choose(k) {
    if (!night) return;                                     // the first night is on its way
    const its = night, mine = chosen = Math.max(0, k ?? night.swept[h]?.findIndex(v => v !== null) ?? 0);
    const track = await night.track(mine);
    if (its !== night || mine !== chosen) return;
    world.mark(chosen);
    const map = night.map(chosen, h), truth = night.truthAt(chosen, h), [lat, lon] = [night.lat[chosen], night.lon[chosen]];
    const far = Math.max(reachOf(track, HOURS[h] / 24), truth ? 1.2 * Math.hypot(...truth) : 0, answered(map) ? extent(map) : 0);
    chart.show({ lat, lon, time: night.start[chosen], track, map, truth, reach: far, label: `Buoy ${night.code[chosen]}, search area after ${HOURS[h]} hours` });
    $("one-text").textContent = tie(`Buoy ${night.code[chosen]}, last ping at ${place(lat, lon)}. The file ${truth ? "was" : "is"} 90% sure that ${HOURS[h]} hours later the buoy ${truth ? "would be" : "is"} inside the outer ring, an area of ${km2(night.area90[h][chosen])} km².`
      + (truth ? ` It was ${dist(km(truth, middle(map)))} km from the middle of the map.` : row.known[h] === null ? " Where it really was is not in the record yet." : " It was not heard again."));
  }

  if (nights.length) await open(nights.find(n => n.source === live && n.known[0] !== null) ?? nights.find(n => n.known[0] !== null) ?? nights[0]);            // the newest night of which something is known, a live one if there is one
}

// One row for each live night, also for one that does not count. The newest week, and the older ones folded away.
function log({ index }) {
  const count = v => v === null ? "not yet" : number(v);
  const rows = [...index.nights].reverse().map(n => node("tr", {}, node("th", { scope: "row" }, date(n.night), ...n.valid ? [] : [node("small", {}, `Does not count${n.note ? `: ${n.note}` : ""}`)]),
      cell("Buoys asked about", number(n.cases)), ...HOURS.map((h, k) => cell(`Heard again after ${h} h`, count(n.known[k]))), cell("Answers sealed", ...n.on_chain?.ok ? sealed(n, index.network) : ["no"])));
  $("log").replaceChildren(...rows.slice(0, 7));
  $("older").replaceChildren(...rows.slice(7));
  $("log-older").hidden = rows.length <= 7;
}
