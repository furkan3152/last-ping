// Everything the page shows comes from the public record. Nothing is typed in by hand.
// ?record= shows the record of somebody else. The page of the miner, where a key is open, knows ours only.
import { get } from "./bytes.js";

const asked = document.documentElement.dataset.netuid ? null : new URLSearchParams(location.search).get("record");
const at = where => new URL(where, location.href).href.replace(/\/?$/, "/"), ours = at(document.documentElement.dataset.record);
export const RECORD = asked ? at(asked) : ours;
export const FOREIGN = RECORD !== ours;
export const HOURS = [24, 48, 72];
const OURS = { starter: "Starter network", plain: "Plain formula", strong: "Strong formula", "past-winds": "Past winds", "five-networks": "Five networks" };
// A miner without a name is called by the beginning and the end of the address.
export const short = h => h.length > 14 ? `${h.slice(0, 5)}…${h.slice(-4)}` : h;
const TRACK_HOURS = 121, LAND = -128;
// The one file of the rehearsal that the record does not have. A test fails as soon as it does, then these three lines go.
export const CLOSED = "580803dfa2d2f5653e98f229c838d003585cf3a7aa5a7d139963d554205ebf4f";
export const WHY_CLOSED = "This is the best file of our rehearsal. It is better than the one that we have entered, so there is still a step to win: the first miner who gets as good as this one is paid for it. We publish this file as soon as somebody has done that, and on 19 January 2027 at the latest.";

async function unzip(response) {
  return new Response(response.body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

export class Source {
  constructor(base, index) { this.base = base; this.index = index; this.kept = new Map(); }

  static async open(base) {
    try { return new Source(base, await (await get(base + "index.json")).json()); } catch { return null; }
  }

  keep(key, make) {
    if (!this.kept.has(key)) this.kept.set(key, make().catch(e => { this.kept.delete(key); throw e; }));
    return this.kept.get(key);
  }

  nights(test = () => true) { return this.index.nights.filter(n => n.valid && test(n)); }
  entry(key) { return this.index.line.find(e => e.key === key); }
  // Of several files of one miner each has its number.
  name(key) {
    const e = this.entry(key), its = e?.hotkey ? this.index.line.filter(o => o.hotkey === e.hotkey) : [];
    return `${e?.label?.name ?? OURS[key] ?? short(e?.hotkey || key)}${its.length > 1 ? `, file ${its.indexOf(e) + 1}` : ""}`;
  }
  // These change when the truth comes in. The date of the index is asked for with them, so that the browser never takes an old copy.
  fresh(date, name) { return get(`${this.base}nights/${date}/${name}.json?${this.index.updated_at}`).then(r => r.json()); }
  night(date) { return this.keep("n" + date, async () => new Night(this, await this.fresh(date, "view"))); }
  silent(date) { return this.keep("s" + date, () => this.fresh(date, "silent")); }
  adrift(date) { return this.keep("a" + date, () => this.fresh(date, "adrift")); }
  places(code) { return this.keep("p" + code, async () => (await (await get(`${this.base}adrift/${code}.json?${this.index.updated_at}`)).json()).places); }
  tracks(date) { return this.keep("t" + date, async () => new Int16Array(await unzip(await get(`${this.base}nights/${date}/tracks.bin`)))); }
  world(date) { return this.keep("w" + date, async () => new World(await unzip(await get(`${this.base}nights/${date}/world.bin`)))); }
  file(sha) { return this.keep("f" + sha, async () => (await get(`${this.base}files/${sha}.onnx`)).arrayBuffer()); }
}

export class Night {
  constructor(source, view) { Object.assign(this, view, { source, count: view.code.length }); }

  map(i, h) {
    const k = this.ellipses, a = (i * HOURS.length + h) * k * 6;
    return Array.from({ length: k }, (_, j) => this.maps.slice(a + j * 6, a + j * 6 + 6)).filter(m => m[0] > 0);
  }

  truthAt(i, h) { return this.truth[h] ? this.truth[h][i] : null; }
  windAt(i, h) { return this.wind.slice((i * 3 + h) * 2, (i * 3 + h) * 2 + 2); }

  async track(i) {
    const all = await this.source.tracks(this.night), out = [];
    for (let h = 0; h < TRACK_HOURS; h++) {
      const at = (i * TRACK_HOURS + h) * 2;
      if (all[at] !== LAND * 256) out.push([-h, all[at] * 0.05, all[at + 1] * 0.05]);
    }
    return out;                                  // [hours before the last ping (negative), east km, north km]
  }
}

// Winds and currents of the whole world around one night, small enough for a phone.
class World {
  constructor(buffer) {
    const n = new DataView(buffer).getUint32(0, true);
    const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, n)));
    this.midnight = Date.parse(head.night + "T00:00:00Z") / 1000;
    let at = 4 + n;
    for (const l of head.layers) {
      l.values = new Int8Array(buffer, at, l.shape.reduce((a, b) => a * b));
      at += l.values.length;
      this[l.name] = l;
    }
  }

  at(layer, step, lat, lon) {
    const [ny, nx] = layer.shape.slice(-2), base = step * 2 * ny * nx;
    const y = (lat - layer.lat0) / layer.dlat, x = (((lon - layer.lon0) % 360 + 360) % 360) / layer.dlon;
    const y0 = Math.floor(y), x0 = Math.floor(x), ring = Math.abs(nx * layer.dlon - 360) < 1e-3;
    let u = 0, v = 0, total = 0;
    for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) {
      const yy = y0 + j, xx = ring ? (x0 + i) % nx : x0 + i;
      if (yy < 0 || yy >= ny || xx >= nx) continue;
      const k = base + yy * nx + xx, a = layer.values[k], b = layer.values[k + ny * nx];
      if (a === LAND || b === LAND) continue;
      const w = (1 - Math.abs(y - yy)) * (1 - Math.abs(x - (x0 + i)));
      u += a * w; v += b * w; total += w;
    }
    return total > 0.3 ? [u / total * layer.unit, v / total * layer.unit] : null;
  }

  covers(time) { const h = this.wind.hours; return time >= this.midnight + h[0] * 3600 && time <= this.midnight + h.at(-1) * 3600; }

  windAt(time, lat, lon) {
    const h = this.wind.hours, t = Math.max(h[0], Math.min(h.at(-1), (time - this.midnight) / 3600));
    let k = 0;
    while (k < h.length - 2 && t > h[k + 1]) k++;
    const f = (t - h[k]) / (h[k + 1] - h[k]);
    const a = this.at(this.wind, k, lat, lon), b = this.at(this.wind, k + 1, lat, lon);
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
  }
}
