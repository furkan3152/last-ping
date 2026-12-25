// A local chart around one last ping, drawn the way nautical charts are: graduated frame, buff land,
// slanted lettering for the sea, and blue tints that get deeper where the object most likely is.
import { field, atSea, answered } from "./area.js";
import { json } from "./bytes.js";

const NS = "http://www.w3.org/2000/svg";
const KM_PER_DEGREE = 111.195, FRAME = 13;
const STEPS = [0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300, 600];           // minutes of arc

export function el(name, attrs = {}, ...children) {
  const e = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) e.setAttribute(k, v);
  e.append(...children);
  return e;
}

export const outline = points => "M" + points.map(([a, b]) => `${a.toFixed(1)} ${b.toFixed(1)}`).join("L");

const pen = document.createElement("canvas").getContext("2d");
export function widthOf(text, font) {
  pen.font = `${font} Archivo, Arial, sans-serif`;
  return pen.measureText(text).width;
}

const wrap = v => ((v + 180) % 360 + 360) % 360 - 180;
const day = t => new Date(t * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
export const clock = t => new Date(t * 1000).toISOString().slice(11, 16);

function seaName(lat, lon) {
  if (lat < -60) return "Southern Ocean";
  if (lat > 66) return "Arctic Ocean";
  if (lat > 30 && lat < 46 && lon > -5.5 && lon < 36.5) return lat > 40.8 && lon > 27.5 ? "Black Sea" : "Mediterranean Sea";
  if (lat > 18 && lat < 31 && lon > -98 && lon < -81.5) return "Gulf of Mexico";
  if (lat > 9 && lat < 19 && lon > -84 && lon < -61) return "Caribbean Sea";
  if (lat < 30 && lon > 20 && (lon < 100 || (lon < 147 && lat < -10))) return "Indian Ocean";
  const west = lat > 31 ? -90 : lat > 18 ? -98 : lat > 8 ? -84 : -70;
  return `${lat < 0 ? "South" : "North"} ${lon > west && lon < 20 ? "Atlantic" : "Pacific"} Ocean`;
}

// The coast around a place as a path in km: east to the right, south down.
export function coastline(land, lat, lon) {
  const parts = [], span = 25, de = KM_PER_DEGREE * Math.cos(lat * Math.PI / 180), dn = KM_PER_DEGREE;
  for (const poly of land) {
    const [w, s, e, n] = poly.box;
    if (n < lat - span || s > lat + span) continue;
    if (e - w < 300 && Math.min(Math.abs(wrap(w - lon)), Math.abs(wrap(e - lon))) > span && !(wrap(w - lon) < 0 && wrap(e - lon) > 0)) continue;
    for (const ring of poly.rings) {
      let x = ring[0][0] - lon, before = ring[0][0], [west, east] = [x, x];
      const way = ring.map(([a, b]) => {
        x += wrap(a - before); before = a;
        west = Math.min(west, x); east = Math.max(east, x);
        return [x, b - lat];
      });
      if (east - west > 359) way.push([x, -90 - lat], [way[0][0], -90 - lat]);                 // Antarctica goes all the way round, its land ends at the pole
      // The outline of Europe, Asia and Africa begins at 180 degrees west and so runs past Portugal a whole turn away. Each outline is drawn where it
      // comes near the place, and Antarctica on both sides of it.
      for (let turn = Math.ceil((-span - east) / 360) * 360; west + turn < span; turn += 360) {
        parts.push("M" + way.map(([a, b]) => `${((a + turn) * de).toFixed(1)} ${(-b * dn).toFixed(1)}`).join("L") + "Z");
      }
    }
  }
  return parts.join("");
}

// Which cells of a grid lie on land? Painted with the coast of the chart.
export function onLand(coast, { west, north, cell, size }) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const g = canvas.getContext("2d", { willReadFrequently: true });
  g.setTransform(1 / cell, 0, 0, 1 / cell, -west / cell, north / cell);
  g.fill(coast);
  const { data } = g.getImageData(0, 0, size, size);
  return Uint8Array.from({ length: size * size }, (_, k) => data[4 * k + 3] > 127);
}

