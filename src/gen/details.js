import { CAR } from './format.js';
import { hash, inside } from './buildings.js';

// Everyday things of one tile: Cluj Bike docks, playgrounds, sports, waste, lockers, fuel stations, power lines, signs from the map;
// front fences, bushes, carpet frames and flower beds by rule. Runs once, in tools/cook.mjs. h = helpers from furniture.js.
const BINS = [[.05, .22, .09], [.62, .48, .03], [.03, .12, .36], [.09, .1, .11]], BELLS = [[.05, .3, .1], [.03, .14, .42], [.75, .55, .03]], S = Math.sin, C = Math.cos;
export function details(city, t, G, blds, h) {
  const { put, post, solids, occupied, free, roadAt, near } = h, P = t.props, open = (x, z, r = .8) => G.kind(x, z) !== 1 && !occupied(x, z) && !free(x, z, r), grass = (x, z, r = .8) => G.kind(x, z) === 0 && !occupied(x, z) && !free(x, z, r);
  const box = (x, z, yaw, hx, hy, hz) => { if (t.inT(x, z)) solids.push([x, G.at(x, z), z, yaw, hx, hy, hz]); };
  /** nearest outer wall: point on it, direction away from it */
  const wall = (x, z, max) => { let b = max, o = null; for (const q of near(x, z)) for (let i = 0, n = q.o.length; i < n; i += 2) { const ax = q.o[i], az = q.o[i + 1], j = (i + 2) % n, dx = q.o[j] - ax, dz = q.o[j + 1] - az, L = dx * dx + dz * dz || 1, u = Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / L)), X = ax + dx * u, Z = az + dz * u, d = Math.hypot(x - X, z - Z); if (d < b) { b = d; const l = Math.sqrt(L); o = { x: X, z: Z, nx: dz / l, nz: -dx / l, d }; } } return o; };
  const toRoad = (x, z) => { const r = roadAt(t, x, z); return r ? Math.atan2(r.x - x, r.z - z) : hash(x) * 6.28; };

  // ---- Cluj Bike: a beam along the street, bikes with their front wheel in it, the pillar at its end
  for (const [x0, z0, cap] of P.dock) {
    if (!t.inT(x0, z0)) continue; const r = roadAt(t, x0, z0), m = Math.max(2, Math.min(4, Math.round(cap / 5))); let dx = 1, dz = 0, nx = 0, nz = 1; if (r && r.d < 40) { nx = r.nx * r.s; nz = r.nz * r.s; dx = -nz; dz = nx; } let best = null;
    for (const sh of [0, 1, -1, 2, -2, 3, 4.5, 6]) for (const al of [0, 3, -3, 6, -6]) for (const side of [-1, 1]) { const x = x0 + nx * sh + dx * al, z = z0 + nz * sh + dz * al; let bad = 0; for (let k = 0; k < m * 2 + 1; k++) for (const o of [0, .9, 1.7]) { const s = (k / (m * 2) - .5) * m * 3.1, X = x + dx * s + nx * side * o, Z = z + dz * s + nz * side * o; if (G.kind(X, Z) === 1 || occupied(X, Z)) bad += 3; else if (free(X, Z, .25)) bad++; } const c = bad * 4 + Math.abs(sh) + Math.abs(al) * .5; if (!best || c < best.c) best = { c, x, z, side }; }
    const { x, z, side } = best, fx = nx * side, fz = nz * side, yaw = Math.atan2(fx, fz), ax = C(yaw), az = -S(yaw);
    for (let k = 0; k < m; k++) { const s = (k - (m - 1) / 2) * 3.1, X = x + ax * s, Z = z + az * s; put('dock', X, Z, yaw); for (let i = 0; i < 5; i++) if (hash(X * 3.1 + i * 7.7 + Z) < .64) { const q = -1.24 + i * .62, bx = X + ax * q + fx * .94, bz = Z + az * q + fz * .94; put('clujbike', bx, bz, yaw + Math.PI + (hash(bx * 9) - .5) * .06); } box(X + fx * .8, Z + fz * .8, yaw, 1.5, .5, .95); }
    const e = m * 1.55 + .75; for (const q of [1, -1]) { const X = x + ax * e * q, Z = z + az * e * q; if (open(X, Z, .4) || q < 0) { put('dock_totem', X, Z, yaw + Math.PI / 2); box(X, Z, yaw + Math.PI / 2, .32, 1.2, .12); break; } }
  }

  // ---- playgrounds and pitches
  for (const [cx, cz, a, L, W] of P.play) { const X = (u, v) => [cx + C(a) * u - S(a) * v, cz + S(a) * u + C(a) * v], set = ['pg_slide', 'pg_swing', 'pg_seesaw', 'pg_spring', 'pg_spring', 'bench', 'pg_swing', 'bench'], n = Math.max(2, Math.floor(L / 6)), m = Math.max(1, Math.floor(W / 5.5)); let k = 0; for (let i = 0; i < n && k < 14; i++) for (let j = 0; j < m && k < 14; j++) { const [x, z] = X((i + .5) / n * L - L / 2, (j + .5) / m * W - W / 2); if (!open(x, z, 1.5) || !open(x + 1.4, z, 1) || !open(x, z + 1.4, 1)) continue; const g = set[k++ % set.length]; put(g, x, z, -a + (hash(x * 7) < .5 ? 0 : Math.PI / 2)); if (g === 'bench') box(x, z, -a, .88, .45, .3); else if (!/spring|seesaw/.test(g)) box(x, z, -a, g === 'pg_slide' ? .7 : 1.8, 1.3, .8); else post(x, z, .4, 1); } }
  for (const [cx, cz, a, L, W, sp] of P.pitch) {
    const at = (u, v) => [cx + C(a) * u - S(a) * v, cz + S(a) * u + C(a) * v], dir = [C(a), S(a)]; if (L < 9 || occupied(cx, cz)) continue; const ends = (n, k, inset) => { for (const s of [-1, 1]) { const [x, z] = at(s * (L / 2 - inset), 0); if (occupied(x, z) || G.kind(x, z) === 1) continue; put(n, x, z, Math.atan2(-dir[0] * s, -dir[1] * s), k); } };
    if (/tennis/.test(sp) && !/table/.test(sp)) { const n = Math.max(1, Math.round(W / 18)); for (let i = 0; i < n; i++) { const [x, z] = L > W * 1.2 || n > 1 ? at(0, ((i + .5) / n - .5) * W) : at(0, 0); put('tennis_net', x, z, Math.atan2(dir[0], dir[1]), .92); } } else if (/basketball|multi/.test(sp)) { ends('hoop', 1, .7); if (/multi|soccer/.test(sp)) ends('goal', 1, 1.6); } else if (/soccer|football|handball/.test(sp) || !sp && L > 18) ends('goal', L > 70 ? 2.2 : 1, L > 70 ? 2 : 1.3);
  }

  // ---- waste, lockers, chargers, water, fuel, kiosks, posters
  for (const [x, z, rec] of P.waste) { const y = toRoad(x, z), n = rec ? 3 : 2; for (let i = 0; i < n; i++) { const o = (i - (n - 1) / 2) * (rec ? 1.65 : 1.5), X = x + C(y) * o, Z = z - S(y) * o; if (!open(X, Z, .8)) continue; put(rec ? 'bin_bell' : 'bin_euro', X, Z, y + (hash(X) - .5) * .12, 1, rec ? BELLS[i % 3] : BINS[(i + (hash(x) * 4 | 0)) % 4]); post(X, Z, .7, 1.4); } }
  for (const [x, z] of P.locker) { const w = wall(x, z, 7); let X = x, Z = z, y = toRoad(x, z); if (w) { X = w.x + w.nx * .42; Z = w.z + w.nz * .42; y = Math.atan2(w.nx, w.nz); } if (G.kind(X, Z) === 1 || free(X, Z, .5)) continue; put('locker', X, Z, y); box(X, Z, y, 1.65, 1.05, .32); }
  for (const [x, z] of P.charger) { const y = toRoad(x, z); if (open(x, z, .5)) { put('charger', x, z, y); post(x, z, .2, 1.6); } }
  for (const [x, z] of P.cismea) if (open(x, z, .5)) { put('cismea', x, z, toRoad(x, z)); post(x, z, .2, 1.2); } for (const [x, z] of P.hydrant) if (open(x, z, .4)) { put('hydrant', x, z, toRoad(x, z)); post(x, z, .13, .9); }
  for (const [x, z, d] of P.fountain) if (!occupied(x, z) && G.kind(x, z) !== 1) { const k = Math.max(.55, Math.min(1.7, d / 5.4)); put('fountain', x, z, 0, k); post(x, z, 2.7 * k, 1); }
  for (const [x, z] of P.mirror) if (open(x, z, .3)) { put('mirror', x, z, toRoad(x, z)); post(x, z, .05, 2.4); } for (const [x, z] of P.picnic) if (open(x, z, .9)) { const y = hash(x) * 3; put('picnic', x, z, y); box(x, z, y, .85, .4, .75); }
  for (const [x, z] of P.kiosk) if (open(x, z, 1.4)) { const y = toRoad(x, z); put('kiosk', x, z, y, 1, [[.05, .16, .12], [.35, .06, .05], [.06, .12, .28]][hash(x) * 3 | 0]); box(x, z, y, 1.2, 1.3, .95); }
  for (const [x, z, col] of P.ad) if (open(x, z, .8)) { const r = roadAt(t, x, z), y = r ? Math.atan2(-r.nz, r.nx) : 0; put(col ? 'ad_column' : 'billboard', x, z, y); col ? post(x, z, .75, 3) : [-1.8, 1.8].forEach((o) => post(x + C(y) * o, z - S(y) * o, .12, 3)); }
  for (const [cx, cz, a, L, W] of P.fuel) { if (occupied(cx, cz) || G.kind(cx, cz) === 2) continue; put('fuel_roof', cx, cz, -a, Math.min(1.25, Math.max(.6, L / 30))); for (const o of [-3.4, 0, 3.4]) { const X = cx + C(a) * o, Z = cz + S(a) * o; put('pump', X, Z, -a); box(X, Z, -a, .45, 1, .8); } }

  // ---- signs beside the road, looking at the driver
  for (const [x, z, a, w, stop, s] of P.sign) { const dx = C(a) * s, dz = S(a) * s, X = x - dz * (w / 2 + .6), Z = z + dx * (w / 2 + .6); if (G.kind(X, Z) !== 1 && !occupied(X, Z) && !free(X, Z, .35)) { put(stop ? 'sign_stop' : 'sign_yield', X, Z, Math.atan2(-dx, -dz)); post(X, Z, .06, 3); } }
  for (const r of t.roads) if ((r.t === 'residential' || r.t === 'living_street') && !r.b && r.p.length > 5 && hash(r.p[0] * 3 + r.p[1]) < .2 && !(P.seen || []).some((q) => Math.hypot(q[0] - r.p[0], q[1] - r.p[1]) < 60)) { const dx0 = r.p[2] - r.p[0], dz0 = r.p[3] - r.p[1], l = Math.hypot(dx0, dz0) || 1, dx = dx0 / l, dz = dz0 / l, X = r.p[0] + dx * Math.min(l, 9) - dz * (r.w / 2 + .6), Z = r.p[1] + dz * Math.min(l, 9) + dx * (r.w / 2 + .6); if (G.kind(X, Z) !== 1 && !occupied(X, Z) && !free(X, Z, .35)) { put(hash(r.p[0]) < .5 ? 'sign_30' : 'sign_parking', X, Z, Math.atan2(-dx, -dz)); post(X, Z, .06, 3); } }

  // ---- power lines
  for (const [x, z, y] of P.pylon) { put('pylon', x, z, y); box(x, z, y, 2.4, 4, 2.4); } for (const [x, z, y] of P.ppole) if (open(x, z, .3)) { put('power_pole', x, z, y); post(x, z, .18, 4); }

  // ---- around the blocks: planted strips under the windows, bushes, carpet frames, flower beds, bins
  for (const b of t.buildings) {
    if (b.hide || !(b.k === 'block' || b.k === 'public' && b.lv > 2)) continue; const n = b.o.length;
    for (let i = 0; i < n; i += 2) {
      const ax = b.o[i], az = b.o[i + 1], j = (i + 2) % n, L = Math.hypot(b.o[j] - ax, b.o[j + 1] - az); if (L < 5) continue; const dx = (b.o[j] - ax) / L, dz = (b.o[j + 1] - az) / L, nx = dz, nz = -dx;
      for (let s = 1.5; s < L - 1; s += 2.1) { const q = hash(ax * 7 + s * 13 + az), X = ax + dx * s + nx * (1.5 + q * .7), Z = az + dz * s + nz * (1.5 + q * .7); if (q < .42 && grass(X, Z, .9)) put(q < .28 ? 'bush_a' : 'bush_b', X, Z, q * 40, .6 + hash(X) * .5); }
      if (L > 14) { const s = L * (.3 + hash(ax) * .4), q = hash(az * 3 + ax), d = 7 + q * 4, X = ax + dx * s + nx * d, Z = az + dz * s + nz * d; if (q < .3 && grass(X, Z, 1.6)) { const y = Math.atan2(nx, nz); put('carpet_frame', X, Z, y); box(X, Z, y, 1.15, 1, .3); } else if (q > .82 && grass(X, Z, 1.6)) put('flowers', X, Z, q * 9, .8 + q * .5); else if (q > .7 && open(X, Z, 1.2)) for (let k = 0; k < 2; k++) { const u = X + dx * k * 1.5, v = Z + dz * k * 1.5; if (open(u, v, 1)) { put('bin_euro', u, v, Math.atan2(nx, nz) + (hash(u) - .5) * .2, 1, BINS[(k + (q * 40 | 0)) % 4]); post(u, v, .7, 1.4); } } }
    }
  }
  barriers(city, t, G, h);
  return fences(t, G, solids, occupied, free, near, put);
}

