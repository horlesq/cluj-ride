import * as THREE from 'three';
import { city as lit } from './shading.js';
import { hash } from './gen/buildings.js';

// Pigeons on the squares: they walk and peck, and fly off in an arc when the bike comes close, then settle somewhere near.
const SPOTS = [[-14, 52], [22, 78], [38, 8], [-52, 40], [455, -40], [213, 40], [-165, -212], [230, -545], [430, 215], [-420, 130], [-2480, 1600], [1180, -300], [1650, 1050]];
export class Birds {
  constructor(scene, city, n) {
    this.city = city; this.n = n; const p = [], c = [], nn = [], N = 8, put = (v, q, m) => { p.push(...v); c.push(...q); nn.push(...m); }, G1 = [.13, .15, .18], G2 = [.19, .21, .25], GN = [.03, .1, .08], PU = [.12, .05, .11], WG = [.27, .29, .33], BAR = [.03, .03, .035], RD = [.42, .1, .07];
    // body: rings from tail to beak [height, forward, half width, half height, colour]; then legs, then the wings (two triangles and a dark bar each)
    const B = [[.118, -.2, .03, .006, BAR], [.118, -.15, .034, .012, G2], [.12, -.08, .052, .042, G2], [.125, 0, .062, .06, G2], [.135, .06, .055, .058, G1], [.168, .1, .034, .038, PU], [.196, .115, .024, .027, GN], [.212, .128, .024, .024, G1], [.21, .15, .012, .012, G1], [.203, .175, .003, .003, BAR]], at = ([y, z, r, h], k) => { const a = k / N * 6.2832; return [[Math.cos(a) * r, y + Math.sin(a) * h, z], [Math.cos(a), Math.sin(a), 0]]; };
    for (let i = 1; i < B.length; i++) for (let k = 0; k < N; k++) for (const [r, u] of [[i - 1, k], [i - 1, k + 1], [i, k], [i - 1, k + 1], [i, k + 1], [i, k]]) { const [v, m] = at(B[r], u); put(v, B[i][4], m); }
    for (const x of [-.022, .022]) for (const v of [[x - .005, .08, .015], [x + .005, .08, .015], [x, 0, .02], [x - .02, .004, .05], [x + .02, .004, .05], [x, .004, .005]]) put(v, RD, [0, 1, 0]);
    const body = p.length / 3; for (const s of [-1, 1]) for (const [q, ...t] of [[WG, [.03, .15, .07], [.03, .15, -.1], [.2, .15, -.06]], [G1, [.03, .15, .07], [.2, .15, -.06], [.17, .15, .05]], [BAR, [.06, .152, -.045], [.06, .152, -.07], [.18, .152, -.045]]]) for (const v of t) put([v[0] * s, v[1], v[2]], q, [s * .5, .86, 0]);
    const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); G.setAttribute('color', new THREE.Float32BufferAttribute(c, 3)); G.setAttribute('normal', new THREE.Float32BufferAttribute(nn, 3)); const w = new Float32Array(p.length / 3).fill(1, body); G.setAttribute('wing', new THREE.BufferAttribute(w, 1)); this.fl = new THREE.InstancedBufferAttribute(new Float32Array(n), 1); this.fl.setUsage(THREE.DynamicDrawUsage); G.setAttribute('fly', this.fl);
    const m = lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .7, side: THREE.DoubleSide }), { key: 'bird', vertexHead: 'attribute float wing, fly;', vertex: 'float bs = abs( position.x ); if ( wing > .5 ) { float fa = fly > .01 ? sin( uTime * 34. + fly * 50. ) * .95 : 0.; float side = sign( position.x ); float r = max( 0., bs - .03 ); float on = step( .01, fly ); transformed.x = side * mix( .06 + min( r, .06 ) * .25, .03 + r * cos( fa ), on ); transformed.y = position.y + mix( .012 - r * .42, r * sin( fa ), on ); }' });
    this.m = new THREE.InstancedMesh(G, m, n); this.m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); this.m.castShadow = true; this.m.frustumCulled = false; scene.add(this.m); this.b = []; this.home = null; this.o = new THREE.Object3D();
  }
  settle(s) { this.home = s; this.b = Array.from({ length: this.n }, (_, i) => { const a = hash(i * 3.3) * 6.28, r = Math.sqrt(hash(i * 7.1)) * 7; return { x: s[0] + Math.cos(a) * r, z: s[1] + Math.sin(a) * r, h: hash(i) * 6.28, t: hash(i * 9) * 3, f: 0 }; }); }
  update(dt, bike, time, sound) {
    let s = null, d = 95 ** 2; for (const q of SPOTS) { const e = (q[0] - bike.pos.x) ** 2 + (q[1] - bike.pos.z) ** 2; if (e < d) { d = e; s = q; } } if (s !== this.home && s) this.settle(s); this.m.visible = !!s; if (!s) { this.home = null; return; } const { o } = this, g = this.city.ground; let up = 0;
    this.b.forEach((b, i) => {
      if (b.f > 0) { b.f += dt / b.T; const k = Math.min(1, b.f); b.x = b.x0 + (b.x1 - b.x0) * k; b.z = b.z0 + (b.z1 - b.z0) * k; b.y = g.top(b.x, b.z) + Math.sin(k * Math.PI) * b.H; b.h = Math.atan2(b.x1 - b.x0, b.z1 - b.z0); if (k >= 1) b.f = 0; }
      else { const dx = b.x - bike.pos.x, dz = b.z - bike.pos.z, q = dx * dx + dz * dz, v = Math.abs(bike.v); if (q < (3 + v * .55) ** 2 && v > .7) { const l = Math.sqrt(q) || 1, a = Math.atan2(dx / l + bike.fx * .4, dz / l + bike.fz * .4) + (hash(i + time) - .5) * 1.3, r = 13 + hash(i * 3 + time) * 14; b.x0 = b.x; b.z0 = b.z; b.x1 = b.x + Math.sin(a) * r; b.z1 = b.z + Math.cos(a) * r; if (Math.hypot(b.x1 - this.home[0], b.z1 - this.home[1]) > 34 || g.kind(b.x1, b.z1) === 1) { b.x1 = this.home[0] + (hash(i * 5 + time) - .5) * 16; b.z1 = this.home[1] + (hash(i * 11 + time) - .5) * 16; } b.T = 1.7 + hash(i * 7) * 1.1; b.H = 3 + hash(i * 13 + time) * 3.5; b.f = .001; up++; } else { b.t -= dt; if (b.t < 0) { b.t = .8 + hash(i + time) * 3; b.w = hash(i * 2 + time) < .5; b.h += (hash(i * 4 + time) - .5) * 2.4; } if (b.w) { b.x += Math.sin(b.h) * dt * .32; b.z += Math.cos(b.h) * dt * .32; } b.y = g.top(b.x, b.z); } }
      const peck = !b.f && !b.w ? Math.max(0, Math.sin(time * 5 + i * 1.7)) * .55 : 0; o.position.set(b.x, b.y, b.z); o.rotation.set(b.f ? -.35 : peck, b.h, 0, 'YXZ'); o.scale.setScalar(1.15); o.updateMatrix(); this.m.setMatrixAt(i, o.matrix); this.fl.array[i] = b.f ? .02 + (i % 17) / 17 : 0;
    });
    this.m.instanceMatrix.needsUpdate = true; this.fl.needsUpdate = true; if (up) for (let k = 0; k < Math.min(5, up); k++) for (let j = 0; j < 4; j++) setTimeout(() => sound.hit(900 + k * 140, .05, .05, 1.2), k * 35 + j * 62);
  }
}
