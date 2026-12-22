import * as THREE from 'three';
import { city as lit } from './shading.js';
import { load } from './models.js';
import { track, ver } from './data.js';
import { CAR } from './ground.js';

// Pedestrians: MakeHuman characters walking with CMU motion capture. The poses are in one texture (bones x frames), so the GPU
// animates everybody and a crowd costs one draw call per character. They stroll along footpaths and pavements near the player.
const SKIN = `attribute vec4 skinIndex, skinWeight, iP, iA; uniform highp sampler2D tPose; uniform float uB;
mat4 bone( float b, float f ) { ivec2 c = ivec2( int( b ) * 3, int( f ) ); vec4 a = texelFetch( tPose, c, 0 ), d = texelFetch( tPose, c + ivec2( 1, 0 ), 0 ), e = texelFetch( tPose, c + ivec2( 2, 0 ), 0 ); return mat4( a.x, d.x, e.x, 0., a.y, d.y, e.y, 0., a.z, d.z, e.z, 0., a.w, d.w, e.w, 1. ); }
mat4 skinM() { float n = iA.y - iA.x, t = fract( iA.z ) * n, f = floor( t ), g = mod( f + 1., n ), k = t - f; f += iA.x; g += iA.x; mat4 m = mat4( 0. ); for ( int i = 0; i < 4; i ++ ) { float w = skinWeight[ i ]; if ( w > .01 ) m += ( bone( skinIndex[ i ], f ) * ( 1. - k ) + bone( skinIndex[ i ], g ) * k ) * w; } return m; }
mat3 yaw( float a ) { float c = cos( a ), s = sin( a ); return mat3( c, 0., - s, 0., 1., 0., s, 0., c ); }`;

