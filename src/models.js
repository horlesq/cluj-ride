import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { city as lit } from './shading.js';
import { track, ver } from './data.js';

// Models made in Blender (tools/blender). Their materials live in the vertices: colour, uv = (roughness, metalness), uv1 = (paintable, glowing),
// so a whole car or bike is one draw call and all of them share one shader.
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
export const load = (name) => track(loader.loadAsync(ver(`models/${name}.glb`)));

export function paintMaterial({ instanced = false, wind = false, glow = 1 } = {}) {
  return lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, metalness: 1 }), {
    key: `vp${instanced ? 'i' : ''}${wind ? 'w' : ''}${glow}`, vertexHead: `attribute vec2 uv1; varying vec4 vPB; varying vec3 vPaint; ${instanced ? 'attribute vec3 paint;' : ''}`, vertex: `vPB = vec4( uv.x, 1. - uv.y, uv1.x, 1. - uv1.y ); vPaint = ${instanced ? 'paint' : 'vec3( 1. )'};`, head: 'varying vec4 vPB; varying vec3 vPaint;',
    color: '#include <color_fragment>\ndiffuseColor.rgb *= mix( vec3( 1. ), vPaint, vPB.z );', rough: 'roughnessFactor = clamp( vPB.x, .05, 1. );', metal: 'metalnessFactor = vPB.y;', emissive: `totalEmissiveRadiance += diffuseColor.rgb * vPB.w * ${glow.toFixed(1)};`,
  });
}
export const MAT = {}; export function initMaterials() { MAT.solid = paintMaterial(); MAT.inst = paintMaterial({ instanced: true }); }

const READ = new WeakMap(); // reading a file moves its points into place, so it may happen only once
export function geometries(gltf) { if (READ.has(gltf)) return READ.get(gltf); const o = {}; READ.set(gltf, o); const seen = new Set(), raw = new Map(); gltf.scene.updateMatrixWorld(true); gltf.scene.traverse((m) => { if (m.isMesh) { let q = m; while (q && (!q.name || /^mesh_/.test(q.name))) q = q.parent; const n = q.name; if (seen.has(m.geometry)) m.geometry = raw.get(m.geometry).clone(); else { seen.add(m.geometry); raw.set(m.geometry, m.geometry.clone()); } for (const k of ['position', 'normal']) { const a = m.geometry.attributes[k]; if (!(a.array instanceof Float32Array)) { const f = new Float32Array(a.count * 3); for (let i = 0; i < a.count; i++) f.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3); m.geometry.setAttribute(k, new THREE.BufferAttribute(f, 3)); } } if (!m.matrixWorld.equals(I4)) m.geometry.applyMatrix4(m.matrixWorld); o[n] = m.geometry; } }); return o; }
const I4 = new THREE.Matrix4();

/** A second geometry on the same data: its own per-copy attributes, nothing duplicated in memory. */
export function share(g) { const o = new THREE.BufferGeometry(); for (const k in g.attributes) if (k !== 'paint') o.setAttribute(k, g.attributes[k]); o.setIndex(g.index); return o; }

/** Many copies of static models. items: [x, y, z, yaw, scale, r, g, b]. Sorted into cells; per frame only nearby cells are drawn, close ones in detail. */
export class Field {
  constructor(scene, near, far, { dNear = 40, dFar = 260, cell = 60, shadow = true, mat = MAT.inst } = {}) {
    this.cells = new Map(); this.dN = dNear; this.dF = dFar; this.last = new THREE.Vector3(1e9, 0, 0); this.cell = cell; this.scene = scene; this.mat = mat; this.A = near && this.mk(near, 24, shadow); this.B = far && this.mk(far, 64, false);
  }
  mk(g, n, sh) { const geo = share(g), a = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3); a.setUsage(THREE.DynamicDrawUsage); geo.setAttribute('paint', a); const o = new THREE.InstancedMesh(geo, this.mat, n); o.instanceMatrix.setUsage(THREE.DynamicDrawUsage); o.castShadow = sh; o.receiveShadow = true; o.frustumCulled = false; o.count = 0; o.visible = false; this.scene.add(o); return o; }
  grow(k) { const o = this[k], n = Math.ceil(o.instanceMatrix.count * 1.7), b = this.mk(o.geometry, n, o.castShadow); this.scene.remove(o); o.geometry.dispose(); o.dispose(); this[k] = b; }
  /** v = [x, y, z, yaw, scale(, r, g, b(, stretch sideways))] times n, s = 5, 8 or 9 values each */
  add(key, s, v) { const { cell } = this, C = new Map(); for (let i = 0; i < v.length; i += s) { const k = `${Math.floor(v[i] / cell)},${Math.floor(v[i + 2] / cell)}`; if (!C.has(k)) C.set(k, { x: (Math.floor(v[i] / cell) + .5) * cell, z: (Math.floor(v[i + 2] / cell) + .5) * cell, it: [] }); C.get(k).it.push(i); } this.cells.set(key, { s, v, C: [...C.values()] }); this.last.x = 1e9; }
  remove(key) { if (this.cells.delete(key)) this.last.x = 1e9; }
  update(p, force) {
    if (!force && this.last.distanceToSquared(p) < 36) return; this.last.copy(p); let a = 0, b = 0; const put = (k, i, s, v, e) => { if (i >= this[k].instanceMatrix.count) { const m = this[k].instanceMatrix.array, c = this[k].geometry.attributes.paint.array; this.grow(k); this[k].instanceMatrix.array.set(m); this[k].geometry.attributes.paint.array.set(c); } const m = this[k].instanceMatrix.array, o = i * 16, q = v[e + 4], c = Math.cos(v[e + 3]) * q, t = Math.sin(v[e + 3]) * q, w = s === 9 ? v[e + 8] : 1; m.fill(0, o, o + 16); m[o] = c * w; m[o + 2] = -t * w; m[o + 5] = q; m[o + 8] = t; m[o + 10] = c; m[o + 12] = v[e]; m[o + 13] = v[e + 1]; m[o + 14] = v[e + 2]; m[o + 15] = 1; const r = this[k].geometry.attributes.paint.array; if (s >= 8) { r[i * 3] = v[e + 5]; r[i * 3 + 1] = v[e + 6]; r[i * 3 + 2] = v[e + 7]; } else r[i * 3] = r[i * 3 + 1] = r[i * 3 + 2] = 1; };
    for (const { s, v, C } of this.cells.values()) for (const c of C) { const d = Math.max(Math.abs(c.x - p.x), Math.abs(c.z - p.z)) - this.cell; if (d > this.dF) continue; for (const e of c.it) { const r = (v[e] - p.x) ** 2 + (v[e + 2] - p.z) ** 2; if (this.A && r < this.dN * this.dN) put('A', a++, s, v, e); else if (this.B && r < this.dF * this.dF) put('B', b++, s, v, e); } }
    for (const [o, n] of [[this.A, a], [this.B, b]]) if (o) { o.count = n; o.visible = n > 0; for (const t of [o.instanceMatrix, o.geometry.attributes.paint]) { t.clearUpdateRanges(); t.addUpdateRange(0, n * t.itemSize); t.needsUpdate = true; } }
  }
}
