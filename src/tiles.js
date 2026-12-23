import * as THREE from 'three';
import { TileGround, STEP } from './gen/format.js';
import { Q } from './gen/buildings.js';
import { ver } from './data.js';
import { U, NIGHT } from './shading.js';
import { XMAS } from './market.js';

// The city is cut into square tiles. The ones around the rider are loaded in full by a worker (src/tile-worker.js) and dropped again when they are
// far away; the light map and the painted ground live in two "ring" textures that hold exactly the loaded tiles.
export class Ground { // heights and surfaces wherever a tile is loaded, coarse heights everywhere else
  constructor(size, c, x0, z0, base) { this.size = size; this.map = new Map(); Object.assign(this, { c, x0, z0, base }); this.k = null; this.t = null; }
  tile(x, z) { const k = Math.floor(x / this.size) * 1000 + Math.floor(z / this.size); if (k !== this.k) { this.k = k; this.t = this.map.get(k) || null; } return this.t; }
  set(i, j, t) { const k = i * 1000 + j; if (t) this.map.set(k, t); else this.map.delete(k); this.k = null; }
  coarse(x, z) { const { c } = this, w = c.nx, fx = Math.min(Math.max((x - this.x0) / c.step, 0), w - 1.001), fz = Math.min(Math.max((z - this.z0) / c.step, 0), c.nz - 1.001), i = fx | 0, j = fz | 0, u = fx - i, v = fz - j, k = j * w + i, h = c.h; return this.base + ((h[k] * (1 - u) + h[k + 1] * u) * (1 - v) + (h[k + w] * (1 - u) + h[k + w + 1] * u) * v) / 50; }
  at(x, z) { const t = this.tile(x, z); return t ? t.at(x, z) : this.coarse(x, z); } top(x, z) { const t = this.tile(x, z); return t ? t.top(x, z) : this.coarse(x, z); } kind(x, z) { const t = this.tile(x, z); return t ? t.kind(x, z) : 0; } deck(x, z) { const t = this.tile(x, z); return t ? t.deck(x, z) : -1e9; }
}
const drop = function () { this.array = null; };
/** arrays from the worker -> geometry that forgets its copy once the graphics card has it */
export function geometry(q) { const g = new THREE.BufferGeometry(); for (const n in q.a) { const [a, s, norm] = q.a[n], b = new THREE.BufferAttribute(a, s, !!norm); b.onUpload(drop); g.setAttribute(n, b); } if (q.i) { const b = new THREE.BufferAttribute(q.i, 1); b.onUpload(drop); g.setIndex(b); } g.boundingSphere = new THREE.Sphere(new THREE.Vector3(q.ball[0], q.ball[1], q.ball[2]), q.ball[3]); return g; }

class Ring { // N x N tiles in one repeating texture: tile (i, j) sits at (i mod N, j mod N)
  constructor(renderer, n, px, type, uniform) { this.r = renderer; this.n = n; this.px = px; this.type = type; const w = n * px, t = this.t = new THREE.DataTexture(type === THREE.HalfFloatType ? new Uint16Array(w * w * 4) : new Uint8Array(w * w * 4), w, w, THREE.RGBAFormat, type); t.minFilter = t.magFilter = THREE.LinearFilter; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; renderer.initTexture(t); t.image = { width: w, height: w, data: null }; uniform.value = t; this.pos = new THREE.Vector2(); }
  put(i, j, data) { const m = (v) => ((v % this.n) + this.n) % this.n, s = new THREE.DataTexture(data, this.px, this.px, THREE.RGBAFormat, this.type); s.needsUpdate = true; this.pos.set(m(i) * this.px, m(j) * this.px); this.r.copyTextureToTexture(s, this.t, null, this.pos); s.dispose(); }
}

