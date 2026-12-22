import * as THREE from 'three';
import { city as lit } from './shading.js';
import { Buf, still } from './buf.js';

// The ground: terrain tiles (lawn, soil and park paths from a painted "splat" map), the street surfaces prepared by
// tools/city.py (asphalt, paving, cobbles, kerbs), road markings, tram rails, bridges and the river.
export const CAR = new Set(['primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'residential', 'living_street', 'unclassified', 'service', 'motorway', 'trunk']);
const MAJOR = new Set(['primary', 'secondary', 'tertiary', 'trunk', 'motorway']);
const TEX = `precision highp sampler2DArray; uniform sampler2DArray tAlb, tNor;
vec3 gN; float gR;
void surf( vec2 p, float l, float scale, float k, inout vec3 a, inout vec3 n, inout float r ) { vec2 q = p / scale; a = texture( tAlb, vec3( q, l ) ).rgb; vec3 t = texture( tNor, vec3( q, l ) ).rgb; n = vec3( ( t.x - .5 ) * k, 0., ( .5 - t.y ) * k ); r = t.z; }`;

function splat(city, R) {
  const [x0, z0, x1, z1] = city.bounds, cv = document.createElement('canvas'); cv.width = Math.ceil((x1 - x0) / R); cv.height = Math.ceil((z1 - z0) / R);
  const g = cv.getContext('2d'); g.setTransform(1 / R, 0, 0, 1 / R, -x0 / R, -z0 / R); g.fillStyle = '#400'; g.fillRect(x0, z0, x1 - x0, z1 - z0);
  const ring = (p) => { g.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]); g.closePath(); };
  const C = { wood: '#200', dirt: '#000', grass: '#f00', park: '#f00', pitch: '#f0f', playground: '#0f0' };
  for (const k of ['wood', 'dirt', 'park', 'grass', 'pitch', 'playground']) for (const a of city.areas) if (a.k === k) { g.beginPath(); ring(a.o); a.h.forEach(ring); g.fillStyle = C[k]; g.fill('evenodd'); }
  g.lineCap = g.lineJoin = 'round'; g.strokeStyle = '#0f0';
  for (const r of city.roads) if (!CAR.has(r.t) && r.t !== 'tram') { g.beginPath(); g.moveTo(r.p[0], r.p[1]); for (let i = 2; i < r.p.length; i += 2) g.lineTo(r.p[i], r.p[i + 1]); g.lineWidth = Math.max(r.w, 1.8); g.stroke(); }
  const t = new THREE.CanvasTexture(cv); t.flipY = false; t.anisotropy = 4; const sw = cv.width * R, sh = cv.height * R; t.onUpdate = () => { cv.width = cv.height = 0; t.onUpdate = null; }; return { t, b: new THREE.Vector4(x0, z0, 1 / sw, 1 / sh) };
}

