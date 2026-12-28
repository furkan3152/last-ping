// How it works: one real map and its marks, the dots of 2021 beside those of today, and the newest open model.
import { HOURS } from "../data.js";
import { SeaChart, loadLand } from "../seachart.js";
import { km2, middle } from "../area.js";
import { km } from "../geo.js";
import { node } from "../dom.js";
import { date, dist, tie } from "../words.js";
import { $, bestFile, clearest, finished, number, openRecord } from "../page.js";

const { live, sources } = await openRecord();
if (sources.length) {
  const from = sources.find(s => s.nights(finished).length), row = from?.nights(finished).at(-1), newest = sources[0].nights().at(-1);
  if (newest) dots(newest);
  bestFile(sources);
  if (row) await marked(await from.night(row.night), row);
}

// One real map, and what it is marked by.
async function marked(night, row) {
  const { i, track, map, reach } = await clearest(night), truth = night.truthAt(i, 0);
  new SeaChart($("case-chart"), { land: await loadLand("data/land-50m.json") }).show({ lat: night.lat[i], lon: night.lon[i], time: night.start[i], track, map, truth, reach,
    label: `The map of buoy ${night.code[i]} after 24 hours, and where it really was` });
  $("case-text").textContent = tie(`This is a real answer${night.source.index.replay ? " from our rehearsal on past nights" : ""}: buoy ${night.code[i]}, ${HOURS[0]} hours after its last ping of ${date(row.night)}. It was ${dist(km(middle(map), truth))} km from the middle of the map, and searching the strongest blue first it was found after ${km2(night.swept[0][i])} km².`);
}

// Ninety buoys once, more than a thousand every night.
function dots(night) {
  const cases = night.cases, canvas = $("dots"), per = 46, step = 22, rows = Math.ceil(cases / per);
  canvas.width = per * step; canvas.height = rows * step;
  const g = canvas.getContext("2d"), css = getComputedStyle(canvas), paint = () => { for (let k = 0; k < cases; k++) {
    g.beginPath();
    g.arc((k % per + 0.5) * step, (Math.floor(k / per) + 0.5) * step, 6.5, 0, 7);
    g.fillStyle = css.getPropertyValue(k < 90 ? "--note" : "--t1").trim();
    g.fill();
  } };
  paint();
  addEventListener("colours", paint);                                        // js/theme.js
  $("dots-text").replaceChildren(...[["then", "90 buoys, asked about once in 2021"], ["now", `all dots together: ${number(cases)} buoys, asked about on ${date(night.night)}`]].map(([kind, text]) => node("span", { className: `key ${kind}` }, text)));
  canvas.setAttribute("aria-label", `${number(cases)} dots, one for each buoy of one night. 90 of them are marked, as many as were asked about in 2021`);
}
