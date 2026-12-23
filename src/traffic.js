import * as THREE from 'three';
import { MAT } from './models.js';
import { CAR } from './gen/format.js';
import { PAINT } from './gen/furniture.js';

// Moving cars on the real road graph: right-hand lanes, one-way streets, speed by street type, queues, traffic lights, and they brake
// for the bike and for people on the road. Only cars around the player exist; they come and go out of sight.
const SPEED = { primary: 12.5, secondary: 11.5, tertiary: 10, residential: 7.5, living_street: 4.5, unclassified: 8, service: 4 };
const DIM = { hatch: [1.99, .87], sedan: [2.21, .88], taxi: [2.21, .88], suv: [2.18, .92], van: [2.65, .99], bus: [6, 1.28] };

export class Traffic {
  constructor(city, scene, geo, q) {
    this.city = city; this.g = city.ground; this.n = q.cars; this.out = new Map(); this.grid = new Map(); this.own = new Map(); this.sig = new Set(); for (const [x, z] of city.signals) for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) this.sig.add(`${Math.round(x / 24) + i},${Math.round(z / 24) + j}`);
    this.cars = []; this.t = 0; this.mesh = {}; const kinds = ['hatch', 'sedan', 'hatch', 'suv', 'sedan', 'taxi', 'van', 'hatch', 'suv', 'bus'];
    for (let i = 0; i < this.n; i++) { const kind = kinds[i % kinds.length], c = kind === 'bus' ? [.42, .12, .4] : kind === 'taxi' ? [.8, .6, .06] : kind === 'van' && i % 3 ? [.86, .87, .87] : PAINT[(i * 7) % PAINT.length]; this.cars.push({ kind, c, on: false, x: 1e6, z: 0, y: 0, h: 0, v: 0, L: DIM[kind][0], W: DIM[kind][1], roll: 0, pitch: 0 }); }
    for (const k of new Set(kinds)) for (const lod of ['', '_far']) { const g = geo[k + lod].clone(), n = this.cars.filter((c) => c.kind === k).length; if (!n) continue; g.setAttribute('paint', new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3)); const m = new THREE.InstancedMesh(g, MAT.inst, n); m.castShadow = !lod; m.receiveShadow = true; m.frustumCulled = false; m.count = 0; scene.add(m); this.mesh[k + lod] = m; }
    this.first = true;
  }
  // lanes exist only on the loaded tiles
  add(t) {
    const own = [], N = this.city.nodes, key = (x, z) => `${Math.round(x / 24)},${Math.round(z / 24)}`; this.own.set(t.key, own);
    for (const [a, b, ri, s0, s1] of this.city.edgesOf(t.key)) {
      const r = this.city.roads[ri]; if (!CAR.has(r.t) || r.ly < 0 || r.t === 'service' || r.t === 'motorway') continue; const raw = []; for (let i = s0; i <= s1; i++) raw.push([r.p[2 * i], r.p[2 * i + 1]]);
      const lanes = r.o ? Math.max(1, r.l || 1) : Math.max(1, Math.floor((r.l || 2) / 2)); for (const dir of r.o ? [1] : [1, -1]) for (let k = 0; k < Math.min(lanes, 2); k++) { const P = dir > 0 ? raw : [...raw].reverse(), lw = r.w / (r.o ? lanes : lanes * 2), off = r.o ? r.w / 2 - lw * (k + .5) : lw * (k + .5), pts = offset(P, off); let L = 0; const d = [0]; for (let i = 1; i < pts.length; i++) { L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); d.push(L); } if (L < 1) continue; const from = dir > 0 ? a : b, to = dir > 0 ? b : a, e = pts.length - 1, lane = { pts, d, L, from, to, v: SPEED[r.t] || 8, r, h0: Math.atan2(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]), h1: Math.atan2(pts[e][0] - pts[e - 1][0], pts[e][1] - pts[e - 1][1]), cars: [], sig: this.sig.has(key(N[to][0], N[to][1])), k, cells: new Set() }; own.push(lane); if (!this.out.has(from)) this.out.set(from, []); this.out.get(from).push(lane); for (let s = 0; s <= L; s += 25) { const [x, z] = pos(lane, s), c = `${Math.floor(x / 60)},${Math.floor(z / 60)}`; if (!this.grid.has(c)) this.grid.set(c, []); this.grid.get(c).push([lane, s]); lane.cells.add(c); } }
    }
  }
  remove(t) { for (const l of this.own.get(t.key) || []) { for (const c of [...l.cars]) this.drop(c); l.gone = true; const o = this.out.get(l.from); o.splice(o.indexOf(l), 1); if (!o.length) this.out.delete(l.from); for (const c of l.cells) { const g = this.grid.get(c)?.filter((q) => q[0] !== l); if (g?.length) this.grid.set(c, g); else this.grid.delete(c); } } this.own.delete(t.key); for (const c of this.cars) if (c.next?.gone) c.next = null; }
  green(l) { const ns = Math.abs(Math.cos(l.h1 - .5)) > .7, p = (this.t + (l.to * 7) % 9) % 28; return ns ? p < 12 : p > 14 && p < 26; }
  spawn(c, px, pz, fx, fz) {
    for (let t = 0; t < 6; t++) { const a = Math.random() * 6.283, r = this.first ? 20 + Math.random() * 170 : 110 + Math.random() * 90, x = px + Math.cos(a) * r, z = pz + Math.sin(a) * r, l = this.grid.get(`${Math.floor(x / 60)},${Math.floor(z / 60)}`); if (!l) continue; const [ln, s] = l[(Math.random() * l.length) | 0], [cx, cz] = pos(ln, s), d = Math.hypot(cx - px, cz - pz); if (d > 215 || (!this.first && (d < 95 || (d < 150 && (cx - px) * fx + (cz - pz) * fz > 0)))) continue; if (c.kind === 'bus' && !/primary|secondary|tertiary/.test(ln.r.t)) continue; if (ln.cars.some((o) => Math.abs(o.s - s) < o.L + c.L + 5)) continue; Object.assign(c, { on: true, l: ln, s, v: ln.v * .7, next: null, turn: null, wait: 0, honk: 0 }); ln.cars.push(c); const p = pos(ln, s); c.x = p[0]; c.z = p[1]; c.h = p[2]; c.y = this.g.top(c.x, c.z); return; }
  }
  drop(c) { c.on = false; c.x = 1e6; const a = c.l?.cars, i = a ? a.indexOf(c) : -1; if (i >= 0) a.splice(i, 1); }
  reset() { for (const c of this.cars) if (c.on) this.drop(c); this.first = true; }
  choose(c) { const l = c.l, all = this.out.get(l.to) || [], o = all.filter((n) => n.to !== l.from || all.length < 2); if (!o.length) return null; let best = null, bs = -1e9; for (const n of o) { const d = Math.atan2(Math.sin(n.h0 - l.h1), Math.cos(n.h0 - l.h1)); if (Math.abs(d) > 2.6) continue; const s = Math.cos(d) * .8 + Math.random() * 1.5 + (n.v - 6) * .08 - (n.k !== l.k ? .5 : 0) - (c.kind === 'bus' && !/primary|secondary|tertiary/.test(n.r.t) ? 5 : 0); if (s > bs) { bs = s; best = n; } } return best; }

  update(dt, bike, people) {
    this.t += dt; const px = bike.pos.x, pz = bike.pos.z, N = {}; let ev = null, close = 1e9;
    this.cars.forEach((c, i) => {
      if (!c.on || (c.x - px) ** 2 + (c.z - pz) ** 2 > 235 * 235) { if (c.on) this.drop(c); if (this.first || Math.random() < dt * 2) this.spawn(c, px, pz, bike.fx, bike.fz); if (!c.on) return; }
      const l = c.l; let gap = 60, want = l.v; for (const o of l.cars) if (o !== c && o.s > c.s) gap = Math.min(gap, o.s - c.s - o.L - c.L); const left = l.L - c.s; if (left < 45) { c.next ??= this.choose(c); if (c.next) for (const o of c.next.cars) gap = Math.min(gap, left + o.s - o.L - c.L); }
      if (left < 40 && c.next) { const d = Math.abs(Math.atan2(Math.sin(c.next.h0 - l.h1), Math.cos(c.next.h0 - l.h1))), vt = d > 1 ? 3.6 : d > .4 ? 6 : 20; want = Math.min(want, Math.sqrt(vt * vt + 2 * 2.2 * Math.max(0, left - 4))); } if (!c.next && left < 45) want = Math.min(want, Math.sqrt(4.4 * Math.max(0, left - 2)));
      if (l.sig && left > 5 && left < 45 && (this.out.get(l.to)?.length || 0) > 2 && !this.green(l)) gap = Math.min(gap, left - 7 - c.L + 2);
      // the bike, people and cars crossing in front
      const fx = Math.sin(c.h), fz = Math.cos(c.h), see = (x, z, r) => { const dx = x - c.x, dz = z - c.z, f = dx * fx + dz * fz, s = dx * fz - dz * fx; if (f > 0 && f < 26 && Math.abs(s) < c.W + r) gap = Math.min(gap, f - c.L - .9); };
      const bd = Math.hypot(px - c.x, pz - c.z); if (bd < 30) { see(px, pz, .55); see(px + bike.fx * bike.v * .7, pz + bike.fz * bike.v * .7, .4); } if (bd < 90) for (const a of people) if (a.on && Math.abs(a.x - c.x) < 24 && Math.abs(a.z - c.z) < 24) see(a.x, a.z, .3); if (left < 14 || c.s < 8) for (const o of this.cars) if (o !== c && o.on && o.l !== l && Math.abs(o.x - c.x) < 16 && Math.abs(o.z - c.z) < 16 && o.v > .3) see(o.x, o.z, .9);
      if (gap < 40) want = Math.min(want, Math.sqrt(Math.max(0, 2 * 3.4 * (gap - 1.6)))); if (gap < 1.4) want = 0; if (want < .2 && c.v < .2) { c.wait += dt; if (c.wait > 14 && gap > .2) { want = 1.5; if (c.wait > 17) c.wait = 0; } else if (c.wait > 7 && gap <= .2 && c.s > 1 && !l.cars.some((o) => o !== c && o.s <= c.s && c.s - o.s < o.L + c.L + .6)) c.s -= dt * .8; /* bumper against the bike: back off a little */ c.jam = (c.jam || 0) + dt; if (c.jam > 45 && (c.x - px) * bike.fx + (c.z - pz) * bike.fz < -6) { this.drop(c); return; } } else if (want > 1) c.wait = c.jam = 0;
      const a = THREE.MathUtils.clamp((want - c.v) * 1.6, -7.5, 2.1); c.v = Math.max(0, c.v + a * dt); c.pitch += (a * .006 - c.pitch) * Math.min(1, dt * 5); c.s += c.v * dt; c.brake = a < -.8 || c.v < .2;
      if (c.s >= l.L) { if (!c.next) { this.drop(c); return; } l.cars.splice(l.cars.indexOf(c), 1); c.s -= l.L; c.l = c.next; c.next = null; c.l.cars.push(c); }
      const p = pos(c.l, c.s), q = pos(c.l, Math.min(c.l.L, c.s + 2.5)), k = 1 - Math.exp(-dt * (2 + c.v * .55)); c.x += (p[0] - c.x) * k + (c.v > .1 ? fx * c.v * dt * (1 - k) : 0); c.z += (p[1] - c.z) * k + (c.v > .1 ? fz * c.v * dt * (1 - k) : 0); let th = Math.atan2(q[0] - c.x, q[1] - c.z); if (Math.hypot(q[0] - c.x, q[1] - c.z) < 1.2) th = p[2]; const dh = Math.atan2(Math.sin(th - c.h), Math.cos(th - c.h)); c.h += dh * Math.min(1, dt * Math.min(5, .3 + c.v * .7)); const nf = this.g.top(c.x + fx * c.L * .6, c.z + fz * c.L * .6), nb = this.g.top(c.x - fx * c.L * .6, c.z - fz * c.L * .6); c.y += ((nf + nb) / 2 - c.y) * Math.min(1, dt * 10); c.sl = (c.sl || 0) + (Math.atan2(nf - nb, c.L * 1.2) - (c.sl || 0)) * Math.min(1, dt * 7);
      // contact with the bike
      if (bd < c.L + 1.2) { const dx = px - c.x, dz = pz - c.z, f = dx * fx + dz * fz, s = dx * fz - dz * fx, g = Math.max(Math.abs(f) - c.L, Math.abs(s) - c.W); close = Math.min(close, g); if (g < .32 && Math.abs(bike.y - c.y) < 1.4) { const side = Math.abs(f) - c.L > Math.abs(s) - c.W, nx = side ? fx * Math.sign(f) : fz * Math.sign(s), nz = side ? fz * Math.sign(f) : -fx * Math.sign(s), rel = -((bike.fx * bike.v - fx * c.v) * nx + (bike.fz * bike.v - fz * c.v) * nz); ev = { car: c, nx, nz, rel, push: .34 - g }; } }
      const far = bd > 38, m = this.mesh[c.kind + (far ? '_far' : '')], n = N[c.kind + (far ? '_far' : '')] = (N[c.kind + (far ? '_far' : '')] || 0) + 1; E.set(-(c.sl || 0) - c.pitch, c.h, 0, 'YXZ'); M.makeRotationFromEuler(E); M.setPosition(c.x, c.y, c.z); m.setMatrixAt(n - 1, M); m.geometry.attributes.paint.setXYZ(n - 1, ...c.c);
    });
    this.first = false; for (const k in this.mesh) { const m = this.mesh[k]; m.count = N[k] || 0; m.visible = m.count > 0; m.instanceMatrix.needsUpdate = m.geometry.attributes.paint.needsUpdate = true; } this.close = close; return ev;
  }
}
const M = new THREE.Matrix4(), E = new THREE.Euler();
function offset(P, o) { return P.map(([x, z], i) => { const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [x - (b[1] - a[1]) / l * o, z + (b[0] - a[0]) / l * o]; }); }
function pos(l, s) { let i = 1; while (i < l.d.length - 1 && l.d[i] < s) i++; const a = l.pts[i - 1], b = l.pts[i], L = l.d[i] - l.d[i - 1] || 1, t = Math.min(1, Math.max(0, (s - l.d[i - 1]) / L)); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, Math.atan2(b[0] - a[0], b[1] - a[1])]; }