export function buildGround(city, tex, lite) {
  const group = new THREE.Group(), G = city.ground, m = city.terrain, nrm = [0, 0, 0]; group.name = 'ground';
  const add = (geo, mat, order = 0) => { const o = new THREE.Mesh(still(geo), mat); o.receiveShadow = true; o.matrixAutoUpdate = false; o.renderOrder = order; group.add(o); return o; };
  // ---- terrain tiles; cells completely under a street are skipped
  const sp = splat(city, lite ? 2.2 : 1.2), uni = { tAlb: { value: tex.surfAlb }, tNor: { value: tex.surfNor }, tSplat: { value: sp.t }, uSB: { value: sp.b } };
  const tmat = lit(new THREE.MeshStandardMaterial({ roughness: 1, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 6 }), { key: 'terrain', uniforms: uni, head: `${TEX}\nuniform sampler2D tSplat; uniform vec4 uSB;`, map: `
vec3 sp = texture2D( tSplat, ( vCW.xz - uSB.xy ) * uSB.zw ).rgb; vec2 p = vCW.xz; float big = vnoise( p / 19. ) * .6 + vnoise( p / 5.3 ) * .4;
vec3 a1, a2, a3, n1, n2, n3; float r1, r2, r3; surf( p, 6., 2.2, .9, a1, n1, r1 ); surf( p.yx, 7., 3.7, 1.4, a2, n2, r2 ); surf( p, 8., 2.9, .8, a3, n3, r3 );
a1 *= mix( vec3( .78, .82, .7 ), vec3( 1.18, 1.1, .92 ), big ); if ( sp.b > .5 ) a1 *= .86 + .2 * step( .5, fract( p.x / 9. ) );
float lawn = clamp( sp.r * 1.15 - smoothstep( .45, .95, big ) * ( 1. - sp.r * .8 ) * .8, 0., 1. ), path = smoothstep( .35, .65, sp.g + ( vnoise( p * 1.7 ) - .5 ) * .35 );
diffuseColor.rgb = mix( mix( a2, a1, lawn ), a3, path ); gN = mix( mix( n2, n1, lawn ), n3, path ); gR = 1.;`, normal: 'normal = normalize( normal + ( viewMatrix * vec4( gN * exp( - vFogDepth * .02 ), 0. ) ).xyz );' });
  const S = 55, cov = (i, j) => { const k = j * (m.nx - 1) + i; return city.covered[k >> 3] >> (7 - (k & 7)) & 1; };
  for (let J = 0; J < m.nz - 1; J += S) for (let I = 0; I < m.nx - 1; I += S) {
    const w = Math.min(S, m.nx - 1 - I), h = Math.min(S, m.nz - 1 - J), p = new Float32Array((w + 1) * (h + 1) * 3), n = new Int8Array(p.length), ix = [];
    for (let j = 0, k = 0; j <= h; j++) for (let i = 0; i <= w; i++, k += 3) { const x = m.x0 + (I + i) * m.step, z = m.z0 + (J + j) * m.step; p[k] = x; p[k + 1] = G.h[(J + j) * m.nx + I + i]; p[k + 2] = z; G.normal(x, z, nrm); n[k] = nrm[0] * 127; n[k + 1] = nrm[1] * 127; n[k + 2] = nrm[2] * 127; }
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) if (!cov(I + i, J + j)) { const a = j * (w + 1) + i, b = a + 1, c = a + w + 1; ix.push(a, c, b, b, c, c + 1); }
    if (!ix.length) continue;
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(n, 3, true)); g.setIndex(ix); add(g, tmat, 2);
  }
  // ---- streets
  const smat = lit(new THREE.MeshStandardMaterial({ roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }), { key: 'street', uniforms: { tAlb: uni.tAlb, tNor: uni.tNor }, vertexHead: 'attribute float lay; flat varying float vL;', vertex: 'vL = lay;', head: `${TEX}\nflat varying float vL;`, map: `
float side = step( 15.5, vL ), l = vL - 16. * side; vec2 p = mix( vCW.xz, vec2( vCW.x + vCW.z, vCW.y ), side ); float sc = l < .5 ? 5.2 : l < 1.5 ? 2.3 : l < 2.5 ? 1.75 : l < 3.5 ? 1.7 : l < 4.5 ? 4. : 3.1;
vec3 a; surf( p, l, sc, l < .5 ? .7 : l > 1.5 && l < 2.5 ? 1.7 : 1., a, gN, gR ); float big = vnoise( vCW.xz / 13. ), mid = vnoise( vCW.xz / 2.7 );
if ( l < .5 ) { vec3 b, n; float r; surf( vCW.zx * .83 + 7.3, 0., 8.7, .5, b, n, r ); a = mix( a, b, .5 ) * mix( .84, 1.12, big ) * mix( .94, 1.05, mid ); a *= 1. - .16 * smoothstep( .72, .78, vnoise( vCW.xz / vec2( 7., 9. ) + 31. ) ); }
else a *= mix( .86, 1.08, big ) * mix( .95, 1.04, mid );
if ( l > 2.5 && l < 3.5 ) a *= 1. - .35 * smoothstep( .47, .5, abs( fract( ( vCW.x + vCW.z ) * .71 ) - .5 ) );
diffuseColor.rgb = a; gN *= 1. - side;`, rough: 'roughnessFactor = clamp( gR * 1.05, .45, 1. );', normal: `if ( vL > 15.5 ) normal = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) ); else normal = normalize( normal + ( viewMatrix * vec4( gN * exp( - vFogDepth * .025 ), 0. ) ).xyz );` });
  for (const c of city.streets) {
    if (c.water) { group.userData.water = c.p; continue; }
    const nv = c.p.length / 3, p = new Float32Array(c.p.length), n = new Int8Array(c.p.length);
    for (let k = 0; k < c.p.length; k += 3) { const x = c.p[k] / 100 + c.o[0], z = c.p[k + 2] / 100 + c.o[1]; p[k] = x; p[k + 1] = c.p[k + 1] / 200 + m.min; p[k + 2] = z; G.normal(x, z, nrm); n[k] = nrm[0] * 127; n[k + 1] = nrm[1] * 127; n[k + 2] = nrm[2] * 127; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(n, 3, true)); g.setAttribute('lay', new THREE.BufferAttribute(c.l, 1)); g.setIndex(new THREE.BufferAttribute(c.i, 1)); add(g, smat, 1).userData.street = nv;
  }
  city.streets = null;
  // ---- markings, rails and bridges
  const lines = markings(city), mmat = lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .75, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, transparent: true }), { key: 'mark', after: 'diffuseColor.a = smoothstep( .16, .42, vnoise( vCW.xz * 6. ) * .6 + vnoise( vCW.xz * 1.3 ) * .5 );' });
  mmat.depthWrite = false; for (const g of lines.paint) add(g, mmat, 3);
  if (lines.rails) add(lines.rails, lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .3, metalness: .85, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }), { key: 'rail' }), 3);
  const br = bridges(city); if (br) { const o = add(br, lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .9, side: THREE.DoubleSide }), { key: 'bridge' })); o.castShadow = true; }
  const w = water(group.userData.water, city); group.add(w.mesh);
  return { group, water: w };
}

