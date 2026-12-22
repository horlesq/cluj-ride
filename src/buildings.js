import * as THREE from 'three';
import { tex } from './textures.js';

// All buildings as three merged meshes: walls (procedural windows in the shader), tiled roofs, flat roofs.
const KIND = { core: 0, mid: 1, house: 2, block: 3, public: 4, industrial: 5, church: 6, small: 7 };
const tmpC = new THREE.Color();

function hash(n) { return ((Math.sin(n * 12.9898) * 43758.5453) % 1 + 1) % 1; }

export function buildBuildings(city) {
  let nWall = 0, nRoofT = 0, nRoofF = 0;
  for (const b of city.buildings) {
    nWall += (b.o.length / 2) * 4;
    for (const h of b.h) nWall += (h.length / 2) * 4;
    const tris = b.ri.length;
    if (b.r === 'flat') nRoofF += tris; else nRoofT += tris;
  }
  // walls: indexed quads
  const wp = new Float32Array(nWall * 3), wn = new Float32Array(nWall * 3), wuv = new Float32Array(nWall * 2);
  const wc = new Float32Array(nWall * 3), wf = new Float32Array(nWall * 4), wl = new Float32Array(nWall);
  const wi = new Uint32Array((nWall / 4) * 6);
  let v = 0, ii = 0;
  const colliders = []; // [ax, az, bx, bz] wall segments for physics
  const roofT = { p: new Float32Array(nRoofT * 3), c: new Float32Array(nRoofT * 3), n: 0 };
  const roofF = { p: new Float32Array(nRoofF * 3), c: new Float32Array(nRoofF * 3), n: 0 };

  for (const b of city.buildings) {
    const yb = b.y - 1.5, top = b.yt + b.wh;
    const seed = hash(b.id % 100000);
    tmpC.set(b.c);
    // a little per-building variation in brightness
    const k = 0.92 + seed * 0.14;
    const cr = tmpC.r * k, cg = tmpC.g * k, cb = tmpC.b * k;
    const kind = KIND[b.k] ?? 1;
    for (const ring of [b.o, ...b.h]) {
      const n = ring.length / 2;
      for (let i = 0; i < n; i++) {
        const ax = ring[2 * i], az = ring[2 * i + 1];
        const j = (i + 1) % n;
        const bx = ring[2 * j], bz = ring[2 * j + 1];
        const dx = bx - ax, dz = bz - az, len = Math.hypot(dx, dz);
        if (len < 0.05) continue;
        const nx = dz / len, nz = -dx / len;
        const quad = [[ax, yb, az, -len / 2, yb - b.yt], [bx, yb, bz, len / 2, yb - b.yt], [bx, top, bz, len / 2, b.wh], [ax, top, az, -len / 2, b.wh]];
        for (const q of quad) {
          wp[v * 3] = q[0]; wp[v * 3 + 1] = q[1]; wp[v * 3 + 2] = q[2];
          wn[v * 3] = nx; wn[v * 3 + 1] = 0; wn[v * 3 + 2] = nz;
          wuv[v * 2] = q[3]; wuv[v * 2 + 1] = q[4];
          wc[v * 3] = cr; wc[v * 3 + 1] = cg; wc[v * 3 + 2] = cb;
          wf[v * 4] = b.fh; wf[v * 4 + 1] = b.lv; wf[v * 4 + 2] = seed; wf[v * 4 + 3] = kind;
          wl[v] = len;
          v++;
        }
        const a0 = v - 4;
        wi[ii++] = a0; wi[ii++] = a0 + 2; wi[ii++] = a0 + 1;
        wi[ii++] = a0; wi[ii++] = a0 + 3; wi[ii++] = a0 + 2;
        colliders.push(ax, az, bx, bz, b.y - 2, top);
      }
    }
    // roof
    const R = b.r === 'flat' ? roofF : roofT;
    tmpC.set(b.rc);
    const rk = 0.9 + hash(b.id % 7777) * 0.2;
    for (const t of b.ri) {
      const o = R.n * 3;
      R.p[o] = b.rv[t * 3]; R.p[o + 1] = b.rv[t * 3 + 1] + top; R.p[o + 2] = b.rv[t * 3 + 2];
      R.c[o] = tmpC.r * rk; R.c[o + 1] = tmpC.g * rk; R.c[o + 2] = tmpC.b * rk;
      R.n++;
    }
  }

  const wallGeo = new THREE.BufferGeometry();
  wallGeo.setAttribute('position', new THREE.BufferAttribute(wp.subarray(0, v * 3), 3));
  wallGeo.setAttribute('normal', new THREE.BufferAttribute(wn.subarray(0, v * 3), 3));
  wallGeo.setAttribute('uv', new THREE.BufferAttribute(wuv.subarray(0, v * 2), 2));
  wallGeo.setAttribute('color', new THREE.BufferAttribute(wc.subarray(0, v * 3), 3));
  wallGeo.setAttribute('fac', new THREE.BufferAttribute(wf.subarray(0, v * 4), 4));
  wallGeo.setAttribute('wlen', new THREE.BufferAttribute(wl.subarray(0, v), 1));
  wallGeo.setIndex(new THREE.BufferAttribute(wi.subarray(0, ii), 1));
  wallGeo.computeBoundingSphere();
  const walls = new THREE.Mesh(wallGeo, wallMaterial());
  walls.castShadow = walls.receiveShadow = true;

  const roofMesh = (R, mat) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(R.p.subarray(0, R.n * 3), 3));
    g.setAttribute('color', new THREE.BufferAttribute(R.c.subarray(0, R.n * 3), 3));
    fixUpward(g);
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, mat);
    m.castShadow = m.receiveShadow = true;
    return m;
  };
  const tiled = roofMesh(roofT, roofMaterial(true));
  const flatR = roofMesh(roofF, roofMaterial(false));
  const group = new THREE.Group();
  group.add(walls, tiled, flatR);
  group.name = 'buildings';
  return { group, colliders: new Float32Array(colliders) };
}

