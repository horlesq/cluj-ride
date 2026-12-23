// Reading the map files (tools/city.py: pack) and the ground of one tile. Plain JavaScript: used by the page, the tile worker and tools/cook.mjs.
export const CAR = new Set(['primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'residential', 'living_street', 'unclassified', 'service', 'motorway', 'motorway_link', 'trunk', 'trunk_link']);
/** street lamps in the evening: height of the light, reach forward, 0 big or 1 small glow, strength on the ground */
export const LAMPS = { lamp_new: [7.95, 1.88, 0, 1], lamp_old: [4.12, 0, 0, .62], pole_lamp: [7.35, 1.78, 0, .9], bulb: [5.72, 0, 1, .16], hut: [2.3, 1.5, 1, .4], xtree: [13.4, 0, 0, .5], wheel_stand: [11, 1.4, 0, .6] };
const T = { i2: Int16Array, u2: Uint16Array, u4: Uint32Array, u1: Uint8Array, i1: Int8Array, f4: Float32Array };
export function unpack(buf) {
  const n = new DataView(buf).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), base = 4 + n;
  for (const c of head.chunks) for (const k in c) if (Array.isArray(c[k]) && T[c[k][2]]) { const [o, len, t] = c[k]; c[k] = new T[t](buf, base + o, len); }
  return head;
}
/** city.bin -> roads with points in metres, nodes [x, z, y], edges [from, to, road, first, last, closed to bikes] */
export function decodeCity(c) {
  c.roads = c.roads.map(([q, w, t, n, cyc, s, o, l, b, ly, tw, sp, bl, tf, tb]) => { const p = new Float32Array(q.length); let x = 0, z = 0; for (let i = 0; i < q.length; i += 2) { x += q[i]; z += q[i + 1]; p[i] = x / 10; p[i + 1] = z / 10; } const r = { p, w, t, n: c.names[n], c: cyc, s, o, l, ly, tw, sp, bl, tf, tb }; if (b) r.b = b; return r; });
  const N = c.nodes, E = c.edges; c.nodes = []; for (let i = 0; i < N.length; i += 3) c.nodes.push([N[i] / 10, N[i + 1] / 10, N[i + 2] / 10]); c.edges = []; for (let i = 0; i < E.length; i += 6) c.edges.push(E.slice(i, i + 6)); return c;
}

export const STEP = 5, SURF = .8;
/** Ground of one tile. grid: h = heights in cm above O.y, one row and column of the neighbours included; surf = 2 bits per 0.8 m: 0 open ground, 1 road, 2 pavement. */
export class TileGround {
  constructor(O, size, h, surf, decks = []) { this.x0 = O[0] - size / 2; this.z0 = O[2] - size / 2; this.y0 = O[1]; this.size = size; this.h = h; this.surf = surf; this.w = Math.round(size / STEP) + 3; this.sw = Math.round(size / SURF); this.decks = decks.map((d) => { const p = d.pts; let a = 1e9, b = -1e9, c = 1e9, e = -1e9; for (const [x, , z] of p) { a = Math.min(a, x); b = Math.max(b, x); c = Math.min(c, z); e = Math.max(e, z); } return { p, r: d.w / 2, a: a - 9, b: b + 9, c: c - 9, e: e + 9 }; }); }
  at(x, z) { // terrain only; the same triangle diagonal as the mesh
    const w = this.w, h = this.h, fx = Math.min(Math.max((x - this.x0) / STEP + 1, 0), w - 1.001), fz = Math.min(Math.max((z - this.z0) / STEP + 1, 0), w - 1.001), i = fx | 0, j = fz | 0, u = fx - i, v = fz - j, k = j * w + i, b = h[k + 1], c = h[k + w];
    return this.y0 + (u + v <= 1 ? h[k] + u * (b - h[k]) + v * (c - h[k]) : h[k + w + 1] + (1 - u) * (c - h[k + w + 1]) + (1 - v) * (b - h[k + w + 1])) / 100;
  }
  kind(x, z) { const i = Math.floor((x - this.x0) / SURF), j = Math.floor((z - this.z0) / SURF), s = this.sw; if (i < 0 || j < 0 || i >= s || j >= s) return 0; const k = j * s + i; return this.surf[k >> 2] >> (k & 3) * 2 & 3; }
  deck(x, z) {
    let best = -1e9; for (const d of this.decks) { if (x < d.a || x > d.b || z < d.c || z > d.e) continue; for (let i = 1; i < d.p.length; i++) { const a = d.p[i - 1], b = d.p[i], dx = b[0] - a[0], dz = b[2] - a[2], L = dx * dx + dz * dz || 1, t = ((x - a[0]) * dx + (z - a[2]) * dz) / L; if (t < -.02 || t > 1.02) continue; if ((a[0] + dx * t - x) ** 2 + (a[2] + dz * t - z) ** 2 < d.r * d.r) best = Math.max(best, a[1] + (b[1] - a[1]) * t); } } return best;
  }
  top(x, z) { const t = this.at(x, z), k = this.kind(x, z), d = this.deck(x, z), y = t + (k === 2 ? .15 : k === 1 ? .02 : 0); return d > y - 1.5 ? Math.max(d, y) : y; } // what a wheel or a foot stands on
  normal(x, z, o) { const e = 2.5; o[0] = this.at(x - e, z) - this.at(x + e, z); o[1] = 2 * e; o[2] = this.at(x, z - e) - this.at(x, z + e); const l = Math.hypot(o[0], o[1], o[2]); o[0] /= l; o[1] /= l; o[2] /= l; return o; }
}