class Rib {
  constructor() { this.p = new Buf(Float32Array); this.c = new Buf(Float32Array); this.i = new Buf(Uint32Array); }
  strip(pts, w, off, y, col) { // pts: [x, z]; keeps the width through corners
    const n = pts.length, base = this.p.length / 3; if (n < 2) return;
    for (let k = 0; k < n; k++) {
      const [x, z] = pts[k], a = pts[Math.max(0, k - 1)], b = pts[Math.min(n - 1, k + 1)]; let tx = b[0] - a[0], tz = b[1] - a[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
      for (const s of [-1, 1]) { const o = off + s * w / 2, X = x - tz * o, Z = z + tx * o; this.p.push(X, y(X, Z, k), Z); this.c.push(...col); }
    }
    for (let k = 0; k < n - 1; k++) { const a = base + 2 * k; this.i.push(a, a + 1, a + 2, a + 2, a + 1, a + 3); }
  }
  quad(a, b, c, d, col) { const o = this.p.length / 3; this.p.push(...a, ...b, ...c, ...d); for (let i = 0; i < 4; i++) this.c.push(...col); this.i.push(o, o + 1, o + 2, o, o + 2, o + 3); }
  geo() { if (!this.i.length) return null; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(this.p.done(), 3)); g.setAttribute('color', new THREE.BufferAttribute(this.c.done(), 3)); g.setIndex(new THREE.BufferAttribute(this.i.done(), 1)); g.computeVertexNormals(); return g; }
}
export function resample(p, step) {
  const out = [[p[0], p[1]]];
  for (let i = 2; i < p.length; i += 2) { const a = p[i - 2], b = p[i - 1], L = Math.hypot(p[i] - a, p[i + 1] - b), n = Math.max(1, Math.ceil(L / step)); for (let k = 1; k <= n; k++) out.push([a + (p[i] - a) * k / n, b + (p[i + 1] - b) * k / n]); }
  return out;
}

function markings(city) {
  const G = city.ground, W = [.86, .86, .83], RED = [.055, .2, .135], tiles = new Map(), rails = new Rib(), y = (x, z) => G.at(x, z) + .035;
  const rib = (p) => { const k = `${Math.floor(p[0] / 420)},${Math.floor(p[1] / 420)}`; if (!tiles.has(k)) tiles.set(k, new Rib()); return tiles.get(k); };
  // junctions = graph nodes with three or more car roads
  const deg = new Map(), car = (e) => CAR.has(city.roads[e[2]].t); for (const e of city.edges) if (car(e)) for (const n of [e[0], e[1]]) deg.set(n, (deg.get(n) || 0) + 1);
  for (const e of city.edges) {
    const r = city.roads[e[2]]; if (!car(e) || r.ly < 0) continue;
    let pts = resample(r.p.slice(e[3] * 2, e[4] * 2 + 2), 2); const len = (pts.length - 1) * 2, cut = (n) => deg.get(n) > 2 ? r.w * .5 + 3.5 : 0; const a = cut(e[0]), b = cut(e[1]); let d = 0; const D = pts.map((p, i) => { if (i) d += Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]); return d; }); pts = pts.filter((_, i) => D[i] >= a && D[i] <= d - b);
    if (pts.length < 3) continue; const R = rib(pts[0]), dash = (off, on, gap) => { for (let i = 0; i + on < pts.length; i += on + gap) R.strip(pts.slice(i, i + on + 1), .12, off, y, W); };
    if (r.c & 1) { R.strip(pts, 1.4, r.w / 2 - .85, y, RED); R.strip(pts, .1, r.w / 2 - 1.6, y, W); } if (r.c & 2) { R.strip(pts, 1.4, -(r.w / 2 - .85), y, RED); R.strip(pts, .1, -(r.w / 2 - 1.6), y, W); }
    const lanes = r.l || (MAJOR.has(r.t) ? 2 : 0); if (!MAJOR.has(r.t) && !(r.t === 'residential' && r.w > 7.5)) continue;
    if (!r.o) { if (lanes >= 4) { R.strip(pts, .12, -.13, y, W); R.strip(pts, .12, .13, y, W); } else dash(0, 1, 2); }
    for (let k = 1; k < lanes; k++) { const off = -r.w / 2 + r.w * k / lanes; if (Math.abs(off) > .4 || r.o) dash(off, 1, 2); }
    // stop line in front of traffic lights
  }
  for (const [x, z, a, w] of city.props.crossing) { const ax = Math.cos(a), az = Math.sin(a), R = rib([x, z]); for (let o = -w / 2 + .45; o <= w / 2 - .4; o += 1) { const cx = x - az * o, cz = z + ax * o; R.strip([[cx - ax * 1.6, cz - az * 1.6], [cx, cz], [cx + ax * 1.6, cz + az * 1.6]], .5, 0, y, W); } }
  for (const r of city.roads) if (r.t === 'tram') for (const o of [-.72, .72]) rails.strip(resample(r.p, 3), .08, o, (x, z) => G.at(x, z) + .04, [.5, .48, .45]);
  return { paint: [...tiles.values()].map((r) => r.geo()).filter(Boolean), rails: rails.geo() };
}

