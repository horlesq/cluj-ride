import * as THREE from 'three';
import { city as lit } from './shading.js';
import { hash } from './gen/buildings.js';

// Blades of grass on the open ground around the rider. One instanced tuft; the ground is walked in squares of 4 m, and squares that
// fall behind are planted again in front. Where the ground picture says soil, wood or path, the shader folds the tuft away.
const CELL = 4;
export class Grass {
  constructor(scene, ground, n, R) {
    this.g = ground; this.R = Math.ceil(R / CELL); const W = this.W = this.R * 2 + 1; this.per = Math.max(6, Math.floor(n / (W * W))); this.at = new Array(W * W).fill(null); const p = [], uv = [], nn = [];
    for (let i = 0; i < 9; i++) { const a = i * 2.4 + .3, r = .02 + (i * 5 % 9) * .017, x = Math.cos(a) * r, z = Math.sin(a) * r, h = .065 + (i * 37 % 10) * .0075, b = .008, ox = Math.cos(a * 1.7) * h * .5, oz = Math.sin(a * 1.7) * h * .5, c = Math.cos(a + 1.57) * b, s = Math.sin(a + 1.57) * b; p.push(x - c, 0, z - s, x + c, 0, z + s, x + ox, h, z + oz); uv.push(0, 0, 0, 0, 1, 1); for (let k = 0; k < 3; k++) nn.push(Math.cos(a) * .12, 1, Math.sin(a) * .12); }
    const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); G.setAttribute('normal', new THREE.Float32BufferAttribute(nn, 3)); G.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    const m = lit(new THREE.MeshStandardMaterial({ roughness: .9, side: THREE.DoubleSide }), { key: 'grass', vertexHead: 'uniform sampler2D uSplat; uniform vec4 uLB; varying vec2 vG;', vertex: `vec3 gp = vec3( instanceMatrix[ 3 ][ 0 ], instanceMatrix[ 3 ][ 1 ], instanceMatrix[ 3 ][ 2 ] ); vec3 sp = texture2D( uSplat, ( gp.xz - uLB.xy ) * uLB.zw ).rgb;
float gk = smoothstep( .14, .5, sp.r ) * ( 1. - smoothstep( .15, .45, sp.g ) ) * mix( 1., .45, step( .5, sp.b ) ), gd = 1. - smoothstep( ${(R * .55).toFixed(1)}, ${(R * .98).toFixed(1)}, distance( gp.xz, cameraPosition.xz ) ); transformed *= gk * gd; float gw = sin( uTime * 1.9 + gp.x * .7 + gp.z * .5 ) * .5 + sin( uTime * 3.7 + gp.x * 2.1 ) * .25; transformed.xz += gw * .035 * uv.y * gd; vG = vec2( uv.y, fract( gp.x * 3.17 + gp.z * 5.31 ) );`, head: 'varying vec2 vG;', normal: 'normal = normalize( ( viewMatrix * vec4( 0., 1., 0., 0. ) ).xyz );', color: `#include <color_fragment>
diffuseColor.rgb = mix( vec3( .1, .15, .035 ), mix( vec3( .2, .28, .07 ), vec3( .34, .34, .12 ), vG.y * vG.y * .8 ), vG.x );` });
    this.m = new THREE.InstancedMesh(G, m, W * W * this.per); this.m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); this.m.receiveShadow = true; this.m.frustumCulled = false; this.m.instanceMatrix.array.fill(0); scene.add(this.m); this.last = '';
  }
  update(x, z) {
    const ci = Math.floor(x / CELL), cj = Math.floor(z / CELL), k = `${ci},${cj}`; if (k === this.last) return; this.last = k; const { W, R, per, g } = this, A = this.m.instanceMatrix.array, md = (v) => ((v % W) + W) % W; let ch = false;
    for (let i = ci - R; i <= ci + R; i++) for (let j = cj - R; j <= cj + R; j++) {
      const s = md(i) * W + md(j), id = `${i},${j}`; if (this.at[s] === id) continue; this.at[s] = id; ch = true;
      for (let n = 0; n < per; n++) { const o = (s * per + n) * 16, h = hash(i * 131.7 + j * 71.3 + n * 9.1), h2 = hash(i * 17.3 + j * 211.9 + n * 5.7), X = (i + h) * CELL, Z = (j + h2) * CELL, on = g.kind(X, Z) === 0 && g.kind(X + .25, Z) === 0 && g.kind(X, Z + .25) === 0 && g.kind(X - .25, Z - .25) === 0, q = on ? .75 + h * .75 : 0, a = h2 * 6.28, c = Math.cos(a) * q, d = Math.sin(a) * q; A[o] = c; A[o + 1] = 0; A[o + 2] = -d; A[o + 3] = 0; A[o + 4] = 0; A[o + 5] = q; A[o + 6] = 0; A[o + 7] = 0; A[o + 8] = d; A[o + 9] = 0; A[o + 10] = c; A[o + 11] = 0; A[o + 12] = X; A[o + 13] = on ? g.at(X, Z) - .01 : -50; A[o + 14] = Z; A[o + 15] = 1; }
    }
    if (ch) this.m.instanceMatrix.needsUpdate = true;
  }
  reset() { this.at.fill(null); this.last = ''; }
}