export async function buildPeople(city, scene, q) {
  const names = q.people > 40 ? ['ana', 'ioana', 'elena', 'maria', 'andrei', 'mihai', 'victor', 'vasile', 'tudor'] : ['ana', 'elena', 'maria', 'andrei', 'mihai', 'vasile'];
  const [info, buf, ...gl] = await Promise.all([track(fetch(ver('models/people.json')).then((r) => r.json())), track(fetch(ver('models/walk.bin')).then((r) => r.arrayBuffer()).then((b) => (new Uint8Array(b)[0] === 0x1f ? new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : b))), ...names.map(load)]);
  const cast = names.map((n, i) => {
    const I = info[n], nb = I.bones.length, fr = I.idle[1], t = new THREE.DataTexture(new Uint16Array(buf, I.off, nb * 3 * 4 * fr), nb * 3, fr, THREE.RGBAFormat, THREE.HalfFloatType); t.needsUpdate = true; const g = {}; let map;
    gl[i].scene.traverse((o) => { if (!o.isMesh) return; const far = o.name.includes('_far') || o.parent?.name?.includes('_far'), geo = o.geometry.clone(), order = o.skeleton.bones.map((b) => I.bones.indexOf(b.name)), p = geo.attributes.position, P = new Float32Array(p.count * 3), v = new THREE.Vector3(), S = new Float32Array(p.count * 4), uv = geo.attributes.uv, UV = new Float32Array(p.count * 2), bi = o.skeleton.boneInverses[0].clone(), M = o.skeleton.bones[0]; M.updateWorldMatrix(true, false); bi.premultiply(M.matrixWorld);
      map ??= o.material.map; const tr = o.material.map; for (let k = 0; k < p.count; k++) { v.fromBufferAttribute(p, k).applyMatrix4(bi); P.set([v.x, v.y, v.z], k * 3); for (let j = 0; j < 4; j++) S[k * 4 + j] = Math.max(0, order[geo.attributes.skinIndex.getComponent(k, j)]); UV.set([uv.getX(k) * tr.repeat.x + tr.offset.x, uv.getY(k) * tr.repeat.y + tr.offset.y], k * 2); }
      const G = new THREE.InstancedBufferGeometry(); G.setIndex(geo.index); G.setAttribute('position', new THREE.BufferAttribute(P, 3)); G.setAttribute('normal', geo.attributes.normal); G.setAttribute('uv', new THREE.BufferAttribute(UV, 2)); G.setAttribute('skinIndex', new THREE.BufferAttribute(S, 4)); G.setAttribute('skinWeight', geo.attributes.skinWeight); g[far ? 'far' : 'near'] = G; });
    map.repeat.set(1, 1); map.offset.set(0, 0); map.anisotropy = 4;
    const uni = { tPose: { value: t }, uB: { value: nb } }, begin = 'mat4 sk = skinM(); mat3 yw = yaw( iP.w ); vec3 transformed = yw * ( ( sk * vec4( position, 1. ) ).xyz * iA.w ) + iP.xyz;';
    const mat = lit(new THREE.MeshStandardMaterial({ map, roughness: .82, alphaTest: .4, side: THREE.DoubleSide }), { key: 'people', color: 'if ( length( vViewPosition ) < 1.9 && fract( 52.98 * fract( dot( floor( gl_FragCoord.xy ), vec2( .0671, .00584 ) ) ) ) > ( length( vViewPosition ) - .9 ) ) discard;', uniforms: uni, vertexHead: SKIN, beginNormal: 'vec3 objectNormal = yaw( iP.w ) * mat3( skinM() ) * normal;', begin });
    const dm = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map, alphaTest: .4 }); dm.onBeforeCompile = (s) => { Object.assign(s.uniforms, uni); s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\n${SKIN}`).replace('#include <begin_vertex>', begin); };
    const mk = (geo, n, sh) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4), b = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); a.setUsage(THREE.DynamicDrawUsage); b.setUsage(THREE.DynamicDrawUsage); geo.setAttribute('iP', a); geo.setAttribute('iA', b); const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.castShadow = sh; m.receiveShadow = true; m.customDepthMaterial = dm; geo.instanceCount = 0; scene.add(m); return { m, a, b, geo }; };
    return { I, near: mk(g.near, 24, true), far: mk(g.far, 40, false), n: 0, f: 0 };
  });
  // ---- where people walk
  const G = city.ground, paths = [], grid = new Map(), add = (pts, w) => { let L = 0; const d = [0]; for (let i = 1; i < pts.length; i++) { L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); d.push(L); } if (L < 14) return; const p = { pts, d, L, w }; paths.push(p); for (let s = 0; s < L; s += 30) { const [x, z] = along(p, s); const k = `${Math.floor(x / 60)},${Math.floor(z / 60)}`; if (!grid.has(k)) grid.set(k, []); const l = grid.get(k); if (!l.includes(p)) l.push(p); } };
  for (const r of city.roads) {
    const P = []; for (let i = 0; i < r.p.length; i += 2) P.push([r.p[i], r.p[i + 1]]); if (r.t === 'pedestrian') { add(P, 3); add(P.map((p) => [...p]), 4); } else if (r.t === 'footway') add(P, .8);
    else if (CAR.has(r.t) && r.t !== 'service' && !r.b) for (const s of [-1, 1]) { const o = (r.w / 2 + 1.25) * s; add(P.map(([x, z], i) => { const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [x - (b[1] - a[1]) / l * o, z + (b[0] - a[0]) / l * o]; }), .5); }
  }
  const crowd = []; for (let i = 0; i < q.people; i++) crowd.push({ c: cast[i % cast.length], on: false, ph: Math.random(), s: .95 + Math.random() * .09, x: 1e6, z: 0, y: 0, h: 0, v: 0 });
  const spawn = (a, px, pz, fx, fz, first) => { for (let t = 0; t < 8; t++) { const an = Math.random() * 6.283, r = first ? 12 + Math.random() * 85 : 60 + Math.random() * 45, x = px + Math.cos(an) * r, z = pz + Math.sin(an) * r; if (!first && r < 80 && (x - px) * fx + (z - pz) * fz > 0) continue; const l = grid.get(`${Math.floor(x / 60)},${Math.floor(z / 60)}`); if (!l) continue; const p = l[(Math.random() * l.length) | 0]; let s = Math.random() * p.L; const w = along(p, s); if (Math.hypot(w[0] - px, w[1] - pz) > 115 || (!first && Math.hypot(w[0] - px, w[1] - pz) < 45) || G.kind(w[0], w[1]) === 1) continue; Object.assign(a, { p, sd: s, dir: Math.random() < .5 ? 1 : -1, off: (Math.random() * 2 - 1) * p.w, on: true, x: w[0], z: w[1], y: G.top(w[0], w[1]), stand: Math.random() < .12 ? 8 + Math.random() * 20 : 0, dodge: 0, hit: 0, want: a.c.I.speed * (a.c.I.speed < 1 ? 1.35 : .88) * (.9 + Math.random() * .2) }); return; } };
  let first = true, tick = 0; const out = [0, 0, 0, 0];
  return { crowd, reset() { first = true; for (const a of crowd) a.on = false; }, update(dt, bike, cam) {
    const px = bike.pos.x, pz = bike.pos.z; tick++; let ev = null; for (const c of cast) c.n = c.f = 0;
    crowd.forEach((a, i) => {
      if (!a.on || (a.x - px) ** 2 + (a.z - pz) ** 2 > 125 * 125) { a.on = false; if (first || (tick + i) % 6 === 0) spawn(a, px, pz, bike.fx, bike.fz, first); if (!a.on) return; }
      const dx = a.x - px, dz = a.z - pz, d = Math.hypot(dx, dz), cl = dx * bike.fx + dz * bike.fz; // step aside for the bike
      if (d < 9 && cl > 0 && bike.v > 2) { const side = dx * bike.fz - dz * bike.fx; if (Math.abs(side) < 1.3) { a.dodge += Math.sign(side || 1) * dt * 2.3; a.scared = 1; } } else a.dodge *= Math.exp(-dt * .6);
      if (d < .62 && Math.abs(bike.y - a.y) < 1.2 && !a.hit) { a.hit = 2.5; ev = { person: a, v: bike.v }; } if (a.hit > 0) a.hit -= dt; if (d < 1.05) { const k = (1.05 - d) / (d || 1); a.x += dx * k || .01; a.z += dz * k; }
      let v = a.want; if (a.stand > 0) { a.stand -= dt; v = 0; } if (a.hit > 0) v = 0; a.v += (v - a.v) * Math.min(1, dt * 4); a.sd += a.v * a.dir * dt; if (a.sd < 0 || a.sd > a.p.L) { // at the end: carry on along the nearest other path
        const e = along(a.p, a.sd < 0 ? 0 : a.p.L), l = (grid.get(`${Math.floor(e[0] / 60)},${Math.floor(e[1] / 60)}`) || []).filter((p) => p !== a.p); let best = null, bd = 9; for (const p of l) for (const s of [0, p.L]) { const w = along(p, s), q = Math.hypot(w[0] - e[0], w[1] - e[1]) + Math.random() * 3; if (q < bd) { bd = q; best = [p, s]; } } if (best) { a.p = best[0]; a.sd = best[1]; a.dir = best[1] ? -1 : 1; } else { a.dir *= -1; a.sd = Math.min(Math.max(a.sd, 0), a.p.L); } }
      const w = along(a.p, a.sd, out), o = a.off, X = w[0] - w[3] * o + bike.fz * a.dodge, Z = w[1] + w[2] * o - bike.fx * a.dodge, k = Math.min(1, dt * 3.2); a.x += (X - a.x) * k; a.z += (Z - a.z) * k; const th = Math.atan2(w[2] * a.dir, w[3] * a.dir) + (a.stand > 0 ? 1.2 : 0); a.h += Math.atan2(Math.sin(th - a.h), Math.cos(th - a.h)) * Math.min(1, dt * 4); a.y += (G.top(a.x, a.z) - a.y) * Math.min(1, dt * 12);
      const I = a.c.I, walk = a.v > .25; a.ph += dt * (walk ? a.v / (I.speed * I.walk_s) : 1 / I.idle_s); const near = d < 26, L = near ? a.c.near : a.c.far, n = near ? a.c.n : a.c.f; if (n >= L.a.count) return; L.a.array.set([a.x, a.y, a.z, a.h], n * 4); const R = walk ? I.walk : I.idle; L.b.array.set([R[0], R[1], a.ph, a.s], n * 4); if (near) a.c.n++; else a.c.f++;
    }); first = false; for (const c of cast) for (const [L, n] of [[c.near, c.n], [c.far, c.f]]) { L.geo.instanceCount = n; L.m.visible = n > 0; L.a.needsUpdate = L.b.needsUpdate = true; } return ev;
  } };
}
function along(p, s, o = [0, 0, 0, 0]) { let i = 1; while (i < p.d.length - 1 && p.d[i] < s) i++; const a = p.pts[i - 1], b = p.pts[i], L = p.d[i] - p.d[i - 1] || 1, t = Math.min(1, Math.max(0, (s - p.d[i - 1]) / L)); o[0] = a[0] + (b[0] - a[0]) * t; o[1] = a[1] + (b[1] - a[1]) * t; o[2] = (b[0] - a[0]) / L; o[3] = (b[1] - a[1]) / L; return o; }