export class SeaChart {
  // `left`: how much of the chart something else covers there. `bare`: a small picture without the names of the sea and the degrees.
  constructor(box, { land = null, focus = [0.5, 0.5], onTap = null, left = () => 0, bare = false } = {}) {
    Object.assign(this, { box, land, focus, onTap, left, bare });
    this.svg = el("svg", { class: "seachart", role: "img" });
    box.append(this.svg);
    this.svg.addEventListener("click", e => {
      if (!this.onTap || !this.k) return;
      const r = this.svg.getBoundingClientRect();
      this.onTap([this.ex(e.clientX - r.left), this.ny(e.clientY - r.top)]);
    });
    new ResizeObserver(() => this.scene && this.draw()).observe(box);
    new IntersectionObserver((seen, watch) => {                              // a photograph is only loaded when the reader comes near it
      if (!seen.some(e => e.isIntersecting)) return;
      this.near = true; watch.disconnect();
      for (const e of this.svg.querySelectorAll("image")) e.setAttribute("href", e.dataset.src);
    }, { rootMargin: "1000px" }).observe(box);
  }

  // scene: { lat, lon, time, track, reach, map, field, truth, guess, likely, wind, ping, label, photo, zoom }
  show(scene) {
    if (!this.scene || scene.lat !== this.scene.lat || scene.lon !== this.scene.lon) {
      this.coast = this.land ? coastline(this.land, scene.lat, scene.lon) : "";
      this.ground = new Path2D(this.coast);
    }
    this.scene = scene;
    this.draw();
  }

  shores(land) {                                             // the coast may come later than the first question
    const scene = this.scene;
    Object.assign(this, { land, scene: null });
    if (scene) this.show(scene);
  }

  x(e) { return this.cx + e * this.k; }
  y(n) { return this.cy - n * this.k; }
  X(lon) { return this.x((lon - this.scene.lon) * this.degree[0]); }          // near the last ping, where the chart is as good as linear in degrees
  Y(lat) { return this.y((lat - this.scene.lat) * this.degree[1]); }
  ex(x) { return (x - this.cx) / this.k; }
  ny(y) { return (this.cy - y) / this.k; }

  draw() {
    const { scene: s, svg } = this;
    const W = this.box.clientWidth, H = this.box.clientHeight;
    if (W < 120 || H < 120) return;
    const [fx, fy] = typeof this.focus === "function" ? this.focus(W, H) : this.focus;
    this.k = s.zoom ? s.zoom(W, H) : (Math.min(W * Math.min(fx, 1 - fx), H * Math.min(fy, 1 - fy)) - FRAME - 6) / s.reach;         // pixels per km
    [this.cx, this.cy] = [W * fx, H * fy];
    this.degree = [KM_PER_DEGREE * Math.cos(s.lat * Math.PI / 180), KM_PER_DEGREE];       // km per degree east, north
    const id = this.id ??= "c" + Math.random().toString(36).slice(2, 8);
    if (s.wind) this.corner = this.freeCorner(W, H);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("aria-label", s.label ?? "Chart of the last known track");
    svg.classList.toggle("over", !!s.photo);
    const inner = el("clipPath", { id }, el("rect", { x: FRAME, y: FRAME, width: W - 2 * FRAME, height: H - 2 * FRAME }));
    const sea = el("g", { "clip-path": `url(#${id})` });
    svg.replaceChildren(el("defs", {}, inner), sea, this.frame(W, H));
    const f = s.map && answered(s.map) ? s.field ?? field(s.map) : null;
    const dry = f ? f.dry ?? atSea(f, onLand(this.ground, f)).dry : 0;
    const layers = [this.shore(), ...s.photo ? [this.photograph(W, H)] : []];
    if (f) {
      const [rings, note] = this.tints(f);
      layers.splice(s.photo ? 2 : !f.land && dry > 0.7 ? 1 : 0, 0, rings);           // the land covers the search area, unless the coast must be wrong
      layers.push(note);
    }
    sea.append(this.grid(W, H), ...layers, ...this.bare ? [] : [this.name(W, H)]);
    if (s.likely) sea.append(el("path", { d: "M" + s.likely.map(([e, n]) => `${this.x(e).toFixed(1)} ${this.y(n).toFixed(1)}`).join("L"), class: "likely" }));
    const [name, ninety] = [".sea-name", ".tints text"].map(what => svg.querySelector(what)), [a, b] = [name, ninety].map(e => e?.getBoundingClientRect());
    if (a && b && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) name.remove();                  // the chart is read for the area, not for the name of the sea
    const scale = this.scale(W, H), at = svg.getBoundingClientRect();
    sea.append(scale, ...s.wind ? [this.rose()] : []);
    this.taken = [...svg.querySelectorAll(".degree, .sea-name, .tints text, .scale, .rose")].map(e => e.getBoundingClientRect()).map(r => [r.left - at.left, r.top - at.top, r.right - at.left, r.bottom - at.top]);
    for (const [e, n] of [[0, 0], s.truth, s.guess].filter(Boolean)) this.taken.push([this.x(e) - 9, this.y(n) - 9, this.x(e) + 9, this.y(n) + 9]);
    if (f && this.heart.length) this.taken.push([this.heart[0], this.heart[2], this.heart[1], this.heart[3]]);
    const ping = this.pings(), truth = s.truth ? this.found() : "", guess = s.guess ? this.guessed() : "";              // the marks are named first, the dates get the room that is left
    scale.before(this.way(), ping, guess, truth);
  }