export class Tiles {
  /** use: list of { add(tile), remove(tile) } for everything that lives on tiles */
  constructor(city, scene, renderer, q, mats, use) {
    Object.assign(this, { city, scene, q, mats, use }); this.S = city.tile; this.R = q.tiles; this.n = 2 * q.tiles + 1; this.live = new Map(); this.wait = new Map(); this.done = []; this.c = null; [this.i0, this.j0, this.i1, this.j1] = city.tiles;
    this.light = new Ring(renderer, this.n, q.lightPx, THREE.HalfFloatType, U.uLight); this.paint = new Ring(renderer, this.n, q.paintPx, THREE.UnsignedByteType, U.uSplat); U.uLB.value.set(0, 0, 1 / (this.n * this.S), 1 / (this.n * this.S));
    this.workers = []; this.turn = 0; this.idle = 0; // on phones a worker is closed when it has nothing to do: that gives its memory back
    this.worker = (k) => (this.workers[k] ??= (() => { const w = new Worker(new URL('./tile-worker.js', import.meta.url), { type: 'module' }); w.onmessage = ({ data }) => this.got(data); w.onerror = (e) => console.error('tile worker', e.message); return w; })());
  }
  inside(i, j) { return i >= this.i0 && i < this.i1 && j >= this.j0 && j < this.j1; }
  got(d) { const w = this.wait.get(d.id); if (!w) return; if (d.error) { console.error('tile', d.id, d.error); this.wait.delete(d.id); this.failed = performance.now(); return; } this.done.push(d); }
  loaded(x, z) { return this.live.has(`${Math.floor(x / this.S)}_${Math.floor(z / this.S)}`); }
  get busy() { return this.wait.size; }

  /** once per frame: which tiles are needed, take in at most `max` finished ones */
  update(x, z, max = 1) {
    const S = this.S, i = Math.floor(x / S), j = Math.floor(z / S), c = this.c; let moved = !c;
    if (c && (i !== c[0] || j !== c[1])) { const m = Math.max(Math.abs(x - (c[0] + .5) * S), Math.abs(z - (c[1] + .5) * S)); moved = m > S / 2 + 45 || max > 1; } // not back and forth at a border
    if (moved || this.failed && performance.now() - this.failed > 4000) {
      if (moved) this.c = [i, j]; this.failed = 0; const [a, b] = this.c, R = this.R, want = []; for (let u = a - R; u <= a + R; u++) for (let v = b - R; v <= b + R; v++) if (this.inside(u, v)) want.push([u, v]); const keep = new Set(want.map((t) => t.join('_')));
      for (const [k, t] of this.live) if (!keep.has(k)) this.remove(k, t); for (const k of this.wait.keys()) if (!keep.has(k)) this.wait.delete(k); this.done = this.done.filter((d) => keep.has(d.id));
      want.sort((p, q) => Math.hypot((p[0] + .5) * S - x, (p[1] + .5) * S - z) - Math.hypot((q[0] + .5) * S - x, (q[1] + .5) * S - z)); for (const [u, v] of want) { const id = `${u}_${v}`; if (this.live.has(id) || this.wait.has(id)) continue; this.wait.set(id, 1); this.worker(this.turn++ % this.q.workers).postMessage({ id, url: new URL(ver(`data/t/${id}.bin`), document.baseURI).href, size: S, base: this.city.base, ln: this.q.lightPx, sp: this.q.paintPx, photo: this.q.photo, lite: !!this.q.lite, night: NIGHT, xmas: XMAS }); }
    }
    if (this.wait.size) this.idle = 0; else if (this.q.lite && this.workers.length && ++this.idle > 90) { for (const w of this.workers) w?.terminate(); this.workers = []; }
    for (let k = 0; k < max && this.done.length; k++) { const d = this.done.shift(); if (this.wait.delete(d.id)) this.add(d); }
  }
  add(d) {
    const [i, j] = d.id.split('_').map(Number), t = { ...d, i, j, key: d.id, group: new THREE.Group(), photo: [] }, S = this.S, s = 1 / Q; t.group.position.set(...d.O); t.group.scale.setScalar(s); t.group.updateMatrixWorld(true); this.light.put(i, j, d.light); this.paint.put(i, j, d.paint);
    for (const q of d.geos) { const m = this.mats[q.mat]; if (q.mat === 'photo' && !m) { t.photo.push(q); this.mats.wantPhotos?.(); continue; } this.mesh(t, q, m); }
    t.ground = new TileGround(d.O, S, d.h, d.surf, d.decks); this.city.ground.set(i, j, t.ground); this.scene.add(t.group); this.live.set(d.id, t); for (const u of this.use) u.add?.(t); t.geos = t.light = t.paint = null;
  }
  mesh(t, q, m) { const g = geometry(q), o = q.lines ? new THREE.LineSegments(g, m) : new THREE.Mesh(g, m); o.castShadow = !!q.shadow; o.receiveShadow = !q.lines; if (m.depthMat) o.customDepthMaterial = m.depthMat; o.renderOrder = q.order || 0; o.matrixAutoUpdate = false; o.name = q.mat; t.group.add(o); o.updateMatrixWorld(true); }
  photosReady() { for (const t of this.live.values()) { for (const q of t.photo) this.mesh(t, q, this.mats.photo); t.photo = []; } }
  remove(k, t) { for (const u of this.use) u.remove?.(t); this.scene.remove(t.group); for (const o of t.group.children) o.geometry.dispose(); this.city.ground.set(t.i, t.j, null); this.live.delete(k); }
}