/** Things that stop you from crossing anywhere: railings between the two directions of the boulevards, along the kerb beside busy crossings and above steep edges; posts at corners; car barriers. */
function barriers(city, t, G, { put, post, solids, occupied, free, roadAt }) {
  const P = t.props, METAL = [.2, .23, .25], big = /^(primary|secondary|trunk)$/, J = city.junctions ??= (() => { const d = new Uint8Array(city.nodes.length); for (const e of city.edges) if (CAR.has(city.roads[e[2]].t)) { d[e[0]]++; d[e[1]]++; } return city.nodes.filter((_, i) => d[i] > 2); })(), junc = J.filter(([x, z]) => x > t.O[0] - 310 && x < t.O[0] + 310 && z > t.O[2] - 310 && z < t.O[2] + 310), clear = (x, z, a, b, c) => P.crossing.every((q) => Math.hypot(q[0] - x, q[1] - z) > a) && junc.every((q) => Math.hypot(q[0] - x, q[1] - z) > b) && P.stop.every((q) => Math.hypot(q[0] - x, q[1] - z) > c);
  const rail = (pts) => { // panels of 2 m along a line of points 2 m apart
    if (pts.length < 3) return; for (let i = 1; i < pts.length; i++) { const [ax, az] = pts[i - 1], [bx, bz] = pts[i], L = Math.hypot(bx - ax, bz - az); if (L < 1 || L > 2.6) continue; const x = (ax + bx) / 2, z = (az + bz) / 2, y = Math.atan2(-(bz - az), bx - ax); put('railing', x, z, y, 1, METAL); solids.push([x, G.at(x, z), z, y, 1.02, .55, .06]); } };
  const seen = new Set(), walk = (r, side, f) => { let run = [], acc = 0; const flush = () => { rail(run); run = []; }; for (let i = 2; i < r.p.length; i += 2) { const ax = r.p[i - 2], az = r.p[i - 1], L = Math.hypot(r.p[i] - ax, r.p[i + 1] - az); if (L < .01) continue; const dx = (r.p[i] - ax) / L, dz = (r.p[i + 1] - az) / L; for (; acc < L; acc += 2) { const x = ax + dx * acc, z = az + dz * acc, q = t.inT(x, z) && f(x, z, -dz * side, dx * side, dx, dz); if (!q) { flush(); continue; } const k = `${Math.round(q[0] / 1.5)},${Math.round(q[1] / 1.5)}`; if (seen.has(k)) { flush(); continue; } seen.add(k); run.push(q); } acc -= L; } flush(); };
  for (const r of t.roads) {
    if (r.b || r.ly < 0) continue;
    if (r.o && big.test(r.t)) walk(r, -1, (x, z, nx, nz, dx, dz) => { // the strip between the carriageways
      const o = roadAt(t, x + nx * (r.w / 2 + 4), z + nz * (r.w / 2 + 4), (q) => q !== r && q.o && big.test(q.t) && !q.b); if (!o || o.r === r) return null; const D = Math.hypot(o.x - x, o.z - z), gap = D - r.w / 2 - o.w / 2; if (gap < .5 || gap > 6 || Math.sin(o.h) * dx + Math.cos(o.h) * dz > -.85) return null; const X = x + nx * (r.w / 2 + gap / 2), Z = z + nz * (r.w / 2 + gap / 2); return G.kind(X, Z) === 1 && gap < 1 || occupied(X, Z) || free(X, Z, .2) || !clear(X, Z, 5.5, 10, 3) ? null : [X, Z]; });
    if (big.test(r.t) || r.t === 'tertiary' && r.w > 6) for (const side of [1, -1]) walk(r, side, (x, z, nx, nz) => { // along the kerb, some metres on both sides of a crossing, and where the ground falls away
      const X = x + nx * (r.w / 2 + .28), Z = z + nz * (r.w / 2 + .28); if (G.kind(X, Z) === 1 || occupied(X, Z) || free(X, Z, .3)) return null; const near = P.crossing.find((q) => Math.hypot(q[0] - x, q[1] - z) < 15), drop = G.at(X, Z) - G.at(X + nx * 5, Z + nz * 5) > 1.9 && !occupied(X + nx * 5, Z + nz * 5); if (!drop && !(near && big.test(r.t) && hash(near[0] * 3 + near[1]) < .5)) return null; return clear(X, Z, 3.6 + (near ? 1 : 0), 8, 7) && G.kind(X + nx * .8, Z + nz * .8) !== 1 ? [X, Z] : null; });
  }
  for (const [x, z] of P.crossing) { const r = roadAt(t, x, z); if (!r || r.d > 4 || !t.inT(x, z) || hash(x * 1.7 + z) > .6) continue; const dx = -r.nz, dz = r.nx; for (const s of [-1, 1]) for (const o of [-3.4, -1.7, 0, 1.7, 3.4]) { const X = r.x + r.nx * s * (r.w / 2 + .4) + dx * o, Z = r.z + r.nz * s * (r.w / 2 + .4) + dz * o; if (G.kind(X, Z) !== 2 || occupied(X, Z) || free(X, Z, .35)) continue; put('stolp', X, Z, 0, 1, [.1, .11, .12]); post(X, Z, .09, .9); } }
  for (const [x, z, kind] of P.gate) { const r = roadAt(t, x, z, (q) => q.t !== 'tram' && q.t !== 'rail'); if (!r || r.d > 5 || !t.inT(x, z)) continue; if (kind) { if (!free(x, z, .3)) { put('stolp', x, z, 0, 1, [.35, .06, .05]); post(x, z, .1, .9); } continue; } const w = Math.min(r.w, 5) / 2, X = r.x + r.nx * (w + .25), Z = r.z + r.nz * (w + .25), y = Math.atan2(r.nz, -r.nx); if (occupied(X, Z)) continue; put('lift_gate', X, Z, y); post(X, Z, .2, 1.1); const m = Math.max(.3, (w - .75) / 2);  solids.push([X - r.nx * (m + .2), G.at(X, Z) + .7, Z - r.nz * (m + .2), y, m, .2, .06]); }
}