  // --- the paper ---------------------------------------------------------------------------

  ticks(axis, from, to) {                                    // minutes of arc between two km values
    const deg = this.degree[axis], zero = axis ? this.scene.lat : this.scene.lon, px = deg / 60 * this.k;
    const step = STEPS.find(m => m * px >= 11) ?? 600, label = STEPS.find(m => m >= step && m % step === 0 && m * px >= 120) ?? step * 2;
    const out = [];
    for (let m = Math.ceil((zero + from / deg) * 60 / step) * step; m <= (zero + to / deg) * 60; m += step) {
      out.push({ m, km: (m / 60 - zero) * deg, dark: Math.round(m / step) % 2 === 0, label: Math.abs(m / label - Math.round(m / label)) < 1e-6 });
    }
    return { out, step: step / 60 * deg };
  }

  frame(W, H) {
    const g = el("g", { class: "frame" });
    const a = FRAME - 5, b = 5;
    const text = (m, pos, neg) => {
      const v = Math.abs(m) + 1e-6, d = Math.floor(v / 60), r = Math.floor(v % 60);
      return `${d}°${String(r).padStart(2, "0")}′${m < 0 ? neg : pos}`;
    };
    for (const top of [true, false]) {
      const { out, step } = this.ticks(0, this.ex(FRAME), this.ex(W - FRAME));
      const y = top ? a : H - FRAME;
      for (const t of out) {
        const x = this.x(t.km), end = Math.min(this.x(t.km + step), W - FRAME);
        if (t.dark && end > x) g.append(el("rect", { x, y, width: end - x, height: b, class: "bar" }));
        if (t.label && !top && !this.bare && x > 60 && x < W - 60) {
          g.append(el("text", { x, y: H - FRAME - 6, class: "degree", "text-anchor": "middle" }, text(wrap(t.m / 60) * 60, "E", "W")));
        }
      }
    }
    for (const left of [true, false]) {
      const { out, step } = this.ticks(1, this.ny(H - FRAME), this.ny(FRAME));
      const x = left ? a : W - FRAME;
      for (const t of out) {
        const y = this.y(t.km), end = Math.max(this.y(t.km + step), FRAME);
        if (t.dark && y > end) g.append(el("rect", { x, y: end, width: b, height: y - end, class: "bar" }));
        if (t.label && !left && !this.bare && y > 60 && y < H - 40 && !(this.scene.wind && this.corner[0] > W / 2 && Math.abs(y - this.corner[1] - 8) < 60)) {
          g.append(el("text", { x: W - FRAME - 6, y: y + 4, class: "degree", "text-anchor": "end" }, text(t.m, "N", "S")));
        }
      }
    }
    g.append(el("rect", { x: a, y: a, width: W - 2 * a, height: H - 2 * a, class: "line" }),
      el("rect", { x: FRAME, y: FRAME, width: W - 2 * FRAME, height: H - 2 * FRAME, class: "line" }));
    return g;
  }

