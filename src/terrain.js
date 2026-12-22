import * as THREE from 'three';
import { tex } from './textures.js';

// Ground: one grid mesh over the whole area. What the ground is made of (lawn, paving, asphalt,
// garden soil) comes from a "splat" canvas painted from the map, one pixel per SPLAT_RES metres.
const SPLAT_RES = 1.25;

const CAR = new Set(['primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link',
  'residential', 'living_street', 'unclassified', 'service', 'motorway', 'trunk']);

export function paintSplat(city) {
  const [x0, z0, x1, z1] = city.bounds;
  const w = Math.ceil((x1 - x0) / SPLAT_RES), h = Math.ceil((z1 - z0) / SPLAT_RES);
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const g = cv.getContext('2d');
  const s = 1 / SPLAT_RES;
  g.setTransform(s, 0, 0, s, -x0 * s, -z0 * s);
  g.fillStyle = '#000';
  g.fillRect(x0, z0, x1 - x0, z1 - z0);
  const ring = (p) => {
    g.moveTo(p[0], p[1]);
    for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]);
    g.closePath();
  };
  const poly = (a, col) => {
    g.beginPath(); ring(a.o); for (const hh of a.h) ring(hh);
    g.fillStyle = col; g.fill('evenodd');
  };
  // core streets and squares are paved: courtyards and the rest stay garden ground
  // the old town is paved wall to wall; then squares, green areas and pedestrian areas on top, in that order
  poly({ o: city.core, h: [] }, '#0f0');
  const COL = { square: '#0f0', grass: '#f00', park: '#f00', pitch: '#f00', wood: '#000', dirt: '#000', water: '#000', plaza: '#0f0', playground: '#0f0', asphalt: '#00f' };
  for (const k of ['square', 'wood', 'dirt', 'grass', 'park', 'pitch', 'water', 'plaza', 'playground', 'asphalt'])
    for (const a of city.areas) if (a.k === k) poly(a, COL[k]);
  g.lineCap = 'round'; g.lineJoin = 'round';
  const line = (r) => {
    g.beginPath(); g.moveTo(r.p[0], r.p[1]);
    for (let i = 2; i < r.p.length; i += 2) g.lineTo(r.p[i], r.p[i + 1]);
  };
  // pavements first (paving, wider than the road), then the road surface
  for (const r of city.roads) {
    if (r.t === 'tram') continue;
    line(r);
    if (CAR.has(r.t) && r.t !== 'service') { g.lineWidth = r.w + 5; g.strokeStyle = '#0f0'; g.stroke(); }
    else if (!CAR.has(r.t)) { g.lineWidth = r.w + (r.t === 'pedestrian' ? 1 : 0.4); g.strokeStyle = r.s === 'dirt' ? '#000' : (r.t === 'cycleway' ? '#00f' : '#0f0'); g.stroke(); }
  }
  for (const r of city.roads) {
    if (!CAR.has(r.t)) continue;
    line(r); g.lineWidth = r.w + 0.6; g.strokeStyle = '#00f'; g.stroke();
  }
  return cv;
}

export function buildTerrain(city) {
  const m = city.terrain, G = city.ground;
  const nx = m.nx, nz = m.nz;
  const pos = new Float32Array(nx * nz * 3);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const k = (j * nx + i) * 3;
    pos[k] = m.x0 + i * m.step;
    pos[k + 1] = G.h[j * nx + i];
    pos[k + 2] = m.z0 + j * m.step;
  }
  const idx = new Uint32Array((nx - 1) * (nz - 1) * 6);
  let o = 0;
  for (let j = 0; j < nz - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = j * nx + i, b = a + 1, c = a + nx, d = c + 1;
    idx[o++] = a; idx[o++] = c; idx[o++] = b;
    idx[o++] = b; idx[o++] = c; idx[o++] = d;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setIndex(new THREE.BufferAttribute(idx, 1));
  geo.computeVertexNormals();

  const splatCanvas = paintSplat(city);
  const splat = new THREE.CanvasTexture(splatCanvas);
  splat.colorSpace = THREE.NoColorSpace;
  splat.minFilter = THREE.LinearMipmapLinearFilter;
  splat.anisotropy = 4;
  const [x0, z0, x1, z1] = city.bounds;
  const mat = new THREE.MeshStandardMaterial({ roughness: 0.95, metalness: 0 });
  const uniforms = {
    uSplat: { value: splat },
    uB: { value: new THREE.Vector4(x0, z0, 1 / (splatCanvas.width * SPLAT_RES), 1 / (splatCanvas.height * SPLAT_RES)) },
    tGarden: { value: tex('grass_ground') },
    tLawn: { value: tex('lawn') },
    tLeafy: { value: tex('leafy_grass') },
    tPave: { value: tex('granite_tile_04') },
    tAsph: { value: tex('asphalt_02') },
  };
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vW;
uniform sampler2D uSplat, tGarden, tLawn, tLeafy, tPave, tAsph;
uniform vec4 uB;
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), f.x), f.y); }`)
      .replace('#include <map_fragment>', `
vec4 sp = texture2D(uSplat, (vW.xz - uB.xy) * uB.zw);
vec2 q = vW.xz;
float big = vnoise(q / 23.0) * 0.6 + vnoise(q / 7.0) * 0.4;
vec3 cGarden = mix(texture2D(tLawn, q / 2.7).rgb * vec3(0.95, 0.93, 0.8), texture2D(tGarden, q / 5.0).rgb, smoothstep(0.5, 0.85, big));
vec3 cLawn = mix(texture2D(tLawn, q / 2.5).rgb, texture2D(tLeafy, q / 3.0).rgb, smoothstep(0.62, 0.9, big) * 0.7) * mix(0.85, 1.1, big);
vec3 cPave = texture2D(tPave, q / 3.0).rgb * mix(0.9, 1.05, big);
vec3 cAsph = texture2D(tAsph, q / 6.0).rgb * mix(0.85, 1.05, big);
float wl = sp.r, wp = sp.g, wa = sp.b;
float wg = clamp(1.0 - wl - wp - wa, 0.0, 1.0);
diffuseColor.rgb *= cGarden * wg + cLawn * wl + cPave * wp + cAsph * wa;`);
  };
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  mesh.name = 'terrain';
  return { mesh, splatCanvas };
}
