// Loads one map tile and turns it into vertex arrays, away from the main thread, so riding never stutters.
import { unpack, TileGround, STEP, LAMPS } from './gen/format.js';
import { buildBuildings, hash, Q } from './gen/buildings.js';
import { market, LIGHTS } from './gen/market.js';

const f32 = new Float32Array(1), u32 = new Uint32Array(f32.buffer);
const half = (v) => { f32[0] = v; const x = u32[0], s = x >> 16 & 0x8000, e = (x >> 23 & 255) - 112, m = x & 0x7fffff; return e <= 0 ? s : e > 30 ? s | 0x7bff : s | e << 10 | m >> 13; };
const PAINT = [[68, 0, 0], [34, 0, 0], [0, 0, 0], [255, 0, 0], [255, 0, 255], [0, 255, 0]];
const quad4 = (p) => { const n = p.length / 3, o = new Int16Array(n * 4); for (let i = 0; i < n; i++) { o[i * 4] = p[i * 3]; o[i * 4 + 1] = p[i * 3 + 1]; o[i * 4 + 2] = p[i * 3 + 2]; } return o; }, up = (n) => { const o = new Int8Array(n * 4); for (let i = 1; i < o.length; i += 4) o[i] = 127; return o; };
const col4 = (c) => { const n = c.length / 3, o = new Uint8Array(n * 4); for (let i = 0; i < n; i++) { o[i * 4] = c[i * 3]; o[i * 4 + 1] = c[i * 3 + 1]; o[i * 4 + 2] = c[i * 3 + 2]; o[i * 4 + 3] = 255; } return o; };

async function get(url) {
  for (let k = 0; ; k++) try {
    const r = await fetch(url); if (!r.ok) throw new Error(`HTTP ${r.status}`); const b = await r.arrayBuffer(), h = new Uint8Array(b, 0, 2);
    return h[0] === 0x1f && h[1] === 0x8b ? await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : b;
  } catch (e) { if (k > 4) throw e; await new Promise((r) => setTimeout(r, 500 * 2 ** k)); }
}