  grid(W, H) {
    const g = el("g", { class: "grid" });
    for (const t of this.ticks(0, this.ex(0), this.ex(W)).out) if (t.label) g.append(el("line", { x1: this.x(t.km), x2: this.x(t.km), y1: 0, y2: H }));
    for (const t of this.ticks(1, this.ny(H), this.ny(0)).out) if (t.label) g.append(el("line", { y1: this.y(t.km), y2: this.y(t.km), x1: 0, x2: W }));
    return g;
  }

  shore() {
    return el("g", { transform: `translate(${this.cx} ${this.cy}) scale(${this.k})` }, el("path", { d: this.coast, class: "land" }));
  }

  // A photograph from space, linear in longitude and latitude like the chart. `edge`: the longitude where it ends, for each latitude. There the chart goes on.
  photograph(W, H) {
    const { src, box: [w, s, e, n], edge } = this.scene.photo(W), id = this.id + "p", grid = this.grid(W, H);
    grid.setAttribute("class", "grid over");
    const seam = edge && Array.from({ length: 13 }, (_, i) => s + (n - s) * i / 12).map(lat => [this.X(edge(lat)), this.Y(lat)]), [x, y, x2, y2] = [this.X(w), this.Y(n), this.X(e), this.Y(s)];
    const seen = seam ? `${outline(seam)}L${x.toFixed(1)} ${y.toFixed(1)}L${x.toFixed(1)} ${y2.toFixed(1)}Z` : `M${x} ${y}H${x2}V${y2}H${x}Z`;
    return el("g", {}, el("clipPath", { id }, el("path", { d: seen })),
      el("g", { "clip-path": `url(#${id})` }, el("image", { "data-src": src, ...this.near && { href: src }, x, y, width: x2 - x, height: y2 - y, preserveAspectRatio: "none" }), grid), ...seam ? [el("path", { d: outline(seam), class: "seam" })] : []);
  }

  name(W, H) {
    if (this.scene.photo) return "";                                       // the photograph shows what is there
    return el("text", { x: W * (W > 700 ? 0.72 : 0.5), y: this.scene.wind && W < 700 && this.corner[1] > H / 2 ? FRAME + 34 : H - FRAME - (W < 420 && innerWidth > 900 ? 62 : 40), class: "sea-name", "text-anchor": "middle" }, seaName(this.scene.lat, this.scene.lon));
  }

  scale(W, H) {
    const room = Math.min(W * 0.3, 150) / this.k, unit = [1, 2, 5, 10, 20, 50, 100, 200, 500].filter(v => v <= room).at(-1) ?? 1;
    const left = Math.max(FRAME + 14, this.left() + 20);     // beside what covers the left corner
    const g = el("g", { class: "scale", transform: `translate(${left} ${H - FRAME - 30})` }, ...this.scene.photo ? [el("rect", { x: -8, y: -21, width: unit * this.k + 16, height: 32, class: "under" })] : []);
    for (let i = 0; i < 4; i++) g.append(el("rect", { x: i * unit / 4 * this.k, y: 0, width: unit / 4 * this.k, height: 4, class: i % 2 ? "bar" : "gap" }));
    g.append(el("text", { x: 0, y: -6 }, `${unit} km`));
    return g;
  }

  freeCorner(W, H) {                                          // the corner of the chart where the wind hides the least
    const right = W - FRAME - 48, top = FRAME + 48, low = H - FRAME - 76;
    const free = W > 900 ? [[right, top], [right, low]] : [[right, top], [right, low], [FRAME + 48, top]];
    const s = this.scene, busy = [...s.track.map(p => [p[1], p[2]]), ...(s.map ?? []).map(m => [m[1], m[2]]), ...(s.truth ? [s.truth] : [])];
    const near = ([x, y]) => busy.filter(([e, n]) => Math.abs(this.x(e) - x) < 80 && Math.abs(this.y(n) - y) < 72).length;
    return free.map(c => [near(c), c]).sort((a, b) => a[0] - b[0])[0][1];
  }

