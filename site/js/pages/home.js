// The home page: a buoy that fell silent, a guess about where it went, the answers of one night, and how things stand.
import { json } from "../bytes.js";
import { HOURS } from "../data.js";
import { SeaChart, clock, loadLand } from "../seachart.js";
import { density, extent, field, hoursAtSea, km2, middle, swept } from "../area.js";
import { km } from "../geo.js";
import { date, dist, soFar, tie } from "../words.js";
import { BEFORE, LAST, Storm } from "../storm.js";
import { lot, sheet } from "../sheet.js";
import { $, bestFile, choice, finished, number, openRecord, reachOf, resultOf, sealed, small, typical } from "../page.js";

// The opening: a real buoy of the British weather service, the photograph of the storm in which it fell silent, and what our file draws from its last messages.
const story = json("data/last-message.json"), ireland = json("data/coasts.json");
Promise.all([story, ireland]).then(([s, rings]) => {
  const east = 111.195 * Math.cos(s.lat * Math.PI / 180), track = s.messages.map(([h, lat, lon]) => [h, (lon - s.lon) * east, (lat - s.lat) * 111.195]);
  const land = rings.map(r => ({ rings: [r], box: [Math.min(...r.map(p => p[0])), Math.min(...r.map(p => p[1])), Math.max(...r.map(p => p[0])), Math.max(...r.map(p => p[1]))] }));
  new Storm($("storm"), { land }).show({ lat: s.lat, lon: s.lon, time: s.time, track, maps: s.maps,
    label: "A photograph from space of the sea south-west of Ireland on 6 December 2024. A pink line shows how a weather buoy drifted for twelve days, up to the place of its last ping. Three blue areas, each larger than the one before, show where our file would look for it after one, two and three days. Where the photograph ends, a chart goes on to the coast of Ireland." });
});

// The three ships set out when they are seen, and only once.
new IntersectionObserver((seen, watch) => { for (const e of seen) if (e.isIntersecting) { e.target.classList.add("run"); watch.disconnect(); } }, { threshold: 0.6 }).observe(document.querySelector("#searches svg"));

// The question comes first. It needs neither the coast nor the record.
const coasts = loadLand("data/land-50m.json"), game = story.then(guess);
game.catch(() => { $("hero-score").textContent = "The messages of the buoy could not be loaded. Please load the page again in a minute."; });
Promise.all([game, coasts]).then(([question, land]) => question.shores(land));
const { live, sources } = await openRecord();
const from = sources.find(s => s.nights(finished).length), row = from?.nights(finished).at(-1), last = live?.nights(n => n.on_chain?.ok).at(-1);
bestFile(sources, true);
if (live) $("so-far").textContent = soFar(live.index);
if (last) $("sealed").replaceChildren(`The answers of ${date(last.night)} were sealed on the chain at `, ...sealed(last, live.index.network), ".");
if (row) {
  const coming = from.night(row.night);
  from.tracks(row.night).catch(() => {});                   // whoever needs them asks again
  const night = await coming;
  (await game).open(night);
  await answers(night, await coasts);
} else $("answers-text").textContent = "The public record cannot be reached right now, so the answers of a night are missing here. Please load the page again in a minute.";

// --- the question ------------------------------------------------------------------------

