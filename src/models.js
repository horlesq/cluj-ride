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

export function geometries(gltf) { const o = {}, seen = new Set(), raw = new Map(); gltf.scene.updateMatrixWorld(true); gltf.scene.traverse((m) => { if (m.isMesh) { let q = m; while (q && (!q.name || /^mesh_/.test(q.name))) q = q.parent; const n = q.name; if (seen.has(m.geometry)) m.geometry = raw.get(m.geometry).clone(); else { seen.add(m.geometry); raw.set(m.geometry, m.geometry.clone()); } for (const k of ['position', 'normal']) { const a = m.geometry.attributes[k]; if (!(a.array instanceof Float32Array)) { const f = new Float32Array(a.count * 3); for (let i = 0; i < a.count; i++) f.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3); m.geometry.setAttribute(k, new THREE.BufferAttribute(f, 3)); } } if (!m.matrixWorld.equals(I4)) m.geometry.applyMatrix4(m.matrixWorld); o[n] = m.geometry; } }); return o; }
const I4 = new THREE.Matrix4();

/** Many copies of static models. items: [x, y, z, yaw, scale, r, g, b]. Sorted into cells; per frame only nearby cells are drawn, close ones in detail. */
export class Field {
  constructor(scene, near, far, items, { dNear = 40, dFar = 260, cell = 60, shadow = true, mat = MAT.inst } = {}) {
    this.cells = new Map(); this.dN = dNear; this.dF = dFar; this.last = new THREE.Vector3(1e9, 0, 0); this.cell = cell; const m = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), s = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
    for (const it of items) { const k = `${Math.floor(it[0] / cell)},${Math.floor(it[2] / cell)}`; if (!this.cells.has(k)) this.cells.set(k, { x: (Math.floor(it[0] / cell) + .5) * cell, z: (Math.floor(it[2] / cell) + .5) * cell, it: [] }); m.compose(v.set(it[0], it[1], it[2]), q.setFromAxisAngle(up, it[3] || 0), s.setScalar(it[4] || 1)); this.cells.get(k).it.push({ x: it[0], z: it[2], y: it[1], m: m.toArray(new Float32Array(16)), c: [it[5] ?? 1, it[6] ?? 1, it[7] ?? 1] }); }
    const mk = (g, n, sh) => { const geo = g.clone(); const a = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3); a.setUsage(THREE.DynamicDrawUsage); geo.setAttribute('paint', a); const o = new THREE.InstancedMesh(geo, mat, n); o.instanceMatrix.setUsage(THREE.DynamicDrawUsage); o.castShadow = sh; o.receiveShadow = true; o.frustumCulled = false; o.count = 0; scene.add(o); return o; };
    const count = (d) => { let best = 0; for (const c of this.cells.values()) { let n = 0; for (const e of this.cells.values()) if (Math.hypot(e.x - c.x, e.z - c.z) < d + cell * 1.5) n += e.it.length; best = Math.max(best, n); } return Math.max(1, best); };
    this.A = near && mk(near, count(dNear), shadow); this.B = far && mk(far, count(dFar), false); this.shadow = shadow;
  }
  update(p, force) {
    if (!force && this.last.distanceToSquared(p) < 36) return; this.last.copy(p); let a = 0, b = 0; const put = (o, i, e) => { o.instanceMatrix.array.set(e.m, i * 16); o.geometry.attributes.paint.array.set(e.c, i * 3); };
    for (const c of this.cells.values()) { const d = Math.max(Math.abs(c.x - p.x), Math.abs(c.z - p.z)) - this.cell; if (d > this.dF) continue; for (const e of c.it) { const r = (e.x - p.x) ** 2 + (e.z - p.z) ** 2; if (e.off) continue; if (this.A && r < this.dN * this.dN && a < this.A.instanceMatrix.count) put(this.A, a++, e); else if (this.B && r < this.dF * this.dF && b < this.B.instanceMatrix.count) put(this.B, b++, e); } }
    for (const [o, n] of [[this.A, a], [this.B, b]]) if (o) { o.count = n; o.visible = n > 0; for (const t of [o.instanceMatrix, o.geometry.attributes.paint]) { t.clearUpdateRanges(); t.addUpdateRange(0, n * t.itemSize); t.needsUpdate = true; } }
  }
}
