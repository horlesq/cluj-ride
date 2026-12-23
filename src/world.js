import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { city as lit, U } from './shading.js';
import { MAT, Field } from './models.js';
import { hash } from './gen/buildings.js';

// Sky, sun, landmarks, and what the tiles bring along: street furniture, parked cars and shop signs (placed by src/gen/furniture.js).
export function buildSky(scene, renderer, q) {
  const dir = U.uSunD.value, sky = new Sky(), u = sky.material.uniforms; sky.scale.setScalar(4000); u.rayleigh.value = 1.25; u.mieCoefficient.value = .0045; u.mieDirectionalG.value = .8; u.sunPosition.value.copy(dir); if (u.showSunDisc) u.showSunDisc.value = false;
  // the sky never changes, so it is drawn once into a cube and reused as background and for reflections
  const rt = new THREE.WebGLCubeRenderTarget(q.sky, { type: THREE.HalfFloatType, generateMipmaps: false }), cc = new THREE.CubeCamera(1, 10000, rt), s = new THREE.Scene(); s.add(sky); const tm = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping; cc.update(renderer, s); scene.background = rt.texture; scene.backgroundIntensity = .8;
  const env = new THREE.Scene(), g = new THREE.SphereGeometry(50, 48, 32), c = [], p = g.attributes.position, v = new THREE.Vector3(), a = new THREE.Color(), top = new THREE.Color(.2, .42, .86), hor = new THREE.Color(.86, .9, .92), gnd = new THREE.Color(.2, .185, .16), city = new THREE.Color(.42, .38, .33), sc = new THREE.Color(1.3, 1.05, .74);
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).normalize(); if (v.y > .1) a.copy(hor).lerp(top, Math.min(1, ((v.y - .1) / .9) ** .55)); else if (v.y > -.05) a.copy(city).lerp(hor, Math.max(0, (v.y + .05) / .15)); else a.copy(city).lerp(gnd, Math.min(1, -v.y * 4)); const k = Math.max(0, v.dot(dir)) ** 12; a.lerp(sc, k * .8).multiplyScalar(1 + k * 2.2); c.push(a.r, a.g, a.b); }
  g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3)); env.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide }))); const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(env, .02).texture; scene.environmentIntensity = 1.2; renderer.toneMapping = tm;
  const sun = new THREE.DirectionalLight(0xffe0b5, 5.0); sun.castShadow = q.shadow > 0; const R = q.shadowR; U.uSR.value = q.shadow ? R : 1; if (q.shadow) { sun.shadow.mapSize.set(q.shadow, q.shadow); Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: 40, far: 420 }); sun.shadow.bias = -.0005; sun.shadow.normalBias = .07; sun.shadow.radius = 1.6; }
  scene.add(sun, sun.target); scene.fog = new THREE.Fog(0xb9c8d6, 1, 5000);
  const f = new THREE.Vector3(), r = new THREE.Vector3(), up = new THREE.Vector3(); return { sun, follow(pos, fx, fz) { // snapped to shadow texels so edges do not crawl
    const t = 2 * R / Math.max(1, q.shadow); f.set(pos.x + fx * R * .5, pos.y, pos.z + fz * R * .5); r.set(dir.z, 0, -dir.x).normalize(); up.crossVectors(dir, r); const a = Math.round(f.dot(r) / t) * t, b = Math.round(f.dot(up) / t) * t, d = f.dot(dir); f.set(0, 0, 0).addScaledVector(r, a).addScaledVector(up, b).addScaledVector(dir, d); sun.target.position.copy(f); sun.position.copy(f).addScaledVector(dir, 200); sun.updateMatrixWorld(); sun.target.updateMatrixWorld(); U.uSunC.value.copy(f); } };
}


