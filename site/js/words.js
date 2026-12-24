// Sentences that have to be true in every state of the record. site/tests/words.test.mjs tries them with made-up ones.
import { offsetKm } from "./geo.js";

export const date = (d, more = {}) => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC", ...more });
export const dist = v => v < 10 ? v.toFixed(1) : Math.round(v).toString();
export const FEW = 5;                             // from so many cases on there is a typical one
const HOUR = 36e5, DAY = 24 * HOUR;
const NO_MAP = { stranded: "it hardly moves", aboard: "it moves like a ship", frozen: "its position never changes", short: "too little of its track is known", silent: "it has sent nothing for three days" };
const nightsOf = days => days.length > 3 ? `${days.length} nights` : `The night${days.length > 1 ? "s" : ""} of ${days.map(d => date(d)).join(", ").replace(/, ([^,]*)$/, " and $1")}`;

// What has really happened so far, in one line.
export function soFar({ nights, scores, line, netuid, network, last_payment: last, reached }, now = Date.now()) {
  if (!nights.length) return "The nightly exam has not begun yet.";
  const rows = new Map(nights.map(n => [n.night, n])), due = [];
  for (let t = Date.parse(nights[0].night); t < now - DAY / 2; t += DAY) due.push(new Date(t).toISOString().slice(0, 10));      // by noon a night has been asked
  const asked = nights.filter(n => n.files).length, done = nights.filter(n => n.valid && scores[n.night]).length;
  const young = now < Date.parse(nights.find(n => n.valid)?.night) + 3.5 * DAY;                                                // the last mark comes after 72 hours and six more
  const missing = due.filter(d => !rows.get(d)?.valid && !rows.get(d)?.cases), lost = nights.filter(n => !n.valid && n.cases);
  const others = line.filter(e => !e.base && !e.label?.ours && ["waiting", "champion"].includes(e.status)), earn = others.filter(e => e.share > 0);
  const paid = earn.filter(e => last?.ok && Object.values(last.to).includes(e.hotkey)), alone = others.length === 1;
  const some = (list, is, are) => alone ? `it ${is}` : `${list.length} of them ${list.length === 1 ? is : are}`;
  return [
    `The nightly exam has run since ${date(nights[0].night, { year: "numeric" })}${netuid === null ? "" : `, now as subnet ${netuid} on the Bittensor ${network === "test" ? "testnet" : network}`}: `
      + `${asked} ${asked === 1 ? "night" : "nights"} asked, ${done ? `${done} finished` : `none finished yet${young ? ", because each takes three days" : ""}`}.`,
    missing.length && `${nightsOf(missing)} ${missing.length === 1 ? "is" : "are"} missing.`,
    lost.length && `${nightsOf(lost.map(n => n.night))} ${lost.length === 1 ? "does" : "do"} not count${lost.length === 1 && lost[0].note ? `: ${lost[0].note}` : ""}.`,
    netuid === null ? "The subnet is not open yet, so nobody else takes part and nobody is paid."
      : !others.length ? "No file from anybody else is in the race yet."
      : `${alone ? "1 file from somebody else is" : `${others.length} files from others are`} in the race, `
        + (paid.length ? `${some(paid, "is paid", "are paid")}${network === "test" ? ", in test coins that are worth no money" : ""}.`
          : earn.length ? `${some(earn, "has", "have")} earned a share that the chain has not taken yet.`
          : reached ? `${alone ? "it is not" : "none of them is"} paid at the moment.` : `${alone ? "it has not" : "none of them has"} been paid yet.`),
  ].filter(Boolean).join(" ");
}

// How the maps of the buoys adrift have done after a day. With a handful of marks nothing is typical, so every case is told.
export function marked(day, cases) {
  if (!day.n) return "The first maps are drawn, the buoys have not marked them yet.";
  if (day.n >= FEW) return `${day.n} of these maps have been marked by the buoys so far. After a day a buoy was typically ${dist(day.stayed)} km from its last place. The middle of the map typically missed it by ${dist(day.miss)} km, `
    + `a guess from its speed of the day before by ${dist(day.kept)} km. ${day.inside} of ${day.n} ${day.inside === 1 ? "was" : "were"} inside the 90% area.`;
  const better = c => c.stayed < c.miss && c.stayed <= c.kept ? " Here its last place was a better guess than the map." : c.kept < c.miss ? " Here its old speed was a better guess than the map." : "";
  return `${day.n === 1 ? "One of these maps has been marked by its buoy" : `${day.n} of these maps have been marked by the buoys`} so far. `
    + cases.map(c => `Map of ${date(c.night)}: after a day buoy ${c.code} was ${dist(c.stayed)} km from its last place, ${c.inside ? "inside" : "outside"} the 90% area. The middle of the map missed it by ${dist(c.miss)} km, `
      + `a guess from its speed of the day before by ${dist(c.kept)} km.${better(c)} `).join("") + (day.n === 1 ? "One case proves nothing." : "So few cases prove nothing.");
}