// First the story's buoy on a day when it still answered, so the answer is known. Then its last ping, and nobody knows. Then buoys that still answer, as soon as a finished night of the record is here.
function guess(s) {
  const chart = new SeaChart($("hero-chart"), { focus: W => [!small.matches ? ((document.querySelector(".hero .title").getBoundingClientRect().right + 20) / W + 1) / 2 : 0.5, 0.5], onTap: tap,          // the title lies on the chart
    left: () => document.querySelector(".hero .title").getBoundingClientRect().right + 21 });
  const see = () => small.matches && $(open ? "hero-next" : "hero-text").scrollIntoView({ block: "nearest" });           // on a phone the question stands above the chart, and the answer and then the buttons below it
  const its = (at, photo) => ({ lat: at.lat, lon: at.lon, time: at.time, track: at.track, photo, map: h => at.maps[h], truth: h => at.truth?.[h] ?? null, wind: () => null, name: "the British weather buoy" });
  const before = its(s.before, BEFORE), last = its(s, LAST);
  let q = before, h = 0, marks = [], open = false, tries = [], night, good, wanted;                                        // `marks`: the guess for each of the three hours

  async function pick(k) {
    wanted = k;
    const track = await night.track(k);
    if (wanted !== k) return;                               // another buoy was asked for in the meantime
    turn({ k, lat: night.lat[k], lon: night.lon[k], time: night.start[k], track, map: h => night.map(k, h), truth: h => night.truthAt(k, h), name: `buoy ${night.code[k]}`,
      wind: h => [0, 1].map(c => Array.from({ length: h + 1 }, (_, j) => night.windAt(k, j)[c]).reduce((a, b) => a + b) / (h + 1)) });
  }
  function turn(to) { q = to; marks = []; open = false; draw(true); }

  function tap(there) {
    if (open) return;
    marks[h] = there; open = true;
    const truth = q.truth(h);
    if (truth) tries.push([km(there, truth), km(middle(q.map(h)), truth)]);
    draw();
    see();
  }

  function draw(ping = false) {
    const map = q.map(h), truth = q.truth(h), hours = HOURS[h], day = new Date(q.time * 1000).toISOString().slice(0, 10), when = `${clock(q.time)} UTC on ${date(day, { year: "numeric" })}`;
    let reach = Math.max(reachOf(q.track, hours / 24), q.photo ? 100 : 0);
    if (open) reach = Math.max(reach, 1.25 * Math.hypot(...truth ?? [0, 0]), 1.2 * extent(map));
    chart.show({ lat: q.lat, lon: q.lon, time: q.time, track: q.track, photo: q.photo, reach, wind: q.wind(h), guess: marks[h], ping, map: open ? map : null, truth: open ? truth : null,
      label: (!open ? `Track of ${q.name} before its last ping` : `${q.name[0].toUpperCase()}${q.name.slice(1)}: its track${truth ? "," : " and"} the search area after ${hours} hours${truth ? ", and the place where it really was" : ""}`) + (q.photo ? `, on a photograph from space of ${date(day, { year: "numeric" })}` : "") });
    const where = `Click or tap the ${q.photo ? "photograph" : "chart"} where you think it was ${hours} hours later.`;
    const text = tie(q === before ? `You have a ship. Suppose that the buoy had fallen silent at ${when}. ${where} We know the answer, because on that day it was still sending.`
      : q === last ? `This is its real last ping: ${when}, in the storm. ${where}`
      : `This buoy did not fall silent. Suppose that it did, at ${when}. ${where}`);
    if ($("hero-text").textContent !== text) $("hero-text").textContent = text;                                            // the first question stands in the page from the start
    $("hero-text").className = open ? "answered" : "";
    $("hero-answer").textContent = open ? tie(truth ? found(map, truth) : unknown(map)) : "";
    $("hero-show").textContent = truth ? "Show the answer" : "Show our map";
    $("hero-next").textContent = q === before ? "Now its last ping" : q === last ? "Try a buoy that still sends" : "Another buoy";
    $("hero-show").hidden = open;
    $("hero-next").hidden = !open || q !== before && !night;
    const mean = k => tries.reduce((s, t) => s + t[k], 0) / tries.length;                  // of two or three tries none is typical
    $("hero-score").textContent = q.photo ? open ? `${q === before ? "A typical case for this buoy. " : ""}We drew this map in December 2026, two years later. Nobody had it then.` : ""
      : (tries.length > 1 ? `After ${tries.length} tries you were ${dist(mean(0))} km off on average, the model ${dist(mean(1))} km.`
        : night.source.index.replay ? "A real buoy from our rehearsal on past nights. The model had learned only from nights before 22 November. " : "")
        + (q.k === good[0] && tries.length < 2 ? "This one is a typical case, the next ones are picked at random." : "");
  }

  const found = (map, truth) => {
    const f = field(map), area = swept(f, map, ...truth), hit = density(map, ...truth) >= f.levels.at(-1), at = marks[h];
    return `${at ? `You were ${dist(km(at, truth))} km off. ` : ""}The middle of our map was ${dist(km(middle(map), truth))} km off, the place of its last ping ${dist(Math.hypot(...truth))} km. Searching the strongest blue first, `
      + `a ship would have found it after ${km2(area)} km²${q.photo ? "" : `, ${hoursAtSea(area)}`}. The outer ring stands for 90%, and ${hit ? "the buoy was inside" : "this time the buoy was outside"}.`;
  };
  const unknown = map => `The blue area is our map, and the strongest blue is where we would look first. ${marks[h] ? `Your guess lies ${dist(km(marks[h], middle(map)))} km from its middle. ` : ""}Who was right? Nobody can say, `
    + "this buoy never sent again. So the contest uses buoys that still send. It only pretends that they fell silent, and later they show who was right.";

  choice($("hero-hours"), HOURS.map((v, j) => [j, `${v} hours`]), 0, v => { h = v; draw(); see(); });
  // The button that was pressed gives its place to the other one, and whoever uses the keyboard goes on from there.
  const next = button => button.focus({ preventScroll: true });
  $("hero-show").onclick = () => { open = true; draw(); see(); next($("hero-next")); };
  $("hero-next").onclick = async ({ target }) => {
    if (q === before) turn(last);
    else {
      const others = good.filter(k => k !== q.k);
      target.disabled = true;                                                                                              // the tracks of the night may still be on their way
      try { await pick(q === last ? good[0] : others[Math.floor(Math.random() * others.length)]); }
      catch { $("hero-score").textContent = "The next buoy could not be loaded. Please try again in a minute."; return; }
      finally { target.disabled = false; }
    }
    see(); next($("hero-show"));
  };
  draw(true);
  $("hero-show").disabled = false;
  return { shores: land => chart.shores(land), open(its) { night = its; good = typical(its); $("hero-next").hidden = !open; } };
}

// --- one night ------------------------------------------------------------------------------

async function answers(night, land) {
  const picked = lot(night, row.fingerprint), inside = picked.filter(k => night.swept[0][k] <= night.area90[0][k]).length, { index } = night.source, all = resultOf(night, 0);
  $("answers-text").textContent = tie(`${number(picked.length)} of the ${number(night.count)} questions of ${date(night.night, { year: "numeric" })}${index.replay ? ", a night of our rehearsal" : ""}, picked by lot. `
    + `The line is the track of the buoy up to its last ping. Blue is where our file “${night.source.name(row.shown)}” would look for it a day later. The ring is where it really was: ${inside} of the ${picked.length} lie inside the blue, and so do ${all.inside}% of all ${number(all.seen)} that were heard again.`);
  $("answers").setAttribute("aria-label", `${picked.length} small charts, one for each buoy. In ${inside} of them the ring, the place where the buoy really was a day later, lies inside the blue search area.`);
  await sheet($("answers"), night, picked, land);
}
