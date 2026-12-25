// One real buoy of the last night of the home exam, which no network of the practice has seen. The blue area is where the miner's
// networks would look for it. It changes while they learn. The dashed line is the area of our best free file.
import { SeaChart, loadLand } from "../seachart.js";
import { HOURS, RECORD, Source } from "../data.js";
import { extent, field, swept } from "../area.js";
import { npz } from "../numpy.js";
import { ellipse } from "./team.js";
import { turns } from "./lessons.js";

const DAY = 86400, still = matchMedia("(prefers-reduced-motion: reduce)");
const middle = list => list.toSorted((a, b) => a - b)[list.length >> 1];

export async function openSea(box, lessons, hear) {
  const [{ about, turn }, land] = await Promise.all([turns(lessons), loadLand("data/land-50m.json")]), date = about.exam.at(-1);
  const source = await Source.open(RECORD + about.record), night = await source.night(date), { maps } = await npz(`${source.base}nights/${date}/maps/${about.best}.npz`);
  const chart = new SeaChart(box, { land }), midnight = Date.parse(date + "T00:00:00Z") / 1000, k = maps.shape[2];
  const free = (i, h) => Array.from({ length: k }, (_, j) => [...maps.values.subarray(((i * 3 + h) * k + j) * 6, ((i * 3 + h) * k + j) * 6 + 6)]).filter(m => m[0] > 0);
  const known = [...Array(night.count).keys()].filter(i => HOURS.every((_, h) => night.truthAt(i, h)));
  let i, h = 1, track, last = null, shown = null, moving = 0;

  // The first buoy is a typical one: not the best for the free file, and not the worst.
  const needs = new Map(known.filter((_, n) => n % 9 === 0).map(n => [n, Math.log(1 + swept(field(free(n, h), undefined, 60), free(n, h), ...night.truthAt(n, h)))])), usual = middle([...needs.values()]);
  const typical = [...needs].sort((a, b) => Math.abs(a[1] - usual) - Math.abs(b[1] - usual))[0][0];

  const mine = () => last?.map(a => { const e = ellipse(a, i, h, (24 * (h + 1) + (midnight - night.start[i]) / 3600) / 24, turn.subarray(i * 3, i * 3 + 3)); e[0] = 1 / last.length; return e; }) ?? null;

  function draw(map) {
    const best = free(i, h), all = field(best), truth = night.truthAt(i, h), f = map && field(map);
    chart.show({ lat: night.lat[i], lon: night.lon[i], time: night.start[i], track, truth, map, field: f, likely: edge(all),
      reach: Math.max(extent(best) * 1.15, Math.hypot(...truth) * 1.25, 12), label: `Buoy ${night.code[i]}: its track, the area where our best free file would search, and the place where it really was` });
    shown = map;
    return { yours: map && swept(f, map, ...truth), free: swept(all, best, ...truth) };
  }

  const tell = areas => hear({ code: night.code[i], heard: new Date(night.start[i] * 1000), hours: HOURS[h], ...areas });

  // From the old area to the new one in about half a second, so that the eye sees what a network has learned.
  function go() {
    cancelAnimationFrame(moving);
    if (!track) return;
    const from = shown, to = mine(), t0 = performance.now();
    if (!from || !to || from.length !== to.length || still.matches || document.hidden) return tell(draw(to));
    const step = now => {
      const t = Math.min(1, (now - t0) / 500), s = t * t * (3 - 2 * t), areas = draw(to.map((m, n) => m.map((v, c) => c === 5 ? v : from[n][c] + (v - from[n][c]) * s)));
      if (t < 1) moving = requestAnimationFrame(step); else tell(areas);
    };
    moving = requestAnimationFrame(step);
  }

  async function pick(n) { i = n; shown = track = null; track = await night.track(n); if (i === n) go(); }
  await pick(typical);
  return {
    learned(answers) { last = answers; go(); },                       // the answers of the networks to all questions of this night
    hour(n) { h = n; shown = null; go(); },
    another: () => pick(known[Math.floor(Math.random() * known.length)]),
  };
}

// The outer edge of a map, inside of which the file is 90% sure, as a list of places in km.
function edge(f) {
  const rings = d3.contours().size([f.size, f.size]).smooth(true).contour(f.values, f.levels.at(-1)).coordinates.map(p => p[0]).sort((a, b) => b.length - a.length);
  return rings[0]?.map(([a, b]) => [f.west + a * f.cell, f.north - b * f.cell]);
}