// Tonight's question, as long as nobody knows an answer. The server begins at 06:50 UTC (deploy/render.yaml) and needs some minutes.
export function waiting({ night, files }, cases, now = Date.now()) {
  const due = Date.parse(night) + 31 * HOUR, left = due - now, day = date(new Date(due).toISOString().slice(0, 10));          // a day and seven hours after midnight
  return `${cases.toLocaleString("en-US")} buoys have been asked about and ${files} model ${files === 1 ? "file has" : "files have"} answered. `
    + (left > 0 ? `The first results come on ${day}, around 07:00 UTC. That is in ${Math.floor(left / HOUR)} h ${Math.floor(left / 6e4) % 60} min.` : `The first results have been due since 07:00 UTC on ${day}.`);
}

// Why has this buoy no map? The record says how things stand now. If it could have one now, its places ([time, latitude, longitude]) tell how things
// stood when tonight's maps were drawn. The rules are those of src/lastping/adrift.py and package.py: a report in the last three days, and at least 3 km in 48 hours.
export function noMap(b, places, drawn) {
  if (b.why) return `No map for buoy ${b.code}: ${NO_MAP[b.why]}.`;
  const p = places.filter(([t]) => t <= drawn), [t, lat, lon] = p.at(-1) ?? [], [before, ...from] = p.find(q => q[0] >= t - 48 * 3600) ?? [];
  const hours = (t - before) / 3600, km = hours > 0 ? Math.hypot(...offsetKm(lat, lon, ...from)) : NaN;
  return `No map for buoy ${b.code} tonight: ` + (drawn - t > 72 * 3600 ? "when the maps were drawn it had sent nothing for three days."
    : km * 48 / hours < 3 ? `when the maps were drawn it hardly moved, only ${dist(km)} km in the ${Math.round(hours)} hours before.` : "the record does not say why.");
}

// Buoys of the public list that have really stopped. They fell silent before the night that found them.
export function foundSilent({ asked, returned, inside, since }, replay) {
  const good = returned ? `, and ${inside} of those ${inside === 1 ? "was" : "were"} inside the 90% area` : "";
  return replay ? `${asked} fell silent in our rehearsal on past nights, ${returned || "none"} of them ${returned === 1 ? "was" : "were"} heard again within three days${good}`
    : `Since ${date(since)}, ${asked} ${asked === 1 ? "has" : "have"} been found silent, ${returned || "and none"} of them ${returned > 1 ? "have" : "has"} been heard again so far${good}`;
}

// A file that waits. All nights since its lock count, the newest thirty at most (RACE_NIGHTS in src/lastping/config.py). A night without an answer does not.
export function inTheRace({ days, ratio, asks, why }, best) {
  const n = days.length, full = n >= 30, less = 1 - ratio, missed = why && `. ${why[0].toUpperCase()}${why.slice(1).replace(/\d{4}-\d\d-\d\d/, d => date(d))}`;
  return `In the race${n ? ` for ${n} ${n === 1 ? "night" : "nights"}${full ? " or more" : ""}` : ", the first night is still to come"}`
    + (ratio ? `, over ${full ? `the newest ${n}` : "all"} of them ${less < 0.0005 ? "no" : `${(100 * less).toFixed(1)}%`} less sea than ${best}, ${Math.ceil(1000 * (asks ?? 0.02) - 1e-6) / 10}% needed` : ". It needs at least five") + (missed || "");
}

// The seal that a validator has written to the chain for its newest night.
export function whoseAnswers({ work, night, copied_from }) {
  if (work === "none") return "None";
  return `${date(night)}, ${{ "this record": "the answers of this record", "own record": "the answers of its own record", unread: "its own record could not be read just now",
    copied: `copied from validator ${copied_from} and worth nothing under this key`, unknown: "answers that nobody can look up here" }[work]}`;
}