/** The view beyond the loaded tiles: coarse ground with satellite colours, simple buildings, and the hills around the city. */
export class Far {
  constructor(city, scene, far, mats) {
    this.live = new Map(); const S = city.tile, [x0, z0, x1, z1] = city.bounds, c = far.find((q) => q.kind === 'coarse'), o = far.find((q) => q.kind === 'outer'), n = S / c.step, V = n + 1, group = new THREE.Group(), B = new Map(far.filter((q) => q.kind === 'far').map((q) => [q.key.join('_'), q])); group.name = 'far'; const at = (i, j) => city.base + c.h[Math.min(c.nz - 1, Math.max(0, j)) * c.nx + Math.min(c.nx - 1, Math.max(0, i))] / 50;
    const ix = []; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const a = j * V + i, b = a + 1, d = a + V; ix.push(a, d, b, b, d, d + 1); } const rim = []; for (let i = 0; i < V; i++) rim.push(i); for (let j = 1; j < V; j++) rim.push(j * V + n); for (let i = n - 1; i >= 0; i--) rim.push(n * V + i); for (let j = n - 1; j > 0; j--) rim.push(j * V); rim.forEach((a, k) => { const b = rim[(k + 1) % rim.length], A = V * V + k, C = V * V + (k + 1) % rim.length; ix.push(a, b, A, b, C, A); }); const index = new THREE.BufferAttribute(Uint16Array.from(ix), 1);
    for (let i = city.tiles[0]; i < city.tiles[2]; i++) for (let j = city.tiles[1]; j < city.tiles[3]; j++) {
      const N = V * V + rim.length, p = new Float32Array(N * 3), m = new Int8Array(N * 4), a0 = (i - city.tiles[0]) * n, b0 = (j - city.tiles[1]) * n; let y0 = 1e9, y1 = -1e9; const put = (k, a, b, d) => { const x = x0 + (a0 + a) * c.step, z = z0 + (b0 + b) * c.step, y = at(a0 + a, b0 + b) - .6 - d, dx = at(a0 + a - 1, b0 + b) - at(a0 + a + 1, b0 + b), dz = at(a0 + a, b0 + b - 1) - at(a0 + a, b0 + b + 1), l = Math.hypot(dx, 2 * c.step, dz); p[k * 3] = x; p[k * 3 + 1] = y; p[k * 3 + 2] = z; m[k * 4] = dx / l * 127; m[k * 4 + 1] = 2 * c.step / l * 127; m[k * 4 + 2] = dz / l * 127; y0 = Math.min(y0, y); y1 = Math.max(y1, y); };
      for (let b = 0; b < V; b++) for (let a = 0; a < V; a++) put(b * V + a, a, b, 0); rim.forEach((v, k) => put(V * V + k, v % V, v / V | 0, 9)); const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3).onUpload(drop)); g.setAttribute('normal', new THREE.BufferAttribute(m, 4, true).onUpload(drop)); g.setIndex(index); g.boundingSphere = new THREE.Sphere(new THREE.Vector3((i + .5) * S, (y0 + y1) / 2, (j + .5) * S), S * .71 + (y1 - y0) / 2);
      const k = `${i}_${j}`, G = new THREE.Group(); G.add(new THREE.Mesh(g, mats.farGround)); const f = B.get(k); if (f) { const v = f.p.length / 3, P = new Int16Array(v * 4), h = new THREE.BufferGeometry(); let a = 1e9, b = -1e9; for (let e = 0; e < v; e++) { P[e * 4] = f.p[e * 3]; P[e * 4 + 1] = f.p[e * 3 + 1]; P[e * 4 + 2] = f.p[e * 3 + 2]; a = Math.min(a, P[e * 4 + 1]); b = Math.max(b, P[e * 4 + 1]); } h.setAttribute('position', new THREE.BufferAttribute(P, 4).onUpload(drop)); h.setAttribute('ck', new THREE.BufferAttribute(f.c.slice(), 4).onUpload(drop)); h.setIndex(new THREE.BufferAttribute(f.i.slice(), 1).onUpload(drop)); h.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, (a + b) / 2, 0), S * .75 * Q + (b - a) / 2); const o = new THREE.Mesh(h, mats.farHouse); o.position.set(...f.O); o.scale.setScalar(1 / Q); G.add(o); }
      G.updateMatrixWorld(true); for (const m of G.children) { m.matrixAutoUpdate = false; m.name = 'far'; } group.add(G); this.live.set(k, G);
    }
    { // hills around, with a hole where the city is
      const N = o.nx * o.nz, p = new Float32Array(N * 3), m = new Int8Array(N * 4), ix = [], H = (i, j) => city.base + o.h[Math.min(o.nz - 1, Math.max(0, j)) * o.nx + Math.min(o.nx - 1, Math.max(0, i))] / 20; for (let j = 0; j < o.nz; j++) for (let i = 0; i < o.nx; i++) { const k = j * o.nx + i, x = o.x0 + i * o.step, z = o.z0 + j * o.step, dx = H(i - 1, j) - H(i + 1, j), dz = H(i, j - 1) - H(i, j + 1), l = Math.hypot(dx, 2 * o.step, dz), d = Math.max(x0 - x, x - x1, z0 - z, z - z1); p[k * 3] = x; p[k * 3 + 1] = H(i, j) - (d < 0 ? 14 : d < 1 ? 5 : 0); p[k * 3 + 2] = z; m[k * 4] = dx / l * 127; m[k * 4 + 1] = 2 * o.step / l * 127; m[k * 4 + 2] = dz / l * 127; if (i < o.nx - 1 && j < o.nz - 1 && !(x >= x0 && x + o.step <= x1 && z >= z0 && z + o.step <= z1)) ix.push(k, k + o.nx, k + 1, k + 1, k + o.nx, k + o.nx + 1); }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(m, 4, true)); g.setIndex(ix); const h = new THREE.Mesh(g, mats.farHills); h.frustumCulled = false; h.name = 'hills'; group.add(h);
    }
    scene.add(group);
  }
  add(t) { const g = this.live.get(t.key); if (g) g.visible = false; } remove(t) { const g = this.live.get(t.key); if (g) g.visible = true; }
}
void STEP;
