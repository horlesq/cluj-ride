import { courts } from './details.js';
import { CAR } from './format.js';
import { Q } from './buildings.js';

// Things painted or laid on the streets. Runs once, in tools/cook.mjs; the result is stored in the tiles.
// paint strokes in metres: [across (right is plus), along]
const LETTER = { B: [[[-.28, -1.1], [-.28, 1.1], [.12, 1.1], [.27, .8], [.27, .35], [.1, .05], [-.28, .05]], [[.1, .05], [.29, -.25], [.29, -.8], [.12, -1.1], [-.28, -1.1]]], U: [[[-.28, 1.1], [-.28, -.75], [-.12, -1.1], [.12, -1.1], [.28, -.75], [.28, 1.1]]], S: [[[.28, .8], [.12, 1.1], [-.14, 1.1], [-.28, .75], [-.24, .35], [.22, -.3], [.28, -.75], [.12, -1.1], [-.14, -1.1], [-.28, -.8]]] };
const ARROW = { through: [[[[0, -2], [0, 1.1]]], [[-.32, 1.1], [.32, 1.1], [0, 2.1]]], right: [[[[0, -2], [0, .3], [.12, .75], [.42, .95]]], [[.4, .55], [.4, 1.4], [.95, .97]]], left: [[[[0, -2], [0, .3], [-.12, .75], [-.42, .95]]], [[-.4, .55], [-.4, 1.4], [-.95, .97]]] }; ARROW.slight_left = ARROW.left; ARROW.slight_right = ARROW.right;
const MAJOR = new Set(['primary', 'secondary', 'tertiary', 'trunk', 'motorway']);
class Rib {
  constructor(O) { this.O = O; this.p = []; this.c = []; this.i = []; this.n = 0; }
  v(x, y, z, c) { const O = this.O; this.p.push(Math.round((x - O[0]) * Q), Math.round((y - O[1]) * Q), Math.round((z - O[2]) * Q)); this.c.push(Math.round(c[0] * 255), Math.round(c[1] * 255), Math.round(c[2] * 255)); this.n++; }
  strip(pts, w, off, y, col) { // pts: [x, z]; keeps the width through corners
    const n = pts.length, base = this.n; if (n < 2) return;
    for (let k = 0; k < n; k++) {
      const [x, z] = pts[k], a = pts[Math.max(0, k - 1)], b = pts[Math.min(n - 1, k + 1)]; let tx = b[0] - a[0], tz = b[1] - a[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
      for (const s of [-1, 1]) { const o = off + s * w / 2, X = x - tz * o, Z = z + tx * o; this.v(X, y(X, Z, k), Z, col); }
    }
    for (let k = 0; k < n - 1; k++) { const a = base + 2 * k; this.i.push(a, a + 1, a + 2, a + 2, a + 1, a + 3); }
  }
  quad(a, b, c, d, col) { const o = this.n; for (const q of [a, b, c, d]) this.v(...q, col); this.i.push(o, o + 1, o + 2, o, o + 2, o + 3); }
  geo() { return this.n ? { p: this.p, c: this.c, i: this.i } : null; }
}
export function resample(p, step) {
  const out = [[p[0], p[1]]];
  for (let i = 2; i < p.length; i += 2) { const a = p[i - 2], b = p[i - 1], L = Math.hypot(p[i] - a, p[i + 1] - b), n = Math.max(1, Math.ceil(L / step)); for (let k = 1; k <= n; k++) out.push([a + (p[i] - a) * k / n, b + (p[i + 1] - b) * k / n]); }
  return out;
}

/** Lane lines, bike lanes and zebra crossings of one tile, and its rails. city = whole city, t = the tile, inT = is a point in it. */
export function markings(city, t, G, inT) {
  const W = [.86, .86, .83], RED = [.055, .2, .135], R = new Rib(t.O), rails = new Rib(t.O), y = (x, z) => G.at(x, z) + .035;
  const deg = city.deg, car = (e) => CAR.has(city.roads[e[2]].t);
  for (const e of t.edges) {
    const r = city.roads[e[2]]; if (!car(e) || r.ly < 0 || r.b && r.t !== 'service') continue; // bridges carry their own paint
    let pts = resample(r.p.slice(e[3] * 2, e[4] * 2 + 2), 2); const len = (pts.length - 1) * 2, cut = (n) => deg.get(n) > 2 ? r.w * .5 + 3.5 : 0; const a = cut(e[0]), b = cut(e[1]); let d = 0; const D = pts.map((p, i) => { if (i) d += Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]); return d; }); const pts0 = pts; pts = pts.filter((_, i) => D[i] >= a && D[i] <= d - b);
    if (pts.length < 3) continue; const dash = (off, on, gap) => { for (let i = 0; i + on < pts.length; i += on + gap) R.strip(pts.slice(i, i + on + 1), .12, off, y, W); };
    const gr = t.roads.some((o) => o.cg && CAR.has(o.t) && Math.hypot(o.p[0] - pts[0][0], o.p[1] - pts[0][1]) < 900); if (r.c & 1) { if (gr) R.strip(pts, 1.4, r.w / 2 - .85, y, RED); R.strip(pts, .1, r.w / 2 - 1.6, y, W); } if (r.c & 2) { if (gr) R.strip(pts, 1.4, -(r.w / 2 - .85), y, RED); R.strip(pts, .1, -(r.w / 2 - 1.6), y, W); }
    const lanes = r.l || (MAJOR.has(r.t) ? 2 : 0); if (!MAJOR.has(r.t) && !(r.t === 'residential' && r.w > 7.5)) continue;
    if (!r.o) { if (lanes >= 4) { R.strip(pts, .12, -.13, y, W); R.strip(pts, .12, .13, y, W); } else dash(0, 1, 2); }
    const lw = r.w / Math.max(1, lanes); for (let k = 1; k < lanes; k++) { const off = -r.w / 2 + r.w * k / lanes, bus = r.bl & 1 && k === lanes - 1 || r.bl & 2 && k === 1; if (bus) R.strip(pts, .22, off, y, W); else if (Math.abs(off) > .4 || r.o) dash(off, 1, 2); }
    // on the lane itself: BUS, and the arrows before a junction. at(d, off, back) = a frame on the lane d metres from its start (or end), looking along the traffic
    const at = (d, off, back) => { const L = D[D.length - 1], q = back ? d : L - d; let k = 1; while (k < pts0.length - 1 && D[k] < q) k++; const u = pts0[k - 1], v = pts0[k], l = Math.hypot(v[0] - u[0], v[1] - u[1]) || 1, t = Math.min(1, Math.max(0, (q - D[k - 1]) / (D[k] - D[k - 1] || 1))), s = back ? -1 : 1, dx = (v[0] - u[0]) / l, dz = (v[1] - u[1]) / l, x = u[0] + (v[0] - u[0]) * t - dz * off, z = u[1] + (v[1] - u[1]) * t + dx * off; return (a, b) => [x + (dx * b - dz * a) * s, z + (dz * b + dx * a) * s]; }, draw = (f, S, w) => { for (const l of S) R.strip(l.map((p) => f(...p)), w, 0, y, W); };
    if (r.bl) for (const [bit, back] of [[1, false], [2, true]]) if (r.bl & bit) { const off = (back ? -1 : 1) * (r.w / 2 - lw / 2); for (let d = 16; d < D[D.length - 1] - 8; d += 42) { const f = at(d, off, back); [['B', -.85], ['U', 0], ['S', .85]].forEach(([c, u]) => draw((a, b) => f(a + u, b), LETTER[c], .15)); } }
    for (const [turn, back, end] of [[r.tf, false, e[4] === r.p.length / 2 - 1], [r.tb, true, e[3] === 0]]) { if (!turn || !end || D[D.length - 1] < 14) continue; const T = turn.split('|'), n = T.length; T.forEach((q, i) => { const o = r.o ? -r.w / 2 + lw * (i + .5) : lw * (i + .5), off = back ? -o : o; if (Math.abs(off) > r.w / 2) return; for (const d of [cut(back ? e[0] : e[1]) + 5, cut(back ? e[0] : e[1]) + 26]) if (d < D[D.length - 1] - 6) { const f = at(d, off, back); for (const k of q.split(';')) { const S = ARROW[k]; if (!S) continue; draw(f, S[0], .15); const [p1, p2, p3] = S[1].map((p) => f(...p)); R.quad([p1[0], y(...p1), p1[1]], [p2[0], y(...p2), p2[1]], [p3[0], y(...p3), p3[1]], [p3[0], y(...p3), p3[1]], W); } } }); }
    // stop line in front of traffic lights
  }
  for (const [x, z, a, w, , red] of t.props.crossing) { const ax = Math.cos(a), az = Math.sin(a); if (red) for (let o = -w / 2 + .95; o <= w / 2 - .6; o += 1) { const cx = x - az * o, cz = z + ax * o; R.strip([[cx - ax * 1.6, cz - az * 1.6], [cx, cz], [cx + ax * 1.6, cz + az * 1.6]], .48, 0, y, [.42, .035, .03]); } for (let o = -w / 2 + .45; o <= w / 2 - .4; o += 1) { const cx = x - az * o, cz = z + ax * o; R.strip([[cx - ax * 1.6, cz - az * 1.6], [cx, cz], [cx + ax * 1.6, cz + az * 1.6]], .5, 0, y, W); } }
  for (const r of t.roads) if (r.t === 'tram' || r.t === 'rail') { const p = resample(r.p, 3), part = []; const flush = () => { if (part.length > 1 && r.t === 'rail') { rails.strip(part, 3.1, 0, (x, z) => G.at(x, z) + .03, [.2, .185, .165]); let k = 0; for (let i = 1; i < part.length; i++) for (let j = 0; j < 2; j++, k++) { const [a, b] = [part[i - 1], part[i]], u = (j + .5) / 2, L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, x = a[0] + (b[0] - a[0]) * u, z = a[1] + (b[1] - a[1]) * u, w = .16 / L; rails.strip([[x - (b[0] - a[0]) * w, z - (b[1] - a[1]) * w], [x + (b[0] - a[0]) * w, z + (b[1] - a[1]) * w]], 2.5, 0, (X, Z) => G.at(X, Z) + .04, [.3, .28, .25]); } } if (part.length > 1) for (const o of [-.72, .72]) rails.strip(part, .08, o, (x, z) => G.at(x, z) + (r.t === 'rail' ? .09 : .05), [.5, .48, .45]); part.length = 0; }; for (const q of p) { part.push(q); if (!inT(...q)) flush(), part.push(q); } flush(); }
  courts(t, G, R, y);
  return { paint: R.geo(), rails: rails.geo() };
}

