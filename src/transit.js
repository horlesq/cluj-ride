import * as THREE from 'three';
import { MAT, share } from './models.js';
import { city as lit } from './shading.js';

// The real CTP network (tools/transit.py): every line runs its real way in both directions. All vehicles exist all the time as plain numbers
// moving along their line; those near the rider become real ones that brake for lights, cars, people and the bike, and stop where the line stops.
const LONG = new Set(['24', '24B', '35', '9', '30', '43P', '52', '8']), RARE = /N$|L$|^M/, V = 5.6; // average speed with stops, m/s
const KIND = { // pieces: model, distance of its middle behind the first one, half length; a joint piece hangs on the one in front
  bus: { L: 12, W: 1.28, front: 6, p: [['bus', 0, 6]] }, abus: { L: 17.9, W: 1.28, front: 5.2, p: [['abus_a', 0, 5.2], ['abus_b', 9.1, 3.9]] }, tram: { L: 25.4, W: 1.2, front: 4.6, p: [['tram_a', 0, 4.5], ['tram_b', 8.35, 3.7], ['tram_a', 16.7, 4.5]] },
};
const M = new THREE.Matrix4(), E = new THREE.Euler();

export class Transit {
  constructor(city, scene, geo, q, traffic) {
    const T = city.transit; city.transitLive = this; this.city = city; this.g = city.ground; this.tr = traffic; this.max = q.lite ? 4 : 9; this.stops = T.stops; this.t = 0; this.tick = 0; this.lines = T.lines.map((l) => {
      const n = l.p.length / 2, x = new Float32Array(n), z = new Float32Array(n), d = new Float32Array(n); let X = 0, Z = 0; for (let i = 0; i < n; i++) { X += l.p[2 * i]; Z += l.p[2 * i + 1]; x[i] = X / 10; z[i] = Z / 10; if (i) d[i] = d[i - 1] + Math.hypot(x[i] - x[i - 1], z[i] - z[i - 1]); }
      return { n: l.n, k: l.k, to: l.to, x, z, d, L: d[n - 1], s: l.s, sig: null, kind: l.k === 2 ? 'tram' : l.k === 1 || LONG.has(l.n) ? 'abus' : 'bus' };
    }); T.lines = null;
    this.v = []; this.lines.forEach((l, i) => { const gap = RARE.test(l.n) ? 5200 : l.k === 2 ? 3600 : 2900, n = Math.max(1, Math.round(l.L / gap)); for (let k = 0; k < n; k++) this.v.push({ l, s: ((k + ((i * .618) % 1)) / n) * l.L, real: null }); });
    this.real = []; this.mesh = {}; const cap = { bus: this.max, abus_a: this.max, abus_b: this.max, poles: this.max, tram_a: 6, tram_b: 3 };
    for (const k in cap) for (const f of ['', '_far']) { if (!geo[k + f]) continue; const g = share(geo[k + f]); g.setAttribute('paint', new THREE.InstancedBufferAttribute(new Float32Array(cap[k] * 3), 3)); const m = new THREE.InstancedMesh(g, MAT.inst, cap[k]); m.castShadow = !f; m.receiveShadow = true; m.frustumCulled = false; m.count = 0; scene.add(m); this.mesh[k + f] = m; }
    // displays: one picture with a row per vehicle
    const cv = document.createElement('canvas'); cv.width = 512; cv.height = 32 * this.max; this.cx = cv.getContext('2d'); this.tex = new THREE.CanvasTexture(cv); this.tex.colorSpace = THREE.SRGBColorSpace; this.tex.anisotropy = 4; const mat = lit(new THREE.MeshStandardMaterial({ color: 0, emissiveMap: this.tex, emissive: 0xffffff, emissiveIntensity: 1.5, roughness: .5 }), { key: 'led' });
    this.led = Array.from({ length: this.max }, (_, i) => { const g = new THREE.BufferGeometry(), P = [], U = [], N = [], v0 = 1 - (i + 1) / this.max, v1 = 1 - i / this.max; const quad = (a, b, c, d, n) => { P.push(...a, ...b, ...c, ...a, ...c, ...d); U.push(0, v0, 1, v0, 1, v1, 0, v0, 1, v1, 0, v1); for (let q = 0; q < 6; q++) N.push(...n); }; quad([-.95, -.12, 0], [.95, -.12, 0], [.95, .12, 0], [-.95, .12, 0], [0, 0, 1]); quad([-1.29, -.62, -2.6], [-1.29, -.62, -1], [-1.29, -.42, -1], [-1.29, -.42, -2.6], [-1, 0, 0]); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); const m = new THREE.Mesh(g, mat); m.visible = false; scene.add(m); return m; });
    this.free = this.led.map((_, i) => i); this.first = true;
  }
  /** position on a line: x, z, heading */
  at(l, s, o = []) { const d = l.d; s = Math.min(l.L, Math.max(0, s)); let a = 0, b = d.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (d[m] <= s) a = m; else b = m; } const t = (s - d[a]) / (d[b] - d[a] || 1); o[0] = l.x[a] + (l.x[b] - l.x[a]) * t; o[1] = l.z[a] + (l.z[b] - l.z[a]) * t; o[2] = Math.atan2(l.x[b] - l.x[a], l.z[b] - l.z[a]); return o; }
  /** the same for a bus that swings out around a rider who stands in its way: r.dev = [metres along the line, metres to the left] */
  way(r, s, o = []) { this.at(r.l, s, o); if (r.dev) { const d = Math.abs(s - r.dev[0]), t = Math.min(1, Math.max(0, (16 - d) / 12)), k = t * t * (3 - 2 * t) * r.dev[1]; o[0] += Math.cos(o[2]) * k; o[1] -= Math.sin(o[2]) * k; } return o; }
  /** Room to go around the rider, who stands f metres ahead of the front? The street has to be wide enough and nobody may come the other way. */
  around(r, fr, px, pz) {
    const G = this.g, p = []; let b = 1e9, at = 0, side = 0; for (let a = 0; a < 40; a += 1) { this.at(r.l, fr + a, p); const dx = px - p[0], dz = pz - p[1], d = Math.hypot(dx, dz); if (d < b) { b = d; at = fr + a; side = dx * Math.cos(p[2]) - dz * Math.sin(p[2]); } } if (b > r.K.W + .6 || at - fr < 14 || at > r.l.L - 20) return null;
    const D = side + r.K.W + .75; if (D > 3.6 || D < 0) return null; for (let a = -14; a <= 14; a += 2) { this.at(r.l, at + a, p); const k = D * Math.min(1, (16 - Math.abs(a)) / 12) + r.K.W; if (G.kind(p[0] + Math.cos(p[2]) * k, p[1] - Math.sin(p[2]) * k) !== 1 && G.deck(p[0], p[1]) < -100) return null; }
    this.at(r.l, at, p); const fx = Math.sin(p[2]), fz = Math.cos(p[2]), clear = (o) => { const dx = o.x - p[0], dz = o.z - p[1], f = dx * fx + dz * fz, q = dx * fz - dz * fx; return q < -1.6 || q > 9 || f < -26 || f > 70 || Math.cos(o.h - p[2]) > .5 && Math.abs(f) > 26; };
    return this.tr.cars.every((c) => !c.on || clear(c)) && this.real.every((o) => o === r || o.pose.every(clear)) ? [at, D] : null;
  }
  signals(l) { // where the line crosses a junction with lights: metres along, node
    if (l.sig) return l.sig; l.sig = []; const T = this.tr, C = new Map(); this.sigNodes ??= this.city.nodes.map((n, i) => [n, i]).filter(([n]) => T.sig.has(`${Math.round(n[0] / 24)},${Math.round(n[1] / 24)}`)); for (const [n, i] of this.sigNodes) { const k = `${Math.floor(n[0] / 12)},${Math.floor(n[1] / 12)}`; if (!C.has(k)) C.set(k, []); C.get(k).push(i); }
    let last = -99; const p = []; for (let s = 0; s < l.L; s += 3) { this.at(l, s, p); if (s - last < 38) continue; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (const i of C.get(`${Math.floor(p[0] / 12) + a},${Math.floor(p[1] / 12) + b}`) || []) { const n = this.city.nodes[i]; if (s - last >= 38 && Math.hypot(n[0] - p[0], n[1] - p[1]) < 7.5) { l.sig.push([s, i, p[2]]); last = s; } } } return l.sig;
  }
  reset() { for (const r of [...this.real]) this.drop(r); this.first = true; }
  drop(r) { r.v.s = r.s; r.v.real = null; this.real.splice(this.real.indexOf(r), 1); this.free.push(r.slot); this.led[r.slot].visible = false; }
  label(r) { const g = this.cx, y = r.slot * 32; g.fillStyle = '#050505'; g.fillRect(0, y, 512, 32); g.fillStyle = '#ffa733'; g.textBaseline = 'middle'; g.textAlign = 'left'; g.font = '700 28px system-ui, sans-serif'; g.fillText(r.l.n, 10, y + 17); const w = g.measureText(r.l.n).width + 26; g.font = '600 23px system-ui, sans-serif'; g.fillText(r.l.to.replace('Disp. ', 'Dispecerat ').toUpperCase(), w, y + 17, 502 - w); this.tex.needsUpdate = true; }

  update(dt, bike, people) {
    this.t += dt; const px = bike.pos.x, pz = bike.pos.z, p = [], cars = this.tr.cars; for (const v of this.v) if (!v.real) { v.s += V * dt; if (v.s > v.l.L) v.s -= v.l.L; }
    if ((this.tick -= dt) < 0 || this.first) { this.tick = .4;
      for (const v of this.v) { if (v.real || !this.free.length) continue; if (v.s < 24 || v.s > v.l.L - 20) continue; this.at(v.l, v.s, p); const d = Math.hypot(p[0] - px, p[1] - pz); if (d > 225 || (!this.first && d < 120 && (p[0] - px) * bike.fx + (p[1] - pz) * bike.fz > 0) || d < 26) continue; if (!this.g.tile?.(p[0], p[1])) continue;
        const K = KIND[v.l.kind]; let clear = true; for (const c of cars) if (c.on && Math.hypot(c.x - p[0], c.z - p[1]) < 11) { if (d > 90) this.tr.drop(c); else clear = false; } for (const r of this.real) if (Math.hypot(r.x - p[0], r.z - p[1]) < 26) clear = false; if (!clear || (v.l.k === 2 && this.real.filter((r) => r.l.k === 2).length > 2)) continue;
        const r = { v, l: v.l, K, s: v.s, sp: 4, slot: this.free.pop(), dwell: 0, dev: null, next: v.l.s.findIndex((q) => q[0] > v.s + 6), wait: 0, x: p[0], z: p[1], h: p[2], pose: K.p.map(() => ({ x: p[0], y: 0, z: p[1], h: p[2], pt: 0 })), open: 0, c: v.l.k === 2 ? [.78, .76, .72] : [.36, .1, .36] }; v.real = r; this.real.push(r); this.label(r); }
    }
    const n = {}, blobs = []; let ev = null; this.event = null;
    for (const r of [...this.real]) {
      const { l, K } = r, d0 = Math.hypot(r.x - px, r.z - pz); if (d0 > 245 || r.s > l.L - 6) { this.drop(r); continue; }
      const fr = r.s + K.front; this.way(r, fr, p); const fx = Math.sin(r.h), fz = Math.cos(r.h), X = p[0], Z = p[1]; let gap = 70, want = l.k === 2 ? 10.5 : 11.5; const h0 = p[2];
      for (const a of [8, 16, 26]) { this.at(l, fr + a, p); const k = Math.abs(Math.atan2(Math.sin(p[2] - h0), Math.cos(p[2] - h0))) / a; if (k > .008) want = Math.min(want, Math.sqrt(1.7 / k) + a * .12); }
      const see = (x, z, rad, len = 0) => { const dx = x - X, dz = z - Z, f = dx * fx + dz * fz, s = dx * fz - dz * fx; if (f > -.5 && f < 32 && Math.abs(s) < K.W + rad + .15) gap = Math.min(gap, f - len - .8); };
      if (r.dev && r.s - K.L > r.dev[0] + 17) r.dev = null; if (d0 < 60 && l.k !== 2 && this.tr.still > 1.5 && !r.dev && !(r.dwell > 0)) r.dev = this.around(r, fr, px, pz); if (r.dev && d0 < 60) { const q = []; want = Math.min(want, 4.5); for (let a = .5; a < 22; a += 1) { this.way(r, fr + a, q); if (Math.hypot(q[0] - px, q[1] - pz) < K.W + .4) { gap = a - .8; break; } } } else if (d0 < 45) { see(px, pz, .5); if (l.k !== 2 && this.tr.still > 0 && gap < 60 && gap > 12) gap = Math.max(1.6, gap - 14.6); /* room to go around */ if (gap < 40 && fx * bike.fx + fz * bike.fz > .5 && Math.abs(bike.v) > 1) gap = Math.max(1, gap - 5.5); } for (const c of cars) if (c.on && Math.abs(c.x - X) < 34 && Math.abs(c.z - Z) < 34) see(c.x, c.z, .75, c.L); if (d0 < 110) for (const a of people) if (a.on && Math.abs(a.x - X) < 26 && Math.abs(a.z - Z) < 26) see(a.x, a.z, .25); for (const o of this.real) if (o !== r) for (const q of o.pose) if (Math.abs(q.x - X) < 40 && Math.abs(q.z - Z) < 40) see(q.x, q.z, 1, 4.6);
      for (const [s, i, h] of this.signals(l)) { const left = s - fr; if (left > 1 && left < 48 && !this.tr.green({ h1: h, to: i })) gap = Math.min(gap, left - 7); }
      const st = l.s[r.next]; if (r.dwell > 0) { want = 0; r.dwell -= dt; r.open = Math.min(1, r.open + dt * 1.4); if (r.dwell <= 0) { r.next++; this.event = { doors: 0, d: d0 }; } } else { r.open = Math.max(0, r.open - dt * 1.4); if (st) { const left = st[0] - r.s - K.front * .45; if (left < -12) r.next++; else if (left < 60) { want = Math.min(want, Math.sqrt(Math.max(0, 2 * 1.15 * left))); if (left < .7 && r.sp < .8) { r.dwell = 7 + ((r.s * 7) % 6); this.event = { doors: 1, d: d0, bus: r }; } } } }
      if (gap < 45) want = Math.min(want, Math.sqrt(Math.max(0, 2 * 2.4 * (gap - 2)))); if (gap < 1.6) want = 0; if (want < .2 && r.dwell <= 0 && r.sp < .2) { r.wait += dt; if (r.wait > 20 && gap > .4) { want = 1.4; if (r.wait > 23) r.wait = 0; } if (r.wait > 9 && gap < .4 && d0 > 60) { this.drop(r); continue; } } else if (want > 1) r.wait = 0;
      const a = Math.max(-4.5, Math.min(l.k === 2 ? 1.0 : 1.15, (want - r.sp) * 1.3)); r.a = a; r.sp = Math.max(0, r.sp + a * dt); r.s += r.sp * dt;
      // pieces: each rides with two points on the line; the rear half of a bus turns around the joint
      K.p.forEach(([name, back, hl], i) => {
        const o = r.pose[i], s = r.s - back; let x1, z1, x2, z2, x, z, h; if (name === 'abus_b') { const q = r.pose[0]; x1 = q.x - Math.sin(q.h) * 5.1; z1 = q.z - Math.cos(q.h) * 5.1; this.way(r, r.s - 9, p); x2 = p[0]; z2 = p[1]; h = Math.atan2(x1 - x2, z1 - z2); x = x1; z = z1; } else { const w = name === 'tram_a' ? 2.6 : name === 'tram_b' ? 1.8 : 3; this.way(r, s + w, p); x1 = p[0]; z1 = p[1]; this.way(r, s - w, p); x2 = p[0]; z2 = p[1]; h = Math.atan2(x1 - x2, z1 - z2); x = (x1 + x2) / 2; z = (z1 + z2) / 2; }
        const cx = name === 'abus_b' ? x - Math.sin(h) * 3.6 : x, cz = name === 'abus_b' ? z - Math.cos(h) * 3.6 : z, sx = Math.sin(h), sz = Math.cos(h), y1 = this.g.top(cx + sx * 3, cz + sz * 3), y2 = this.g.top(cx - sx * 3, cz - sz * 3), k = Math.min(1, dt * 9); o.x = x; o.z = z; o.h = h; const yy = name === 'abus_b' ? (y1 + y2) / 2 + (y1 - y2) / 6 * 3.6 : (y1 + y2) / 2, pt = Math.atan2(y1 - y2, 6); o.y = o.y ? o.y + (yy - o.y) * k : yy; o.pt += (pt - o.pt) * k;
        const far = d0 > 55, key = name + (far ? '_far' : ''), m = this.mesh[key], turn = l.k === 2 && i === 2 ? Math.PI : 0; const put = (mm, key) => { const c = n[key] = (n[key] || 0) + 1; if (c > mm.instanceMatrix.count) { n[key]--; return; } E.set(turn ? o.pt : -o.pt - (i ? 0 : a * .004), h + turn, 0, 'YXZ'); M.makeRotationFromEuler(E); M.setPosition(x, o.y, z); mm.setMatrixAt(c - 1, M); mm.geometry.attributes.paint.setXYZ(c - 1, ...r.c); }; put(m, key); if (l.k === 1 && i === K.p.length - 1) { const kk = 'poles' + (far ? '_far' : ''); if (this.mesh[kk]) put(this.mesh[kk], kk); }
        for (let b = -hl; b <= hl + .1; b += 2.2) blobs.push(cx + sx * b, cz + sz * b); if (d0 < 24) { const dx = px - cx, dz = pz - cz, f = dx * sx + dz * sz, q = dx * sz - dz * sx, H = name === 'abus_b' ? 3.8 : hl + .2, g = Math.max(Math.abs(f) - H, Math.abs(q) - K.W); if (g < .32 && Math.abs(bike.y - o.y) < 1.6) { const side = Math.abs(f) - H > Math.abs(q) - K.W, nx = side ? sx * Math.sign(f) : sz * Math.sign(q), nz = side ? sz * Math.sign(f) : -sx * Math.sign(q), rel = -((bike.fx * bike.v - sx * r.sp) * nx + (bike.fz * bike.v - sz * r.sp) * nz); ev = { car: { v: r.sp, h, bus: 1, x: cx, z: cz }, nx, nz, rel, push: .34 - g }; } }
      });
      const o = r.pose[0], L = this.led[r.slot]; r.x = o.x; r.z = o.z; r.h = o.h; L.visible = d0 < 130; const f = l.k === 2 ? 4.34 : K.front + .09, up = l.k === 2 ? 2.9 : 2.71; L.position.set(o.x + Math.sin(o.h) * f, o.y + up + Math.sin(o.pt) * f, o.z + Math.cos(o.h) * f); L.rotation.set(-o.pt, o.h, 0, 'YXZ');
    }
    for (const k in this.mesh) { const m = this.mesh[k]; m.count = Math.min(m.instanceMatrix.count, n[k] || 0); m.visible = m.count > 0; if (m.visible) m.instanceMatrix.needsUpdate = m.geometry.attributes.paint.needsUpdate = true; } this.blobs = blobs; this.first = false; return ev;
  }
  /** the stop next to the rider, with the next arrivals: [name, [[number, to, minutes], ...]] */
  board(x, z, R = 16) {
    let b = R, i = -1; this.stops.forEach((s, k) => { const d = Math.hypot(s[0] - x, s[1] - z); if (d < b) { b = d; i = k; } }); if (i < 0) return null; const out = []; for (const l of this.lines) for (const [s, k] of l.s) if (k === i) { let m = 1e9; for (const v of this.v) if (v.l === l) { let d = s - (v.real ? v.real.s : v.s); if (d < -4) d += l.L; m = Math.min(m, d / V); } out.push([l.n, l.to, m / 60]); } out.sort((p, q) => p[2] - q[2]); return { i, name: this.stops[i][2], next: out };
  }
}