const D = { lamp_old: [55, 330], lamp_new: [45, 420], signal: [50, 260], shelter: [60, 300], chimney: [70, 420], dormer: [90, 520], antenna: [0, 300], statue_man: [45, 260], statue_woman: [45, 260], cafe: [38, 160], parasol: [0, 320], planter: [40, 200], bench: [40, 170], pot: [40, 200], car: [26, 330], wire_pole: [45, 320], pylon: [140, 1500], dock: [45, 260], clujbike: [24, 190], roof_hut: [80, 700], roof_vents: [0, 260], fuel_roof: [80, 420], billboard: [45, 380], locker: [45, 220], bush: [32, 170], pg: [45, 230], goal: [50, 220], bin: [38, 200], sign: [38, 190], carpet: [40, 170], fountain: [60, 260], power: [60, 400] };
export function buildWorld(city, scene, geo, q) {
  for (const l of city.landmarks) { // always there: they are the skyline
    const far = geo[`${l.m}_far`], near = geo[l.m] || far; if (!near) { console.warn('no model', l.m); continue; } const lod = new THREE.LOD(); for (const [g, d] of [[near, 0], [far || near, l.m === 'matei_corvin' ? 90 : 320]]) { const m = new THREE.Mesh(g, MAT.solid); m.castShadow = m.receiveShadow = true; lod.addLevel(m, d); } if (/^cross|lupa|matei/.test(l.m)) lod.addLevel(new THREE.Object3D(), 1500); lod.position.set(l.x, l.y - .1, l.z); lod.rotation.y = l.r; lod.scale.setScalar(l.k); lod.updateMatrixWorld(true); scene.add(lod);
  }
  let turn = 0; const fields = {}, field = (n) => { if (n in fields) return fields[n]; const g = n.replace('car_', ''), [a, b] = D[n] || D[n.split('_')[0]] || [45, 190], far = geo[`${g}_far`] || geo[g]; if (!far) { console.warn('no model', n); return (fields[n] = null); } return (fields[n] = new Field(scene, a ? geo[g] : null, far, { dNear: a * q.detail, dFar: b * q.detail, shadow: !/antenna|chimney/.test(n) || q.shadow > 2000 })); }, signs = new Map();
  return { fields,
    add(t) { for (const n in t.items) field(n)?.add(t.key, ...t.items[n]); if (t.signs.length) { const m = signMesh(t.signs, q.lite ? .5 : 1); signs.set(t.key, m); scene.add(m); } t.items = t.signs = null; },
    remove(t) { for (const n in fields) fields[n]?.remove(t.key); const m = signs.get(t.key); if (m) { scene.remove(m); m.geometry.dispose(); m.material.map.dispose(); m.material.dispose(); signs.delete(t.key); } },
    // a few kinds per frame: a new tile makes all of them sort again, and doing that at once was a visible hitch
    update(p, f) { const all = Object.values(fields).filter(Boolean), m = f ? all.length : Math.ceil(all.length / 8); for (let i = 0; i < m; i++) all[turn++ % all.length].update(p, f); } };
}

function signMesh(S, K = 1) { // all signs of a tile share one text atlas
  const W = 2048, cw = 256, ch = 42, cols = W / cw, rows = Math.max(1, Math.ceil(S.length / cols)), cv = document.createElement('canvas'), H = rows * ch; cv.width = W * K; cv.height = Math.ceil(H * K); const g = cv.getContext('2d'), BG = [['#1f2a26', '#f3ead2'], ['#f2ede1', '#2a2622'], ['#5b1f1c', '#f5e6c8'], ['#22324a', '#f1efe6'], ['#c9a35a', '#2a2018'], ['#ffffff', '#1f5b3f'], ['#2b2b2b', '#ffffff']], F = ['600 26px Georgia, serif', '700 25px system-ui, sans-serif', '600 27px "Trebuchet MS", sans-serif', 'italic 600 27px Georgia, serif'];
  const p = [], uv = [], n = [], ix = []; g.scale(K, K); g.textAlign = 'center'; g.textBaseline = 'middle';
  S.forEach((s, i) => { const x = (i % cols) * cw, y = (i / cols | 0) * ch; if (y + ch > H) return; const h = hash(i * 71 + s[6].length), [b, f] = s[7] === 'pharmacy' ? ['#f4f7f4', '#1b7a45'] : BG[h * BG.length | 0]; g.fillStyle = b; g.fillRect(x, y, cw, ch); g.strokeStyle = f; g.globalAlpha = .35; g.strokeRect(x + 3, y + 3, cw - 6, ch - 6); g.globalAlpha = 1; g.fillStyle = f; g.font = F[hash(i * 13) * F.length | 0]; g.fillText(s[6], x + cw / 2, y + ch / 2 + 1, cw - 18);
    const k = p.length / 3, [X, Y, Z, nx, nz, w] = s, rx = nz * w / 2, rz = -nx * w / 2, y0 = Y - .23, y1 = Y + .23, d = .1; p.push(X - rx, y0, Z - rz, X + rx, y0, Z + rz, X + rx, y1, Z + rz, X - rx, y1, Z - rz); const u0 = (x + 1) / W, u1 = (x + cw - 1) / W, v0 = 1 - (y + ch - 1) / H, v1 = 1 - (y + 1) / H; uv.push(u0, v0, u1, v0, u1, v1, u0, v1); for (let q = 0; q < 4; q++) n.push(nx, 0, nz); ix.push(k, k + 1, k + 2, k, k + 2, k + 3);
    const e = k + 4, c = [(x + 6) / W, 1 - (y + 6) / H]; p.push(X - rx, y1, Z - rz, X + rx, y1, Z + rz, X + rx - nx * d, y1, Z + rz - nz * d, X - rx - nx * d, y1, Z - rz - nz * d); for (let q = 0; q < 4; q++) { uv.push(...c); n.push(0, 1, 0); } ix.push(e, e + 1, e + 2, e, e + 2, e + 3); });
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.onUpdate = () => { cv.width = cv.height = 0; t.onUpdate = null; }; const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); G.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3)); G.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); G.setIndex(ix); const m = new THREE.Mesh(G, lit(new THREE.MeshStandardMaterial({ map: t, roughness: .55 }), { key: 'sign' })); m.receiveShadow = true; return m;
}