/** Front fences of houses: walks along both sides of quiet streets and closes the gardens, one style per plot, with a gate in each. */
function fences(t, G, solids, occupied, free, near, put) {
  const have = new Set(); for (const [, , p] of t.fences) for (let i = 2; i < p.length; i += 2) { const n = Math.ceil(Math.hypot(p[i] - p[i - 2], p[i + 1] - p[i - 1]) / 1.5) || 1; for (let k = 0; k <= n; k++) { const a = Math.floor((p[i - 2] + (p[i] - p[i - 2]) * k / n) / 3), b = Math.floor((p[i - 1] + (p[i + 1] - p[i - 1]) * k / n) / 3); for (let u = -1; u <= 1; u++) for (let v = -1; v <= 1; v++) have.add(`${a + u},${b + v}`); } } // mapped fences stay alone
  const out = [], ok = new Set(['residential', 'living_street', 'unclassified', 'tertiary', 'secondary', 'primary', 'trunk']), seen = new Set(), house = (x, z, nx, nz) => { let hit = null; for (const o of [0, 5, -5, 10, -10]) for (const d of [3, 6, 9.5, 13, 17, 21]) { const X = x + nx * d - nz * o, Z = z + nz * d + nx * o; for (const b of near(X, Z)) if (inside(b.o, [X, Z])) { if (b.k === 'house' || b.k === 'mid' && b.lv < 4) return b; if (!o && b.k === 'block' && b.lv > 3 && d < 14) hit ??= b; else if (!o && b.k !== 'small' && b.k !== 'garages') return null; } } return hit; }; // the garden goes on beside the house
  for (const r of t.roads) {
    if (!ok.has(r.t) || r.b || r.ly < 0) continue;
    for (const side of [1, -1]) {
      let cells = []; const flush = () => { // a stretch of gardens -> plots of 12 to 19 m
        for (let i = 0; i < cells.length;) { const h0 = hash(cells[i][0] * 3.7 + cells[i][1]), n = Math.min(cells.length - i, 6 + (h0 * 4 | 0)); if (n < 2) break; const q = hash(cells[i][0] * 1.3 + cells[i][1] * 5.1), bl = cells[i][4], up = G.at(cells[i][0] + cells[i][2] * 2.6, cells[i][1] + cells[i][3] * 2.6) - G.at(cells[i][0], cells[i][1]), k = bl ? 3 : up > .75 ? 1 : q < .42 ? 4 : q < .62 ? 5 : q < .76 ? 1 : q < .9 ? 0 : 3, H = bl ? .7 + h0 * .3 : up > .75 ? Math.min(2.3, .8 + up) : k === 4 ? 1.35 + h0 * .3 : k === 5 ? 1.6 + h0 * .3 : k === 1 ? 1.5 + h0 * .4 : k === 0 ? 1.3 : 1.3 + h0 * .5, g = n > 3 && !bl ? 1 + (h0 * (n - 3) | 0) : -1; if (bl && hash(cells[i][0] * 2.1 + cells[i][1]) > .5) { i += n - 1; continue; } for (let s = i; s < i + n - 1;) { const gate = s - i === g; let e = s + 1; while (!gate && e < i + n - 1 && e - i !== g && e - s < 7) e++; const [a, b] = cells[s], [c, d] = cells[e]; out.push([gate ? 6 : k, gate ? Math.max(1.45, H) : H, a, b, c, d]); const L = Math.hypot(c - a, d - b); solids.push([(a + c) / 2, G.at((a + c) / 2, (b + d) / 2), (b + d) / 2, Math.atan2(-(d - b), c - a), L / 2, H / 2 + .2, .14]); s = e; } if (hash(cells[i][1]) < .5) { const m = cells[Math.min(cells.length - 1, i + 1)]; put(h0 < .5 ? 'bush_a' : 'bush_b', m[0] + m[2] * 1.3, m[1] + m[3] * 1.3, h0 * 9, .7 + h0 * .5); } i += n - 1; }
        cells = []; };
      let acc = 0; for (let i = 2; i < r.p.length; i += 2) {
        const ax = r.p[i - 2], az = r.p[i - 1], L = Math.hypot(r.p[i] - ax, r.p[i + 1] - az); if (L < .01) continue; const dx = (r.p[i] - ax) / L, dz = (r.p[i + 1] - az) / L, nx = -dz * side, nz = dx * side;
        for (; acc < L; acc += 2.2) { const x = ax + dx * acc, z = az + dz * acc; if (!t.inT(x, z)) { flush(); continue; } let d = r.w / 2 + .3, fx, fz; for (; d < r.w / 2 + 5.2; d += .4) { fx = x + nx * d; fz = z + nz * d; if (G.kind(fx, fz) === 0) break; } d += d < r.w / 2 + .8 ? r.s === 'dirt' ? .9 : 1.5 : .25; fx = x + nx * d; fz = z + nz * d; const key = `${Math.round(fx / 1.6)},${Math.round(fz / 1.6)}`; if (d > r.w / 2 + 5 || G.kind(fx, fz) !== 0 || have.has(`${Math.floor(fx / 3)},${Math.floor(fz / 3)}`) || occupied(fx, fz) || occupied(fx + nx * .9, fz + nz * .9) || free(fx, fz, 1.25) || seen.has(key) || !house(fx, fz, nx, nz) || cells.length && Math.hypot(fx - cells[cells.length - 1][0], fz - cells[cells.length - 1][1]) > 3.6) { flush(); if (seen.has(key) || have.has(`${Math.floor(fx / 3)},${Math.floor(fz / 3)}`)) continue; if (d > r.w / 2 + 5 || G.kind(fx, fz) !== 0 || occupied(fx, fz) || free(fx, fz, 1.25)) continue; } const b = house(fx, fz, nx, nz); if (b && !occupied(fx + nx * .9, fz + nz * .9)) { const bl = b.k === 'block' ? 1 : 0; if (cells.length && cells[cells.length - 1][4] !== bl) flush(); cells.push([fx, fz, nx, nz, bl]); seen.add(key); } }
        acc -= L;
      }
      flush();
    }
  }
  return out;
}