function terrain(g, G, O, S) {
  const N = S / STEP, w = N + 3, V = N + 1, p = new Int16Array(V * V * 4), n = new Int8Array(V * V * 4), ix = [], o = [0, 0, 0], cov = (i, j) => { const k = j * N + i; return g.covered[k >> 3] >> (7 - (k & 7)) & 1; };
  for (let j = 0, k = 0; j < V; j++) for (let i = 0; i < V; i++, k += 4) { const x = O[0] - S / 2 + i * STEP, z = O[2] - S / 2 + j * STEP; p[k] = Math.round((x - O[0]) * Q); p[k + 1] = Math.round(g.h[(j + 1) * w + i + 1] / 100 * Q); p[k + 2] = Math.round((z - O[2]) * Q); G.normal(x, z, o); n[k] = o[0] * 127; n[k + 1] = o[1] * 127; n[k + 2] = o[2] * 127; }
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) if (!cov(i, j)) { const a = j * V + i, b = a + 1, c = a + V; ix.push(a, c, b, b, c, c + 1); }
  return ix.length ? { mat: 'terrain', order: 2, a: { position: [p, 4], normal: [n, 4, 1] }, i: Uint16Array.from(ix) } : null;
}
function street(c, G, O) {
  const n = c.p.length / 3, N = new Int8Array(n * 4), L = new Uint8Array(n * 4), o = [0, 0, 0]; for (let i = 0; i < n; i++) { G.normal(c.p[i * 3] / Q + O[0], c.p[i * 3 + 2] / Q + O[2], o); N[i * 4] = o[0] * 127; N[i * 4 + 1] = o[1] * 127; N[i * 4 + 2] = o[2] * 127; L[i * 4] = c.l[i]; }
  return { mat: 'street', order: 1, a: { position: [quad4(c.p), 4], normal: [N, 4, 1], lay: [L, 4] }, i: c.i.slice() };
}
function bridge(c) { // flat shading from the triangles
  const n = c.p.length / 3, N = new Float32Array(n * 3), P = c.p; for (let t = 0; t < c.i.length; t += 3) { const [a, b, d] = [c.i[t] * 3, c.i[t + 1] * 3, c.i[t + 2] * 3], ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[d] - P[a], vy = P[d + 1] - P[a + 1], vz = P[d + 2] - P[a + 2], x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx; for (const k of [a, b, d]) { N[k] += x; N[k + 1] += y; N[k + 2] += z; } }
  const o = new Int8Array(n * 4); for (let i = 0; i < n; i++) { const l = Math.hypot(N[i * 3], N[i * 3 + 1], N[i * 3 + 2]) || 1; for (let k = 0; k < 3; k++) o[i * 4 + k] = N[i * 3 + k] / l * 127; } return { mat: 'bridge', shadow: 1, a: { position: [quad4(P), 4], normal: [o, 4, 1], color: [col4(c.c), 4, 1] }, i: c.i.slice() };
}
/** Fences with see-through bars, garden walls and clipped hedges. */
function fences(runs, G, O, lite) {
  const F = { p: [], uv: [], n: [], i: [] }, W = { p: [], c: [], n: [], i: [] }, STY = [[.02, 0], [.3, [.56, .53, .48]], [.9, [.5, .46, .4]], [.8, [.1, .17, .05]], [.22, [.55, .53, .49]], [.06, [.3, .2, .12]], [.05, [.12, .13, .14]], [.02, 0], [.12, [.47, .46, .43]]], BOARD = [[.16, .09, .045], [.24, .15, .08], [.04, .1, .065], [.12, .125, .13], [.15, .04, .025], [.4, .36, .29]], v = (q, x, y, z, a, b, c) => { q.p.push(Math.round((x - O[0]) * Q), Math.round((y - O[1]) * Q), Math.round((z - O[2]) * Q), 0); q.n.push(a * 127, b * 127, c * 127, 0); };
  for (const [k, h, ax, az, bx, bz] of runs) {
    const L0 = Math.hypot(bx - ax, bz - az), n = Math.max(1, Math.round(L0 / 2.2)), l = L0 / n, nx = (bz - az) / L0, nz = -(bx - ax) / L0;
    for (let j = 0; j < n; j++) {
      const t0 = j / n, t1 = (j + 1) / n, x0 = ax + (bx - ax) * t0, z0 = az + (bz - az) * t0, x1 = ax + (bx - ax) * t1, z1 = az + (bz - az) * t1, y0 = G.at(x0, z0), y1 = G.at(x1, z1);
      if (k === 4) { const b = F.p.length / 4, u = Math.max(1, Math.round(l / .9)), q = .42; v(F, x0, y0 + q, z0, nx, 0, nz); v(F, x1, y1 + q, z1, nx, 0, nz); v(F, x1, y1 + h, z1, nx, 0, nz); v(F, x0, y0 + h, z0, nx, 0, nz); F.uv.push(0, .1, u, .1, u, 1, 0, 1); F.i.push(b, b + 1, b + 2, b, b + 2, b + 3); }
      if (k === 0 || k === 7) { const b = F.p.length / 4, u = Math.max(1, Math.round(l / .9)); v(F, x0, y0 - .1, z0, nx, 0, nz); v(F, x1, y1 - .1, z1, nx, 0, nz); v(F, x1, y1 + h, z1, nx, 0, nz); v(F, x0, y0 + h, z0, nx, 0, nz); F.uv.push(0, 0, u, 0, u, 1, 0, 1); F.i.push(b, b + 1, b + 2, b, b + 2, b + 3); continue; }
      const [d, c0] = STY[k], c = k === 5 || k === 6 ? BOARD[hash(ax * 1.7 + az) * BOARD.length | 0] : c0, w = d / 2, r = k === 3 ? .82 + hash(x0 * 9 + z0) * .3 : .95 + hash(x0 * 5) * .1, H = k === 4 ? .45 : k === 3 ? h * (.93 + hash(z0 * 7) * .12) : h, face = (P, N, s = 1) => { const b = W.p.length / 4; for (const q of P) { v(W, ...q, ...N); W.c.push(...c.map((e) => Math.min(255, e * r * s * 255)), k === 5 || k === 6 ? 180 : 255); } W.i.push(b, b + 1, b + 2, b, b + 2, b + 3); };
      for (const s of [1, -1]) { const a = [[x1 + nx * w * s, y1, z1 + nz * w * s], [x0 + nx * w * s, y0, z0 + nz * w * s]]; if (s < 0) a.reverse(); face([[a[0][0], a[0][1] - .2, a[0][2]], [a[0][0], a[0][1] + H, a[0][2]], [a[1][0], a[1][1] + H, a[1][2]], [a[1][0], a[1][1] - .2, a[1][2]]], [nx * s, .1, nz * s], .85); }
      face([[x0 - nx * w, y0 + H, z0 - nz * w], [x0 + nx * w, y0 + H, z0 + nz * w], [x1 + nx * w, y1 + H, z1 + nz * w], [x1 - nx * w, y1 + H, z1 - nz * w]], [0, 1, 0], 1.1);
      if ((k === 4 || k === 8 || k === 1 && j === 0) && !lite) { const w2 = .17, e = [(x1 - x0) / l * w2, (z1 - z0) / l * w2], T = h + .1, K = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([p, q]) => [x0 + e[0] * p + nx * w2 * q, z0 + e[1] * p + nz * w2 * q]); for (let i = 0; i < 4; i++) { const [p, q] = [K[i], K[(i + 1) % 4]], m = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1; face([[q[0], y0 - .2, q[1]], [q[0], y0 + T, q[1]], [p[0], y0 + T, p[1]], [p[0], y0 - .2, p[1]]], [(q[1] - p[1]) / m, 0, -(q[0] - p[0]) / m], 1); } face(K.map((p) => [p[0], y0 + T, p[1]]).reverse(), [0, 1, 0], 1.12); }
      if (j === 0 || j === n - 1) { const [x, z, y, s] = j ? [x1, z1, y1, 1] : [x0, z0, y0, -1]; face([[x - nx * w, y - .2, z - nz * w], [x - nx * w, y + H, z - nz * w], [x + nx * w, y + H, z + nz * w], [x + nx * w, y - .2, z + nz * w]], [-nz * s, 0, nx * s], .9); }
    }
  }
  const I = (q) => (q.p.length / 4 < 65536 ? Uint16Array : Uint32Array).from(q.i); return [F.i.length && { mat: 'fence', shadow: 1, a: { position: [Int16Array.from(F.p), 4], normal: [Int8Array.from(F.n), 4, 1], uv: [Float32Array.from(F.uv), 2] }, i: I(F) }, W.i.length && { mat: 'gwall', shadow: 1, a: { position: [Int16Array.from(W.p), 4], normal: [Int8Array.from(W.n), 4, 1], color: [Uint8Array.from(W.c), 4, 1] }, i: I(W) }].filter(Boolean);
}