  rose() {
    const [u, v] = this.scene.wind, speed = Math.hypot(u, v), r = 24;
    const turn = Math.atan2(u, v) * 180 / Math.PI;
    const g = el("g", { class: "rose", transform: `translate(${this.corner})` });
    for (let a = 0; a < 360; a += 30) g.append(el("line", { x1: 0, y1: -r, x2: 0, y2: -r - (a % 90 ? 3 : 6), transform: `rotate(${a})` }));
    g.append(el("circle", { r }), el("path", { d: "M0 15V-15M-5 -8L0 -16L5 -8", class: "arrow", transform: `rotate(${turn})` }),
      el("text", { y: r + 20, "text-anchor": "middle" }, `wind ${speed.toFixed(0)} m/s`));
    return g;
  }

  // --- what happened --------------------------------------------------------------------------

  // A label stands beside its mark, on the side it asks for. If the frame would cut it there or something else is written there, it goes to the other side,
  // then below or above the mark. A small one, a date, is left out rather than moved away from its mark.
  label(x, y, text, left, small = false) {
    const [size, away] = small ? [12.5, 8] : [14, 14], w = widthOf(text, small ? "italic 400 12.5px" : "600 14px"), edge = Math.max(FRAME, this.left());
    const low = y + Math.round(size / 3), beside = dy => [["end", -away, dy], ["start", away, dy]].sort((a, b) => ((b[0] === "end") - (a[0] === "end")) * (left ? 1 : -1));
    const box = ([anchor, dx, dy]) => { const a = x + dx - w * ["start", "middle", "end"].indexOf(anchor) / 2, b = low + dy; return [a, b - 0.9 * size, a + w, b + 0.25 * size]; };
    const whole = ([a, b, c, d]) => a > edge + 2 && c < this.box.clientWidth - FRAME - 2 && b > FRAME && d < this.box.clientHeight - FRAME;
    const free = ([a, b, c, d]) => !this.taken.some(([e, f, g, h]) => a < g + 2 && e < c + 2 && b < h && f < d);          // slanted letters lean out on both sides
    const all = small ? beside(0) : [...beside(0), ["middle", 0, 23], ["middle", 0, -19], ...[-17, 17, -34, 34].flatMap(beside)], at = all.find(p => whole(box(p)) && free(box(p))) ?? (small ? null : all.find(p => whole(box(p))) ?? all[0]);
    if (!at) return "";
    this.taken.push(box(at));
    return el("text", { x: x + at[1], y: low + at[2], "text-anchor": at[0] }, text);
  }

  way() {
    const g = el("g", { class: "way" }), { track, time } = this.scene;
    let old = "", fresh = "", gap = "";
    for (let i = track.length - 1; i > 0; i--) {
      const [a, b] = [track[i], track[i - 1]];
      const line = `M${this.x(a[1]).toFixed(1)} ${this.y(a[2]).toFixed(1)}L${this.x(b[1]).toFixed(1)} ${this.y(b[2]).toFixed(1)}`;
      if (b[0] - a[0] > 1) gap += line; else if (a[0] < -72) old += line; else fresh += line;
    }
    if (this.scene.photo) g.append(el("path", { d: old + gap + fresh, class: "halo" }));
    g.append(el("path", { d: old, class: "old" }), el("path", { d: gap, class: "hole" }), el("path", { d: fresh }));
    for (const [h, e, n] of track) if (h && h % 24 === 0) this.taken.push([this.x(e) - 4, this.y(n) - 4, this.x(e) + 4, this.y(n) + 4]);                 // no date is written over the dot of another day
    for (const [h, e, n] of track) {
      if (h === 0 || h % 24) continue;
      const x = this.x(e), y = this.y(n);
      g.append(el("circle", { cx: x, cy: y, r: 2.6 }), this.label(x, y, day(time + h * 3600), e <= 0, true));
    }
    return g;
  }