/** Court lines on the pitches, drawn with the road paint. */
export function courts(t, G, R, y) {
  const W = [.86, .86, .83]; for (const [cx, cz, a, L0, W0, sp] of t.props.pitch || []) {
    if (!t.inT(cx, cz) || L0 < 12) continue; const at = (u, v) => [cx + C(a) * u - S(a) * v, cz + S(a) * u + C(a) * v], line = (...q) => { const p = []; for (let i = 1; i < q.length; i++) { const [a, b] = [q[i - 1], q[i]], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 3)); for (let k = i > 1 ? 1 : 0; k <= n; k++) p.push(at(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)); } R.strip(p, .09, 0, y, W); }, rect = (u, v, l, w) => line([u - l, v - w], [u + l, v - w], [u + l, v + w], [u - l, v + w], [u - l, v - w]);
    if (/tennis/.test(sp) && !/table/.test(sp)) { const n = Math.max(1, Math.round(W0 / 18)); for (let i = 0; i < n; i++) { const v = n > 1 || L0 > W0 * 1.2 ? ((i + .5) / n - .5) * W0 : 0; rect(0, v, 11.9, 5.5); rect(0, v, 11.9, 4.1); rect(0, v, 6.4, 4.1); line([-6.4, v], [6.4, v]); } continue; }
    const l = L0 / 2 - .8, w = W0 / 2 - .8, r = Math.min(9, w * .32); rect(0, 0, l, w); line([0, -w], [0, w]); line(...Array.from({ length: 25 }, (_, i) => [C(i / 12 * Math.PI) * r, S(i / 12 * Math.PI) * r])); for (const s of [-1, 1]) line([s * l, -w * .45], [s * (l - L0 * .14), -w * .45], [s * (l - L0 * .14), w * .45], [s * l, w * .45]);
  }
}
