import * as THREE from 'three';
import { tex } from './textures.js';

// Road surfaces as ribbons that follow the terrain, plus markings: centre lines, zebra crossings,
// painted bike lanes and tram rails. Footpaths are painted into the ground splat instead.
const CAR = new Set(['primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link',
  'residential', 'living_street', 'unclassified', 'service', 'motorway', 'trunk']);
const MAJOR = new Set(['primary', 'secondary', 'tertiary', 'trunk', 'motorway']);
const LIFT = 0.12;

class Ribbon {
  constructor() { this.p = []; this.c = []; this.uv = []; this.i = []; }
  get n() { return this.p.length / 3; }
  geometry() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    g.setIndex(this.i);
    g.computeVertexNormals();
    return g;
  }
}

// resample a polyline to points at most `step` metres apart, keeping its corners
function resample(p, step) {
  const out = [[p[0], p[1]]];
  for (let i = 2; i < p.length; i += 2) {
    const ax = p[i - 2], az = p[i - 1], bx = p[i], bz = p[i + 1];
    const L = Math.hypot(bx - ax, bz - az), n = Math.max(1, Math.ceil(L / step));
    for (let k = 1; k <= n; k++) out.push([ax + (bx - ax) * k / n, az + (bz - az) * k / n]);
  }
  return out;
}

// left/right offsets with mitred joints; y from the terrain (or the bridge deck)
function strip(rib, pts, w, off, yAt, color, lift = LIFT, uvMode = 'world') {
  const n = pts.length;
  if (n < 2) return;
  const base = rib.n;
  let dist = 0;
  for (let k = 0; k < n; k++) {
    const [x, z] = pts[k];
    const [px, pz] = pts[Math.max(0, k - 1)], [qx, qz] = pts[Math.min(n - 1, k + 1)];
    let d1x = x - px, d1z = z - pz, d2x = qx - x, d2z = qz - z;
    const l1 = Math.hypot(d1x, d1z) || 1, l2 = Math.hypot(d2x, d2z) || 1;
    if (k === 0) { d1x = d2x; d1z = d2z; }
    if (k === n - 1) { d2x = d1x; d2z = d1z; }
    let tx = d1x / (k === 0 ? l2 : l1) + d2x / (k === n - 1 ? l1 : l2), tz = d1z / (k === 0 ? l2 : l1) + d2z / (k === n - 1 ? l1 : l2);
    const tl = Math.hypot(tx, tz) || 1; tx /= tl; tz /= tl;
    // miter: scale by 1/cos(half angle), capped
    const nx = -tz, nz = tx;
    const s1x = -d2z / l2, s1z = d2x / l2;
    const cos = Math.max(0.5, Math.abs(nx * s1x + nz * s1z));
    if (k > 0) dist += l1;
    for (const side of [-1, 1]) {
      const o = off + side * w / 2;
      const vx = x + nx * o / cos, vz = z + nz * o / cos;
      rib.p.push(vx, yAt(vx, vz, k / (n - 1)) + lift, vz);
      rib.c.push(color[0], color[1], color[2]);
      if (uvMode === 'world') rib.uv.push(vx, vz);
      else rib.uv.push(side < 0 ? 0 : 1, dist);
    }
  }
  for (let k = 0; k < n - 1; k++) {
    const a = base + k * 2;
    rib.i.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
  }
}