  pings() {
    const x = this.x(0), y = this.y(0), g = el("g", { class: "ping" });
    if (this.scene.ping) g.append(el("circle", { cx: x, cy: y, r: 9, class: "ring" }), el("circle", { cx: x, cy: y, r: 9, class: "ring second" }));
    const left = (this.scene.track.find(p => p[0] === -12)?.[1] ?? -1) > 0;
    g.append(el("circle", { cx: x, cy: y, r: 9 }), el("circle", { cx: x, cy: y, r: 4, class: "dot" }));
    if (!this.scene.map) g.append(this.label(x, y, `last ping ${clock(this.scene.time)}`, left));
    return g;
  }

  // Every ring of a field as a path on the chart, and the points of its outline.
  rings(f) {
    const make = d3.contours().size([f.size, f.size]).smooth(true), at = ([a, b]) => [this.x(f.west) + a * f.cell * this.k, this.y(f.north) + b * f.cell * this.k];
    return f.levels.map(level => { const shape = make.contour(f.values, level).coordinates.map(poly => poly.map(ring => ring.map(at))); return { d: shape.flat().map(ring => outline(ring) + "Z").join(""), points: shape[0]?.[0] ?? [] }; });
  }

  tints(f) {
    const g = el("g", { class: "tints" }), rings = this.rings(f), { points } = rings.at(-1);
    rings.forEach(({ d }, i) => g.prepend(el("path", { d, class: `tint t${i}` })));
    this.heart = [0, 1].map(c => rings[0].points.map(p => p[c])).flatMap((v, c) => v.length ? [Math.min(...v), Math.max(...v)] : []);                    // where the darkest water lies: no name covers it if there is room elsewhere
    if (!points.length) return [g, ""];
    const end = side => points.reduce((a, b) => side * b[1] > side * a[1] ? b : a), above = end(-1), below = end(1);          // written above the ring, or below it if the track comes in from above
    const crossed = this.scene.track.some(([, e, n]) => Math.abs(this.x(e) - above[0]) < 24 && Math.abs(this.y(n) - above[1] + 10) < 12);
    const [x, y] = crossed ? [below[0], below[1] + 15] : [above[0], above[1] - 6];
    return [g, el("g", { class: "tints" }, el("text", { x, y, "text-anchor": "middle" }, "90%"))];
  }

  found() {
    const [e, n] = this.scene.truth, x = this.x(e), y = this.y(n), [me] = this.scene.map ? this.scene.map[0].slice(1, 2) : [0];
    return el("g", { class: "found" }, el("circle", { cx: x, cy: y, r: 8 }), el("circle", { cx: x, cy: y, r: 2.5, class: "dot" }), this.label(x, y, this.bare ? "found" : "it was here", e < me));
  }

  guessed() {
    const [e, n] = this.scene.guess, x = this.x(e), y = this.y(n), g = el("g", { class: "guess" });
    const cross = `M${x - 7} ${y - 7}L${x + 7} ${y + 7}M${x + 7} ${y - 7}L${x - 7} ${y + 7}`, line = this.scene.truth ? `M${x} ${y}L${this.x(this.scene.truth[0])} ${this.y(this.scene.truth[1])}` : "";
    g.append(el("path", { d: line + cross, class: "halo" }), el("path", { d: line, class: "apart" }), el("path", { d: cross }), this.label(x, y, "your guess", this.scene.truth && e < this.scene.truth[0]));
    return g;
  }
}

export async function loadLand(url) {
  const topo = await json(url);
  const shapes = topojson.feature(topo, topo.objects.land);
  const polys = (shapes.features ?? [shapes]).flatMap(f => f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates);
  return polys.map(rings => {
    const xs = rings[0].map(p => p[0]), ys = rings[0].map(p => p[1]);
    const min = a => a.reduce((p, v) => Math.min(p, v)), max = a => a.reduce((p, v) => Math.max(p, v));
    return { rings, box: [min(xs), min(ys), max(xs), max(ys)] };
  });
}