function bridges(city) {
  const R = new Rib(), G = city.ground, ASPH = [.095, .095, .1], CONC = [.42, .4, .37], IRON = [.03, .045, .04], RED = [.06, .2, .14];
  for (const r of city.roads) {
    if (!r.b) continue; const p = resample(r.p, 4), n = p.length, hw = r.w / 2, y = (k) => r.b[0] + (r.b[1] - r.b[0]) * k / (n - 1) + .06, top = r.t === 'cycleway' ? RED : CAR.has(r.t) ? ASPH : CONC;
    G.addDeck({ w: r.w + .4, pts: p.map(([x, z], k) => [x, y(k), z]) }); R.strip(p, r.w, 0, (x, z, k) => y(k), top); const side = [[], []];
    for (let k = 0; k < n; k++) { const a = p[Math.max(0, k - 1)], b = p[Math.min(n - 1, k + 1)]; let tx = b[0] - a[0], tz = b[1] - a[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; [-1, 1].forEach((s, i) => side[i].push([p[k][0] - tz * hw * s, y(k), p[k][1] + tx * hw * s])); }
    const over = p.some(([x, z], k) => y(k) - G.at(x, z) > 1.2), up = (q, d) => [q[0], q[1] + d, q[2]];
    for (const s of side) for (let k = 0; k < n - 1; k++) { const a = s[k], b = s[k + 1]; R.quad(up(a, .12), up(b, .12), up(b, -.7), up(a, -.7), CONC); if (!over || r.t === 'service' && r.w < 4) continue; R.quad(up(a, 1.02), up(b, 1.02), up(b, 1.1), up(a, 1.1), IRON); R.quad(up(a, .55), up(b, .55), up(b, .59), up(a, .59), IRON); const L = Math.hypot(b[0] - a[0], b[2] - a[2]), m = Math.max(1, Math.round(L / .5)); for (let i = 0; i < m; i++) { const t = i / m, u = t + .05 / L, q = (v) => [a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v, a[2] + (b[2] - a[2]) * v]; R.quad(up(q(t), .1), up(q(u), .1), up(q(u), 1.05), up(q(t), 1.05), IRON); } }
    for (let k = 0; k < n - 1; k++) R.quad(up(side[0][k], -.7), up(side[0][k + 1], -.7), up(side[1][k + 1], -.7), up(side[1][k], -.7), CONC);
  }
  return R.geo();
}

function water(p, city) {
  const g = new THREE.BufferGeometry(), n = new Int8Array(p.length); for (let i = 1; i < n.length; i += 3) n[i] = 127; g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(n, 3, true));
  const mat = lit(new THREE.MeshStandardMaterial({ color: 0x24382c, roughness: .07, metalness: .0, envMapIntensity: 1.6 }), { key: 'water', normal: `{ vec2 p = vCW.xz; float t = uTime, k = exp( - vFogDepth * .012 ); vec2 q = vec2( vnoise( p * .9 + vec2( t * .7, t * .3 ) ) - vnoise( p * .9 + vec2( t * .7 + .35, t * .3 ) ), vnoise( p * 2.1 - vec2( t * .4, t * .9 ) ) - vnoise( p * 2.1 - vec2( t * .4, t * .9 - .35 ) ) ); q += .4 * vec2( vnoise( p * 5. + t ) - .5, vnoise( p * 5.3 - t * 1.2 ) - .5 ); normal = normalize( normal + ( viewMatrix * vec4( q.x * .15 * k, 0., q.y * .15 * k, 0. ) ).xyz ); }`, after: 'reflectedLight.indirectSpecular *= 1.5;' });
  const mesh = new THREE.Mesh(g, mat); mesh.receiveShadow = true; return { mesh };
}
