import * as THREE from 'three';
import { MAT } from './models.js';
import { NIGHT } from './shading.js';
import { KEY, C, at, ROW, TREE, WHEEL, YAW } from './gen/market.js';

/** Christmas market from 20 November to 6 January (?xmas=1 or 0 to see or hide it at other times). */
export const XMAS = (() => { const q = new URLSearchParams(location.search).get('xmas'); if (q) return q === '1'; const d = new Date(), m = d.getMonth(), n = d.getDate(); return m === 11 || (m === 10 && n >= 20) || (m === 0 && n <= 6); })();
const CAB = [[.75, .1, .1], [.95, .72, .2], [.12, .4, .22], [.9, .88, .82], [.16, .28, .6]], N = 14, R = 9.5;
export class Market {
  constructor(city, scene, geo) { Object.assign(this, { city, scene, geo }); this.g = null; this.a = 0; }
  add(t) {
    if (t.key !== KEY || this.g) return; const g = this.g = new THREE.Group(), G = this.city.ground, geo = this.geo, y = G.top(...WHEEL); let base = y; for (const [i, j] of [[-4, -2], [4, -2], [4, 2], [-4, 2]]) base = Math.min(base, G.top(WHEEL[0] + i, WHEEL[1] + j)); this.y = base + 11;
    const w = this.w = new THREE.Group(); w.position.set(WHEEL[0], this.y, WHEEL[1]); w.rotation.y = YAW; this.ring = new THREE.Mesh(geo.wheel_ring, MAT.solid); this.ring.castShadow = true; w.add(this.ring); const cg = geo.wheel_cabin.clone(); cg.setAttribute('paint', new THREE.InstancedBufferAttribute(new Float32Array(Array.from({ length: N }, (_, i) => CAB[i % CAB.length]).flat()), 3)); this.cab = new THREE.InstancedMesh(cg, MAT.inst, N); this.cab.castShadow = true; this.cab.frustumCulled = false; w.add(this.cab); g.add(w);
    // garlands from hut to hut across the lane, and strings of light around the tree
    const L = [], P = [], rope = (a, b, sag) => { const n = 14; let q = null; for (let i = 0; i <= n; i++) { const k = i / n, p = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k - sag * 4 * k * (1 - k), a[2] + (b[2] - a[2]) * k]; if (q) L.push(...q, ...p); q = p; if (i % 2) P.push(p[0], p[1] - .06, p[2]); } }, top = (u, s) => { const [x, z] = at(u, 4.5 * s); return [x, G.top(x, z) + 3.1, z]; };
    ROW.forEach((u, i) => { rope(top(u, -1), top(u, 1), .55); if (i && ROW[i] - ROW[i - 1] < 5) for (const s of [-1, 1]) rope(top(ROW[i - 1], s), top(u, s), .35); });
    const ty = G.top(...TREE); for (let i = 0; i < 110; i++) { const k = i / 110, r = 3.55 * (1 - k * .92), a = i * .62; P.push(TREE[0] + Math.cos(a) * r, ty + 1.4 + k * 11.2, TREE[1] + Math.sin(a) * r); }
    const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(L, 3)); g.add(new THREE.LineSegments(lg, this.lm ??= new THREE.LineBasicMaterial({ color: 0x1c1a18 }))); const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); this.pm ??= dots(NIGHT ? .55 : .16); g.add(new THREE.Points(pg, this.pm));
    const rp = []; for (let i = 0; i < 84; i++) { const a = i / 84 * Math.PI * 2; for (const s of [-.86, .86]) rp.push(Math.cos(a) * R, Math.sin(a) * R, s); } const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.Float32BufferAttribute(rp, 3)); this.ring.add(new THREE.Points(rg, this.pm)); this.spin(0); this.scene.add(g);
  }
  remove(t) { if (t.key !== KEY || !this.g) return; this.scene.remove(this.g); this.g.traverse((o) => { if (o.isPoints || o.isLineSegments) o.geometry.dispose(); }); this.cab.geometry.dispose(); this.cab.dispose(); this.g = null; }
  spin(dt) { this.a += dt * .11; this.ring.rotation.z = this.a; const m = this.cab.instanceMatrix.array; for (let i = 0; i < N; i++) { const a = this.a + i / N * Math.PI * 2, o = i * 16; m.fill(0, o, o + 16); m[o] = m[o + 5] = m[o + 10] = m[o + 15] = 1; m[o + 12] = Math.cos(a) * R; m[o + 13] = Math.sin(a) * R; } this.cab.instanceMatrix.needsUpdate = true; }
  /** metres to the tree or the lane of huts */
  far(p) { return this.g ? Math.min(Math.hypot(p.x - TREE[0], p.z - TREE[1]), Math.hypot(p.x - WHEEL[0], p.z - WHEEL[1]) + 12, Math.hypot(p.x - C[0], p.z - C[1])) : 1e9; }
  update(dt, p) { if (this.g && Math.hypot(p.x - WHEEL[0], p.z - WHEEL[1]) < 500) this.spin(dt); }
}
function dots(size) { const c = document.createElement('canvas'); c.width = c.height = 32; const g = c.getContext('2d'), r = g.createRadialGradient(16, 16, 0, 16, 16, 16); if (NIGHT) { r.addColorStop(0, 'rgba(255,246,225,1)'); r.addColorStop(.16, 'rgba(255,205,130,.9)'); r.addColorStop(.45, 'rgba(255,160,70,.2)'); r.addColorStop(1, 'rgba(255,140,40,0)'); } else { r.addColorStop(0, '#fff3d8'); r.addColorStop(.7, '#f3cf8e'); r.addColorStop(.8, 'rgba(240,200,130,0)'); r.addColorStop(1, 'rgba(240,200,130,0)'); } g.fillStyle = r; g.fillRect(0, 0, 32, 32); return new THREE.PointsMaterial({ size, map: new THREE.CanvasTexture(c), transparent: true, blending: NIGHT ? THREE.AdditiveBlending : THREE.NormalBlending, depthWrite: false, toneMapped: !NIGHT }); }