// earcut output can face either way: make every roof triangle face up
function fixUpward(g) {
  const p = g.attributes.position.array;
  for (let i = 0; i < p.length; i += 9) {
    const ux = p[i + 3] - p[i], uz = p[i + 5] - p[i + 2];
    const vx = p[i + 6] - p[i], vz = p[i + 8] - p[i + 2];
    // y of cross(u, v) with y-up: uz*vx - ux*vz
    if (uz * vx - ux * vz < 0) {
      for (let k = 0; k < 3; k++) { const t = p[i + 3 + k]; p[i + 3 + k] = p[i + 6 + k]; p[i + 6 + k] = t; }
    }
  }
}

function roofMaterial(tiled) {
  const m = new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: tiled ? 0.8 : 0.95, metalness: 0,
    map: tiled ? tex('clay_roof_tiles_02') : tex('white_plaster_02'),
  });
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <map_fragment>', `vec4 rt = texture2D(map, vW.xz / ${tiled ? '2.6' : '4.0'});
diffuseColor.rgb *= ${tiled ? 'mix(vec3(1.0), rt.rgb * 1.9, 0.75)' : 'rt.rgb * 1.1'};`)
;
  };
  return m;
}

function wallMaterial() {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0, map: tex('white_plaster_02') });
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
attribute vec4 fac; attribute float wlen;
flat varying vec4 vFac; flat varying float vLen; varying vec2 vF;`)
      .replace('#include <uv_vertex>', '#include <uv_vertex>\nvFac = fac; vLen = wlen; vF = uv;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
flat varying vec4 vFac; flat varying float vLen; varying vec2 vF;
float h1(float n) { return fract(sin(n * 91.345) * 47453.21); }
// 0 = wall, 1 = glass, 2 = frame / sill, 3 = band (cornice, plinth); returns shade in .y
vec2 facade(vec2 f, vec4 fc, float len) {
  float fh = fc.x, lv = fc.y, sd = fc.z, kind = fc.w;
  float y = f.y;
  if (y < 0.0) return vec2(3.0, 0.75);                          // exposed foundation on slopes
  if (y > fh * lv + 0.5) return vec2(0.0, 1.0);                  // attic / parapet
  float fl = floor(y / fh), iy = y - fl * fh;
  float bay = kind > 2.5 && kind < 3.5 ? 2.8 : mix(2.9, 3.8, h1(sd * 13.0));
  if (kind > 6.5) return vec2(0.0, 1.0);                         // sheds, garages: plain
  if (kind > 5.5) {                                               // churches: tall pointed windows
    float wallH = fh * lv - 0.6;
    float cb = 5.5, cbx = fract((f.x + 100.0) / cb) - 0.5;
    float hw = 0.75, w0 = 3.2, w1 = wallH - 2.8;
    if (len < 4.0 || w1 < w0 + 2.0) return vec2(0.0, 1.0);
    float ax2 = abs(cbx * cb);
    float archY = w1 - hw * 1.6;
    bool inWin = ax2 < hw && y > w0 && (y < archY || pow(ax2 / hw, 1.3) + (y - archY) / (w1 - archY) < 1.0);
    if (inWin) return vec2(1.0, 0.3 + 0.2 * step(0.5, fract(y * 0.9)));
    if (ax2 < hw + 0.25 && y > w0 - 0.3 && y < w1 + 0.3) return vec2(3.0, 0.85);
    if (y < 1.0) return vec2(3.0, 0.8);
    return vec2(0.0, 1.0);
  }
  float u = f.x;
  float nb = floor((len - 1.2) / bay);
  if (nb < 1.0) return y < 0.6 ? vec2(3.0, 0.8) : vec2(0.0, 1.0);
  float span = nb * bay;
  float lu = u + span * 0.5;                                    // 0..span across the bays, centred
  if (lu < 0.0 || lu > span) return y < 0.6 ? vec2(3.0, 0.8) : vec2(0.0, 1.0);
  float bx = fract(lu / bay) - 0.5;
  float ww = (kind < 0.5 ? 0.38 : (kind > 3.5 && kind < 5.5 ? 0.62 : 0.44)) * bay * 0.5;
  bool shop = (kind < 0.5 || kind > 0.5 && kind < 1.5) && fl < 0.5 && h1(sd * 7.0 + floor(lu / bay)) > 0.25;
  float wb = shop ? 0.35 : fh * 0.32, wt = shop ? fh * 0.86 : fh * 0.84;
  if (shop) ww = bay * 0.36;
  float ax = abs(bx * bay);
  if (ax < ww && iy > wb && iy < wt) return vec2(1.0, h1(sd * 3.0 + fl * 1.7 + floor(lu / bay) * 0.37));
  if (ax < ww + 0.12 && iy > wb - 0.16 && iy < wt + 0.1) return vec2(2.0, 1.0);
  if (kind < 0.5 && iy > fh - 0.28) return vec2(3.0, 0.9);       // cornice line between floors
  if (y < 0.7) return vec2(3.0, 0.8);                            // plinth
  return vec2(0.0, 1.0);
}`)
      .replace('#include <map_fragment>', `
vec2 fz = facade(vF, vFac, vLen);
float plaster = texture2D(map, vec2(vF.x, vF.y) / 3.0).r;
diffuseColor.rgb *= mix(0.82, 1.08, plaster);
float isGlass = 0.0;
if (fz.x > 0.5 && fz.x < 1.5) {
  isGlass = 1.0;
  float lit = step(0.86, fz.y);
  diffuseColor.rgb = mix(vec3(0.07, 0.085, 0.1), vec3(0.16, 0.17, 0.18), fz.y) + lit * vec3(0.12, 0.09, 0.05);
} else if (fz.x > 1.5 && fz.x < 2.5) {
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.92, 0.9, 0.86), 0.65);
} else if (fz.x > 2.5) {
  diffuseColor.rgb *= fz.y;
}`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, 0.22, isGlass);')
      .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor = mix(metalnessFactor, 0.15, isGlass);');
  };
  return m;
}