/** Bridges that start in this tile (mesh) and all that touch it (decks to ride on). */
export function bridges(t, G, inT) {
  const R = new Rib(t.O), decks = [], ASPH = [.095, .095, .1], CONC = [.42, .4, .37], IRON = [.03, .045, .04], RED = [.06, .2, .14];
  for (const r of t.roads) {
    if (!r.b) continue; const p = resample(r.p, 4), n = p.length, hw = r.w / 2, y = (k) => r.b[0] + (r.b[1] - r.b[0]) * k / (n - 1) + .06, top = r.t === 'cycleway' ? (r.cg ? RED : ASPH) : CAR.has(r.t) ? ASPH : CONC;
    decks.push({ w: r.w + .4, pts: p.map(([x, z], k) => [+x.toFixed(2), +y(k).toFixed(2), +z.toFixed(2)]) }); if (!inT(...p[0])) continue; R.strip(p, r.w, 0, (x, z, k) => y(k), top); const side = [[], []];
    for (let k = 0; k < n; k++) { const a = p[Math.max(0, k - 1)], b = p[Math.min(n - 1, k + 1)]; let tx = b[0] - a[0], tz = b[1] - a[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; [-1, 1].forEach((s, i) => side[i].push([p[k][0] - tz * hw * s, y(k), p[k][1] + tx * hw * s])); }
    if (CAR.has(r.t)) { for (const s of [-1, 1]) R.strip(p, .22, s * (hw - .16), (x, z, k) => y(k) + .03, CONC); if (r.w > 5.4 && MAJOR.has(r.t)) { const q = resample(r.p, 1.5), Y = (k) => r.b[0] + (r.b[1] - r.b[0]) * k / (q.length - 1) + .1, L = Math.max(2, r.l || 2); for (let n = 1; n < L; n++) { const off = -hw + r.w * n / L; for (let i = 0; i + 1 < q.length; i += Math.abs(off) < .3 && !r.o && L > 2 ? 1 : 3) R.strip(q.slice(i, i + 2), .13, off, (x, z, k) => Y(i + k), [.8, .8, .77]); } } }
    const beside = (q) => t.roads.some((o) => { if (o === r || !o.b) return false; for (let i = 2; i < o.p.length; i += 2) { const a = o.p[i - 2], b = o.p[i - 1], dx = o.p[i] - a, dz = o.p[i + 1] - b, u = Math.min(1, Math.max(0, ((q[0] - a) * dx + (q[1] - b) * dz) / (dx * dx + dz * dz || 1))); if (Math.hypot(a + dx * u - q[0], b + dz * u - q[1]) < o.w / 2 + 1.1) return true; } return false; }); // another lane or pavement of the same bridge goes on here: no railing in between
    const over = p.some(([x, z], k) => y(k) - G.at(x, z) > 1.2), up = (q, d) => [q[0], q[1] + d, q[2]];
    for (const [si, s] of side.entries()) for (let k = 0; k < n - 1; k++) { const a = s[k], b = s[k + 1], ux = (b[0] - a[0]), uz = (b[2] - a[2]), ul = (Math.hypot(ux, uz) || 1) * (si ? 1 : -1), mid = [(a[0] + b[0]) / 2 - uz / ul * .5, (a[2] + b[2]) / 2 + ux / ul * .5]; R.quad(up(a, .12), up(b, .12), up(b, -.7), up(a, -.7), CONC); if (!over || r.t === 'service' && r.w < 4 || beside(mid)) continue; R.quad(up(a, 1.02), up(b, 1.02), up(b, 1.1), up(a, 1.1), IRON); R.quad(up(a, .55), up(b, .55), up(b, .59), up(a, .59), IRON); const L = Math.hypot(b[0] - a[0], b[2] - a[2]), m = Math.max(1, Math.round(L / .5)); for (let i = 0; i < m; i++) { const t = i / m, u = t + .05 / L, q = (v) => [a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v, a[2] + (b[2] - a[2]) * v]; R.quad(up(q(t), .1), up(q(u), .1), up(q(u), 1.05), up(q(t), 1.05), IRON); } }
    for (let k = 0; k < n - 1; k++) R.quad(up(side[0][k], -.7), up(side[0][k + 1], -.7), up(side[1][k + 1], -.7), up(side[1][k], -.7), CONC);
  }
  return { mesh: R.geo(), decks };
}

