// The story's buoy on photographs from space: the opening picture with its whole way, and the photographs under the first two questions.
import { answered, field } from "./area.js";
import { SeaChart, el, outline } from "./seachart.js";

// NASA's satellite Suomi NPP took them, linear in longitude and latitude, and so is the chart. NASA joins each day's picture from several passes. On 6 December 2024
// the pass of 14:18 to 14:24 UTC ends at this longitude, measured in the picture, and there we go on with a chart.
const edge = lat => { const y = (56.4 - lat) * 0.22; return -34 + (2546 + 354.302 * y - 21.8258 * y * y) / 139.344; };
const photo = (wide, tall, more) => W => ({ ...more, ...W < 520 ? tall : wide });
const STORM = photo({ src: "pictures/storm.webp", box: [-19.403, 46.7, -11.2003, 52.7] }, { src: "pictures/storm-phone.webp", box: [-17.3003, 47.1, -11.0998, 53.6] }, { edge });
export const LAST = photo({ src: "pictures/last-ping.webp", box: [-21.7003, 48.1, -11.4987, 52.6] }, { src: "pictures/last-ping-phone.webp", box: [-16.8987, 47.7, -11.2992, 53] }, { edge });
export const BEFORE = photo({ src: "pictures/before.webp", box: [-23.4, 47.4, -11.1984, 52] }, { src: "pictures/before-phone.webp", box: [-18.7998, 47, -11.9997, 52.4] }, {});
const PLACE = [48.975, -16.35], FRAME = 13, wide = matchMedia("(min-width: 75em)");                   // where the buoy was tied to the sea floor

export class Storm extends SeaChart {
  // The width of the chart decides how much sea it shows: from the buoy's place to the coast of Ireland, and on a wide screen to the end of the Celtic Sea.
  constructor(box, options = {}) { super(box, { focus: (W, H) => this.wide ? [0.44, Math.min(0.46, 0.23 * W / H)] : [0.42, 0.42], ...options }); }
  get wide() { return wide.matches; }                                        // as in style.css: there the title stands on the open sea at the right
  show(scene) { super.show({ ...scene, photo: STORM, zoom: (W, H) => this.wide ? 0.56 * W / 526 : Math.min(W / 629, H / 400) }); }

  draw() {
    super.draw();
    const at = [...this.svg.querySelectorAll(".slip, .scale")].map(e => e.getBoundingClientRect());                    // no degrees under a paper label or beside the scale
    for (const e of this.svg.querySelectorAll(".degree")) { const r = e.getBoundingClientRect(); if (at.some(b => r.left < b.right + 6 && b.left - 6 < r.right && r.top < b.bottom + 3 && b.top - 3 < r.bottom)) e.remove(); }
    if (this.box.clientWidth < 375) this.svg.querySelector(".scale").remove();                              // there it would lie under the label of the storm
  }

  scale(W, H) {                                                              // on the paper, not on the photograph
    const g = super.scale(W, H), long = [...g.querySelectorAll(".bar, .gap")].reduce((s, r) => s + +r.getAttribute("width"), 0);
    g.setAttribute("transform", `translate(${W - FRAME - 16 - long} ${H - FRAME - 30})`);
    return g;
  }

  name() {
    const right = this.box.clientWidth - FRAME - 7, [x, anchor] = this.X(-8.4) + 60 < right ? [this.X(-8.4), "middle"] : [right, "end"];
    return el("text", { x, y: Math.max(FRAME + 19, (FRAME + this.Y(51.8)) / 2 + 7), class: "land-name", "text-anchor": anchor }, "Ireland");
  }

  way() {
    const line = outline(this.scene.track.map(([, e, n]) => [this.x(e), this.y(n)])), x = this.X(PLACE[1]), y = this.Y(PLACE[0]);
    return el("g", {}, this.later(), el("g", { class: "drift" }, el("path", { d: line, class: "halo" }), el("path", { d: line }), el("circle", { cx: x, cy: y, r: 5 }),
      this.slip(this.wide ? x - 60 : FRAME + 8, Math.min(y + (this.wide ? 58 : 28), this.box.clientHeight - FRAME - 57), ["24 November 2024", "Storm Bert tears the buoy loose"])));
  }

  later() {                                                                  // the three areas that our file draws after the last ping
    const areas = el("g", { class: "later" });
    this.scene.maps.map((m, i) => [m, i]).reverse().filter(([m]) => answered(m)).forEach(([map, i]) => {
      const ring = this.rings(field(map, [0.9], 120)).at(-1), low = ring.points.reduce((a, b) => b[1] > a[1] ? b : a);
      areas.append(el("g", { style: `--n:${i}` }, el("path", { d: ring.d, class: "area" }), el("text", { x: low[0], y: low[1] - 7, "text-anchor": "middle" }, `${i + 1} day${i ? "s" : ""}`)));
    });
    return areas;
  }

  pings() {
    const x = this.x(0), y = this.y(0), g = el("g", { class: "ping" });
    for (const more of ["", " second"]) g.append(el("circle", { cx: x, cy: y, r: 9, class: "ring" + more }));
    g.append(el("circle", { cx: x, cy: y, r: 11, class: "white" }), el("circle", { cx: x, cy: y, r: 9 }), el("circle", { cx: x, cy: y, r: 4, class: "dot" }),
      this.wide ? this.slip(x - 18, y - 62, ["6 December 2024, 14:00 UTC", "Its last ping"], 1) : this.slip(x, y - 66, ["6 December 2024, 14:00 UTC", "Its last ping"], 0.5));
    return g;
  }

  slip(x, y, lines, ends = 0) {                                              // a paper label, as on a photograph. `ends`: how much of it lies left of x
    const g = el("g", { class: "slip" }), texts = lines.map((t, i) => el("text", i ? {} : { class: "when" }, t));
    this.svg.append(g); g.append(...texts);
    const w = Math.ceil(Math.max(...texts.map(t => t.getComputedTextLength()))) + 18, left = Math.min(Math.max(x - ends * w, FRAME + 8), this.box.clientWidth - FRAME - 8 - w);
    texts.forEach((t, i) => { t.setAttribute("x", left + 9); t.setAttribute("y", y + 18 * (i + 1)); });
    g.prepend(el("rect", { x: left, y, width: w, height: 45 }));
    return g;
  }
}