export function buildRoads(city) {
  const G = city.ground;
  const asphalt = new Ribbon(), cobble = new Ribbon(), paint = new Ribbon(), rails = new Ribbon();
  const ASPH = [1, 1, 1], BIKE = [0.78, 0.33, 0.28], WHITE = [0.92, 0.92, 0.9], RAIL = [0.35, 0.33, 0.31];

  // junction points: any vertex shared by two car roads
  const key = (x, z) => `${Math.round(x * 2)},${Math.round(z * 2)}`;
  const count = new Map();
  for (const r of city.roads) {
    if (!CAR.has(r.t)) continue;
    for (let i = 0; i < r.p.length; i += 2) {
      const k = key(r.p[i], r.p[i + 1]);
      count.set(k, (count.get(k) || 0) + 1);
    }
  }
  const junctions = [];
  for (const r of city.roads) {
    if (!CAR.has(r.t)) continue;
    for (let i = 0; i < r.p.length; i += 2) if (count.get(key(r.p[i], r.p[i + 1])) > 1) junctions.push([r.p[i], r.p[i + 1]]);
  }
  const jgrid = new Map();
  for (const [x, z] of junctions) {
    const k = `${Math.floor(x / 20)},${Math.floor(z / 20)}`;
    if (!jgrid.has(k)) jgrid.set(k, []);
    jgrid.get(k).push(x, z);
  }
  const nearJunction = (x, z, r) => {
    const gx = Math.floor(x / 20), gz = Math.floor(z / 20);
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const l = jgrid.get(`${gx + a},${gz + b}`);
      if (!l) continue;
      for (let i = 0; i < l.length; i += 2) if ((l[i] - x) ** 2 + (l[i + 1] - z) ** 2 < r * r) return true;
    }
    return false;
  };

  const segments = []; // for street names and the minimap: [ax, az, bx, bz, roadIndex]
  city.roads.forEach((r, ri) => {
    const isCar = CAR.has(r.t);
    if (!isCar && r.t !== 'cycleway' && r.t !== 'tram') {
      for (let i = 2; i < r.p.length; i += 2) segments.push(r.p[i - 2], r.p[i - 1], r.p[i], r.p[i + 1], ri);
      return;
    }
    if (r.ly < 0) return;
    const pts = resample(r.p, 4);
    const yAt = r.b ? (x, z, t) => Math.max(G.at(x, z), r.b[0] + (r.b[1] - r.b[0]) * t) + 0.25 : (x, z) => G.at(x, z);
    if (r.t === 'tram') {
      strip(rails, pts, 0.09, -0.72, yAt, RAIL, LIFT + 0.03);
      strip(rails, pts, 0.09, 0.72, yAt, RAIL, LIFT + 0.03);
      return;
    }
    for (let i = 2; i < r.p.length; i += 2) segments.push(r.p[i - 2], r.p[i - 1], r.p[i], r.p[i + 1], ri);
    if (r.t === 'cycleway') {
      strip(asphalt, pts, r.w, 0, yAt, BIKE, LIFT + 0.015);
      return;
    }
    strip(r.s === 'cobble' ? cobble : asphalt, pts, r.w, 0, yAt, ASPH);
    // markings, kept clear of junctions
    const runs = [];
    let cur = [];
    for (const p of pts) {
      if (nearJunction(p[0], p[1], r.w * 0.5 + 5)) { if (cur.length > 1) runs.push(cur); cur = []; } else cur.push(p);
    }
    if (cur.length > 1) runs.push(cur);
    for (const run of runs) {
      if (r.c & 1) strip(paint, run, 1.3, r.w / 2 - 0.9, yAt, BIKE, LIFT + 0.02);
      if (r.c & 2) strip(paint, run, 1.3, -(r.w / 2 - 0.9), yAt, BIKE, LIFT + 0.02);
      if (MAJOR.has(r.t) && !r.o) {
        if (r.l >= 4 || r.t === 'primary') {
          strip(paint, run, 0.12, -0.12, yAt, WHITE, LIFT + 0.02);
          strip(paint, run, 0.12, 0.12, yAt, WHITE, LIFT + 0.02);
        } else dashed(paint, run, 0.12, 0, yAt, WHITE);
      }
      if (MAJOR.has(r.t) && r.l >= 4) {
        dashed(paint, run, 0.12, r.w / 4, yAt, WHITE);
        dashed(paint, run, 0.12, -r.w / 4, yAt, WHITE);
      }
    }
  });

  // zebra crossings
  for (const [x, z, ang, w] of city.props.crossing) {
    const ax = Math.cos(ang), az = Math.sin(ang); // road direction
    const cx = -az, cz = ax;                       // across the road
    const half = w / 2 - 0.3;
    for (let o = -half; o <= half; o += 1.0) {
      const sx = x + cx * o, sz = z + cz * o;
      const pts = [[sx - ax * 1.5, sz - az * 1.5], [sx + ax * 1.5, sz + az * 1.5]];
      strip(paint, pts, 0.5, 0, (px, pz) => G.at(px, pz), WHITE, LIFT + 0.025);
    }
  }

  const aMat = new THREE.MeshStandardMaterial({ map: tex('asphalt_02'), vertexColors: true, roughness: 0.9, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  worldUV(aMat, 6.0);
  const cMat = new THREE.MeshStandardMaterial({ map: tex('cobblestone_floor_07'), vertexColors: true, roughness: 0.85, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  worldUV(cMat, 2.5);
  const pMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
  const rMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.35, metalness: 0.8, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
  const group = new THREE.Group();
  group.name = 'roads';
  for (const [rib, mat] of [[asphalt, aMat], [cobble, cMat], [paint, pMat], [rails, rMat]]) {
    if (!rib.n) continue;
    const m = new THREE.Mesh(rib.geometry(), mat);
    m.receiveShadow = true;
    group.add(m);
  }
  return { group, segments: new Float32Array(segments) };
}

function dashed(rib, pts, w, off, yAt, col) {
  // 3 m dash, 6 m gap
  pts = resample(pts.flat(), 1);
  let acc = 0, on = [];
  for (let k = 0; k < pts.length; k++) {
    if (k > 0) acc += Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]);
    const phase = acc % 9;
    if (phase < 3) on.push(pts[k]);
    else { if (on.length > 1) strip(rib, on, w, off, yAt, col, LIFT + 0.02); on = []; }
  }
  if (on.length > 1) strip(rib, on, w, off, yAt, col, LIFT + 0.02);
}

function worldUV(mat, scale) {
  mat.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>',
      `diffuseColor *= texture2D(map, vMapUv / ${scale.toFixed(1)});`);
  };
}
