// Sentences that have to be true in every state of the record. site/tests/words.test.mjs tries them with made-up ones.
import { offsetKm } from "./geo.js";

// A number stays with what it counts, and a day with its month, when a line ends between them.
export const tie = text => text.replace(/(\d) (km|MB|h\b|January|February|March|April|May|June|July|August|September|October|November|December)/g, "$1\u00a0$2");

export const inWords = n => ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] ?? n.toLocaleString("en-US");
export const date = (d, more = {}) => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC", ...more });
export const dist = v => v < 10 ? v.toFixed(1) : Math.round(v).toString();
export const FEW = 5;                             // from so many cases on there is a typical one
const HOUR = 36e5, DAY = 24 * HOUR;
const LOOKS = [0, 6, 12, 18].map(h => h * HOUR + 50 * 6e4);        // when the server looks at the world again, as in deploy/render.yaml
const NO_MAP = { stranded: "it hardly moves", aboard: "it moves like a ship", frozen: "its position never changes", short: "too little of its track is known", silent: "it has sent nothing for three days" };
const some = (n, one, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
const nightsOf = days => days.length > 3 ? `${days.length} nights` : `The night${days.length > 1 ? "s" : ""} of ${days.map(d => date(d)).join(", ").replace(/, ([^,]*)$/, " and $1")}`;
const clock = t => `${new Date(t).toISOString().slice(11, 16)} UTC`;
const lastPass = updated => `Our server last wrote to the record on ${date(updated.slice(0, 10))} at ${clock(updated)}.`;
const nextLook = now => { const day = Math.floor(now / DAY) * DAY; return clock([...LOOKS, DAY + LOOKS[0]].map(v => day + v).find(t => t > now)); };

// What has really happened so far, in one line.
export function soFar({ nights, scores, line, netuid, network, last_payment: last, reached, updated_at: updated }, now = Date.now()) {
  if (!nights.length) return "The nightly exam has not begun yet.";
  const rows = new Map(nights.map(n => [n.night, n])), due = [];
  for (let t = Date.parse(nights[0].night); t < now - DAY / 3; t += DAY) due.push(new Date(t).toISOString().slice(0, 10));      // by eight in the morning a night has been asked
  const asked = nights.filter(n => n.files).length, done = nights.filter(n => n.valid && scores[n.night]).length;
  const young = now < Date.parse(nights.find(n => n.valid)?.night) + 3.5 * DAY;                                                // the last mark comes after 72 hours and six more
  const absent = due.filter(d => !rows.get(d)?.valid && !rows.get(d)?.cases), late = absent.find(d => !rows.has(d) && now < Date.parse(d) + DAY);       // until its day is over a night can still be asked
  const missing = absent.filter(d => d !== late), lost = nights.filter(n => !n.valid && n.cases);
  const others = line.filter(e => !e.base && !e.label?.ours && ["waiting", "champion"].includes(e.status)), earn = others.filter(e => e.share > 0);
  const paid = earn.filter(e => last?.ok && Object.values(last.to).includes(e.hotkey)), alone = others.length === 1;
  const which = (list, is, are) => alone ? `it ${is}` : `${list.length} of them ${list.length === 1 ? is : are}`;
  return [
    `The nightly exam has run since ${date(nights[0].night, { year: "numeric" })}${netuid === null ? "" : `, now as subnet ${netuid} on the Bittensor ${network === "test" ? "testnet" : network}`}: `
      + `${some(asked, "night")} asked, ${done ? `${done} finished` : `none finished yet${young ? ", because each takes three days" : ""}`}.`,
    late && `The night of ${date(late)} has not been asked yet${Date.parse(updated) >= Date.parse(late) + 6 * HOUR ? `, because the public data for it are late. We look again at ${nextLook(now)}.` : `. ${lastPass(updated)}`}`,
    missing.length && `${nightsOf(missing)} ${missing.length === 1 ? "is" : "are"} missing.`,
    lost.length && `${nightsOf(lost.map(n => n.night))} ${lost.length === 1 ? "does" : "do"} not count${lost.length === 1 && lost[0].note ? `: ${lost[0].note}` : ""}.`,
    netuid === null ? "The subnet is not open yet, so nobody else takes part and nobody is paid."
      : !others.length ? "No file from anybody else is in the race yet."
      : `${alone ? "1 file from somebody else is" : `${others.length} files from others are`} in the race, `
        + (paid.length ? `${which(paid, "is paid", "are paid")}${network === "test" ? ", in test coins that are worth no money" : ""}.`
          : earn.length ? `${which(earn, "has", "have")} earned a share that the chain has not taken yet.`
          : reached ? `${alone ? "it is not" : "none of them is"} paid at the moment.` : `${alone ? "it has not" : "none of them has"} been paid yet.`),
  ].filter(Boolean).join(" ");
}

// The newest thing that the sea has said about the live exam.
export function newest({ night, hours, seen, asked, miss, inside }) {
  return `The newest result, ${hours} hours after the last pings of ${date(night)}: ${seen.toLocaleString("en-US")} of ${some(asked, "buoy")} were heard again, `
    + `typically ${dist(miss)} km from the middle of the best file's map, and ${inside}% of them were inside the area that it had given a 90% chance.`;
}

// One line of a table: how far off the last place, a guess from the old speed and the middle of the map were.
const row = (name, more, { stayed, kept, miss }, inside) => ({ name, more, far: [stayed, kept, miss].map(v => `${dist(v)} km`), best: [stayed, kept, miss].indexOf(Math.min(stayed, kept, miss)), inside });

// How the maps of the buoys adrift have done after a day. With a handful of maps nothing is typical, so each one has a row of its own.
export function farOff(day, cases) {
  return !day.n ? [] : day.n >= FEW ? [row("The buoys above, so far", `${day.buoys ? `${day.n} reports of ${some(day.buoys, "buoy")}` : `${day.n} maps`}, typical values`, day, `${day.inside} of ${day.n}`)]
    : cases.map(c => row(`Buoy ${c.code}`, `map of ${date(c.night)}`, c, c.inside ? "yes" : "no"));
}
export const fewProve = n => n === 0 ? "The first maps are drawn. How good they are is known a day later." : n === 1 ? "One case proves nothing." : n < FEW ? "So few cases prove nothing." : "";

// The end of a track was hidden, and the map was drawn from the rest.
export const tried = cases => cases.map(c => row(`${Math.round(c.hours)} hours hidden`, "", c, c.inside ? "yes" : "no"));
export const hid = ({ hours, miss, inside }) => `The last ${Math.round(hours)} hours of this track are hidden, and the same file drew this map from the rest. `
  + `Really it was ${dist(miss)} km from the middle of the map, ${inside ? "inside" : "outside"} the 90% area.`;

// A night of which nobody knows an answer yet. The server begins at 06:50 UTC and needs some minutes.
export function waiting({ night, files }, cases, updated, now = Date.now()) {
  const due = Date.parse(night) + 31 * HOUR, left = due - now, day = date(new Date(due).toISOString().slice(0, 10)), h = Math.floor(left / HOUR), m = Math.floor(left / 6e4) % 60;          // a day and seven hours after midnight
  return `${files === 1 ? "1 prediction file has" : `${files} prediction files have each`} drawn maps for ${some(cases, "buoy")}. Where the buoys really were 24 hours later is not in the record yet. `
    + (left > 0 ? `The first results come in ${h ? `${some(h, "hour")} and ` : ""}${some(m, "minute")}, on ${day} around 07:00 UTC, or later that day if the public list of buoy positions is late.`
      : Date.parse(updated) >= due - HOUR ? `The first results are late, because the public list of buoy positions does not reach that far yet. We look again at ${nextLook(now)}.`
      : `The first results have been due since 07:00 UTC on ${day}. ${lastPass(updated)}`);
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

// The US list writes places like "20 sea miles SE of Jonesport, ME".
const LANDS = { AK: "Alaska", AL: "Alabama", CA: "California", FL: "Florida", GA: "Georgia, USA", HI: "Hawaii", JP: "Japan", LA: "Louisiana", MA: "Massachusetts", MD: "Maryland", ME: "Maine", MS: "Mississippi", MX: "Mexico",
  NC: "North Carolina", NH: "New Hampshire", NJ: "New Jersey", NY: "New York", OR: "Oregon", PR: "Puerto Rico", SC: "South Carolina", TX: "Texas", VA: "Virginia", WA: "Washington State" };
export const spelled = name => name.replace(/, ([A-Z]{2})$/, (all, code) => LANDS[code] ? `, ${LANDS[code]}` : all).replace(/( miles [NSEW]{1,3}) (?!of )/, "$1 of ").replace(/ Is$/, " Island");

// Buoys of the public list that have really stopped. One buoy can do that more than once, so it is the times that are counted.
export function foundSilent({ asked, returned, inside, since }, replay) {
  const times = n => n === 1 ? "once" : n === 2 ? "twice" : `${n} times`;
  const good = inside === returned ? returned === 1 ? ", inside our 90% area" : ", each time inside our 90% area" : `, ${times(inside)} inside our 90% area`;
  return `${replay ? "In our rehearsal on past nights this happened" : `Since ${date(since)} this has happened`} ${times(asked)}. `
    + (returned ? `${asked === 1 ? "The buoy" : `In ${returned === 1 ? "one" : returned} of these cases the buoy`} was heard again within three days${good}.` : replay ? "No buoy was heard again within three days." : "No such buoy has been heard again so far.");
}

// A file that waits. All nights since its lock count, the newest thirty at most (RACE_NIGHTS in src/lastping/config.py). A night without an answer does not.
export function inTheRace({ days, ratio, asks, why }, best) {
  const n = days.length, full = n >= 30, less = 1 - ratio, missed = why && ` ${why[0].toUpperCase()}${why.slice(1).replace(/\d{4}-\d\d-\d\d/, d => date(d))}.`;
  return (!n ? "In the race. Its first night is still to come, and it needs at least five."
    : `Has raced for ${some(n, "night")}${full ? " or more" : ""}` + (ratio ? `. Over ${full ? `the newest ${n}` : "all of them"} it needs ${Math.abs(less) < 0.0005 ? "as much" : `${(100 * Math.abs(less)).toFixed(1)}% ${less > 0 ? "less" : "more"}`} sea ${Math.abs(less) < 0.0005 ? "as" : "than"} ${best}, `
      + `and the rules ask for ${Math.ceil(1000 * (asks ?? 0.02) - 1e-6) / 10}% less.` : " and needs at least five.")) + (missed || "");
}

// The fingerprint that a validator has written to the chain for its newest night.
export function whoseAnswers({ work, night, copied_from }) {
  if (work === "none") return "none yet, so nobody can see what this vote rests on";
  return `${date(night)}, ${{ "this record": "the answers of this record", "own record": "the answers of its own record", unread: "its own record could not be read just now",
    copied: `copied from validator ${copied_from} and worth nothing under this key`, unknown: "answers that nobody can look up here" }[work]}`;
}

// What went wrong, for somebody who only sees that a button did nothing. Every browser has its own words for a broken connection.
export const trouble = ({ message }) => /^\d{3} |fetch|network|load failed/i.test(message) ? "a file could not be loaded. Check the connection and press the button again." : message;
