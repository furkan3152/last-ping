// How good would the map have been for this very object? The last one, two and three days of its track are hidden, the same file is asked with what was known
// then, and the hidden part says where the thing really was. `lastping trial` does the same for a whole fleet: src/lastping/trial.py.
import { HOURS } from "./data.js";
import { between, density, field, middle } from "./area.js";
import { km, offsetKm } from "./geo.js";
import { TrackProblem } from "./tables.js";
import { toCase } from "./track.js";

const HOUR = 3600, NEAR = 3, STALE = 36;

// Where the track can be cut: at the report that comes next to so many hours before the last one, if the rest is enough for the model and the record has the
// winds and currents of that day. `nights` are [date, midnight], the newest first. Only maps from before the cut are used.
export function cuts(points, nights) {
  const last = points.at(-1), ago = p => (last.t - p.t) / HOUR;
  return HOURS.flatMap(h => {
    const k = points.reduce((best, p, i) => Math.abs(ago(p) - h) < Math.abs(ago(points[best]) - h) ? i : best, 0), at = points[k], night = nights.find(n => n[1] <= at.t);
    if (Math.abs(ago(at) - h) > NEAR || !night || at.t - night[1] > STALE * HOUR) return [];
    try {
      const known = toCase(points.slice(0, k + 1)), seen = points.slice(k + 1).map(p => ({ after: (p.t - at.t) / HOUR, xy: offsetKm(at.lat, at.lon, p.lat, p.lon) }));
      return [{ hours: ago(at), night: night[0], known: { ...known, seen, hidden: true } }];
    } catch (e) {
      if (!(e instanceof TrackProblem)) throw e;
      return [];                                                // with so much of it hidden the track is too short, or it lay still
    }
  });
}

// How far from its last known place the thing was in the end, from a guess with its old speed, and from the middle of the map.
export function compare({ hours, known }, maps) {
  const map = between(maps, HOURS, Math.min(hours, HOURS.at(-1))), xy = known.seen.at(-1).xy;
  const day = known.track.map((_, h) => h).filter(h => h && known.ok[h]).reduce((a, h) => Math.abs(h - 24) < Math.abs(a - 24) ? h : a);
  return { hours, stayed: Math.hypot(...xy), kept: km(known.track[day].map(v => -v * hours / day), xy), miss: km(middle(map), xy), inside: density(map, ...xy) >= field(map).levels.at(-1) };
}