onmessage = async ({ data: { id, url, size: S, base, ln, sp, lite, night, xmas } }) => {
  try {
    const t = unpack(await get(url)), O = t.O, all = (k) => t.chunks.filter((c) => c.kind === k), one = (k) => all(k)[0], g = one('grid'), G = new TileGround(O, S, g.h, g.surf); t.roofs = one('roofs'); const extra = xmas ? market(t, G) : [];
    const B = buildBuildings(t, { lite, ground: G }), geos = [terrain(g, G, O, S), ...all('street').map((c) => street(c, G, O)), ...B.geos, ...fences(t.fences, G, O, lite)].filter(Boolean);
    for (const c of all('water')) { const p = quad4(c.p); geos.push({ mat: 'water', a: { position: [p, 4], normal: [up(p.length / 4), 4, 1] } }); } for (const k of ['paint', 'rails']) for (const c of all(k)) geos.push({ mat: k, order: 3, a: { position: [quad4(c.p), 4], normal: [up(c.p.length / 3), 4, 1], color: [col4(c.c), 4, 1] }, i: c.i.slice() });
    for (const c of all('bridge')) geos.push(bridge(c)); for (const c of all('wires')) geos.push({ mat: 'wires', lines: 1, a: { position: [quad4(c.p), 4] } });
    for (const q of geos) { const p = q.a.position[0]; let a = 1e9, b = 1e9, c = 1e9, d = -1e9, e = -1e9, f = -1e9; for (let i = 0; i < p.length; i += 4) { a = Math.min(a, p[i]); d = Math.max(d, p[i]); b = Math.min(b, p[i + 1]); e = Math.max(e, p[i + 1]); c = Math.min(c, p[i + 2]); f = Math.max(f, p[i + 2]); } q.ball = [(a + d) / 2, (b + e) / 2, (c + f) / 2, Math.hypot(d - a, e - b, f - c) / 2 + 1]; if (q.i && q.i.BYTES_PER_ELEMENT === 4 && p.length / 4 < 65536) q.i = Uint16Array.from(q.i); }
    // baked light: height up to which a spot is in shade, sky it sees, ground height (metres above `base`)
    const M = Math.round(Math.sqrt(g.shade.length)), k = M / ln, light = new Uint16Array(ln * ln * 4), one1 = half(1); for (let j = 0; j < ln; j++) for (let i = 0; i < ln; i++) { const s = ((j + .5) * k | 0) * M + ((i + .5) * k | 0), y = G.at(O[0] - S / 2 + (i + .5) * S / ln, O[2] - S / 2 + (j + .5) * S / ln) - base, o = (j * ln + i) * 4; light[o] = half(y + (g.shade[s] - 16) / 4); light[o + 1] = half(g.sky[s] / 255); light[o + 2] = half(y); light[o + 3] = one1; }
    if (night) { const A = new Float32Array(ln * ln), st = S / ln, r = Math.ceil(27 / st), bake = (X, Z, h, pw) => { const x = (X - O[0] + S / 2) / st - .5, z = (Z - O[2] + S / 2) / st - .5; for (let j = Math.max(0, Math.floor(z - r)); j <= Math.min(ln - 1, z + r); j++) for (let i = Math.max(0, Math.floor(x - r)); i <= Math.min(ln - 1, x + r); i++) { const d2 = ((i - x) ** 2 + (j - z) ** 2) * st * st; if (d2 < 729) A[j * ln + i] += pw * (1 + d2 / (h * h)) ** -1.5 * (1 - d2 / 729); } };
      for (const n in LAMPS) { const it = t.items[n]; if (!it) continue; const [s, v] = it, [h, f, , pw] = LAMPS[n]; for (let k = 0; k < v.length; k += s) bake(v[k] + Math.sin(v[k + 3]) * f, v[k + 2] + Math.cos(v[k + 3]) * f, h, pw); }
      for (const n in t.nl) for (let k = 0; k < t.nl[n].length; k += 2) bake(t.nl[n][k], t.nl[n][k + 1], LAMPS[n][0], LAMPS[n][3]); // lamps just over the border, on the neighbouring tiles
      if (xmas && !extra.length) for (const [x, z, n] of LIGHTS) bake(x, z, LAMPS[n][0], LAMPS[n][3]); for (let k = 0; k < A.length; k++) light[k * 4 + 3] = half(Math.min(2, A[k])); }
    const kp = 512 / sp, paint = new Uint8Array(sp * sp * 4); for (let j = 0; j < sp; j++) for (let i = 0; i < sp; i++) { const o = (j * sp + i) * 4; let r = 0, a = 0, b = 0; for (let y = 0; y < kp; y++) for (let x = 0; x < kp; x++) { const c = PAINT[g.paint[(j * kp + y) * 512 + i * kp + x]]; r += c[0]; a += c[1]; b += c[2]; } const n = kp * kp; paint[o] = r / n; paint[o + 1] = a / n; paint[o + 2] = b / n; paint[o + 3] = 255; }
    const banks = []; for (const r of t.banks) for (let i = 0; i < r.length; i += 2) { const j = (i + 2) % r.length, y = G.at(r[i], r[i + 1]); banks.push(r[i], r[i + 1], r[j], r[j + 1], y - 8, y + 9); }
    const walls = new Float32Array(B.colliders.length + banks.length); walls.set(B.colliders); walls.set(banks, B.colliders.length); const s = one('solids'), items = {}; for (const n in t.items) items[n] = [t.items[n][0], Float32Array.from(t.items[n][1])]; for (const n in B.parts) items[n] = [9, Float32Array.from(B.parts[n])];
    const rings = [], sizes = []; for (const b of t.buildings) { rings.push(...b.o); sizes.push(b.o.length, b.n ? 1 : 0); }
    // how busy the streets are: floor space of the buildings around every 40 m square, 0 to 1
    const LN = Math.round(S / 40), life = new Float32Array(LN * LN); for (const b of t.buildings) { let A = 0, X = 0, Z = 0; const n = b.o.length; for (let i = 0; i < n; i += 2) { const j = (i + 2) % n; A += b.o[i] * b.o[j + 1] - b.o[j] * b.o[i + 1]; X += b.o[i]; Z += b.o[i + 1]; } const w = Math.abs(A) / 2 * Math.min(b.lv, 10) * (b.k === 'industrial' ? .3 : b.s ? 1.6 : 1), u = Math.floor((X * 2 / n - O[0] + S / 2) / 40), v = Math.floor((Z * 2 / n - O[2] + S / 2) / 40); for (let j = v - 1; j <= v + 1; j++) for (let i = u - 1; i <= u + 1; i++) if (i >= 0 && j >= 0 && i < LN && j < LN) life[j * LN + i] += w / 9000; }
    const out = { id, O, life, geos, light, paint, walls, box: Float32Array.of(...s.box, ...extra), post: s.post.slice(), items, nums: lite ? null : t.nums, signs: t.signs, trees: one('trees').t.slice(), h: g.h.slice(), surf: g.surf.slice(), decks: t.decks, map: { rings: Float32Array.from(rings), sizes: Uint16Array.from(sizes), areas: t.areas } };
    const move = [light.buffer, paint.buffer, walls.buffer, out.box.buffer, out.post.buffer, out.trees.buffer, out.h.buffer, out.surf.buffer, out.map.rings.buffer]; for (const q of geos) { if (q.i) move.push(q.i.buffer); for (const n in q.a) move.push(q.a[n][0].buffer); } postMessage(out, [...new Set(move)]);
  } catch (e) { postMessage({ id, error: `${e.message}` }); }
};
