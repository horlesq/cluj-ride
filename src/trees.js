import * as THREE from 'three';
import { Tree } from 'ez-tree-src';
import { city as lit, U } from './shading.js';
import { hash } from './gen/buildings.js';
import { ver } from './data.js';
import { XMAS } from './market.js';
import { C as SQUARE } from './gen/market.js';

// Trees from ez-tree (MIT, github.com/dgreenheck/ez-tree). Close to the player: the full model. Further away: a card facing the
// camera, showing the same tree baked from eight sides at start-up. The two fade into each other with a dither pattern.
const KINDS = [
  { preset: 'Oak Medium', seed: 11, h: 12, bark: 'oak', leaf: 'oak', tint: [.66, .86, .42], keep: .34, size: 1.75 }, { preset: 'Ash Medium', seed: 24, h: 13, bark: 'oak', leaf: 'ash', tint: [.62, .8, .4], keep: .34, size: 1.75 },
  { preset: 'Oak Medium', seed: 87, h: 11, bark: 'oak', leaf: 'ash', tint: [.74, .88, .42], keep: .36, size: 1.7 }, { preset: 'Aspen Medium', seed: 5, h: 14, bark: 'birch', leaf: 'aspen', tint: [.72, .86, .4], keep: .5, size: 1.6 },
  { preset: 'Pine Medium', seed: 3, h: 15, bark: 'pine', leaf: 'pine', tint: [.5, .68, .42], keep: .5, size: 1.4, conifer: true },
  ...(XMAS ? [{ preset: 'Ash Medium', seed: 24, h: 13, bark: 'oak', leaf: 'ash', tint: [.6, .6, .5], keep: .34, size: 1.75, bare: true }] : []), // without leaves, around the Christmas market
];
const KIND5 = 5;
const DITHER = 'float dth( vec2 p ) { return fract( 52.9829189 * fract( dot( floor( p ), vec2( .06711056, .00583715 ) ) ) ); }';

export async function buildTrees(city, scene, renderer, q) {
  const tl = new THREE.TextureLoader(), T = {}; const get = async (n) => (T[n] ??= await tl.loadAsync(ver(`tex/${n}.webp`)).then((t) => { t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; return t; }));
  for (const k of KINDS) { await get(`bark_${k.bark}`); await get(`leaf_${k.leaf}`); }
  const near = { value: q.treeNear }, kinds = KINDS.map((K, ki) => {
    const t = new Tree(); t.loadPreset(K.preset); const o = t.options; o.seed = K.seed * 991; o.leaves.count = Math.max(3, Math.round(o.leaves.count * K.keep)); o.leaves.size *= K.size; for (const l of Object.keys(o.branch.sections)) { o.branch.sections[l] = Math.max(1, Math.round(o.branch.sections[l] * .55)); o.branch.segments[l] = Math.max(3, Math.round(o.branch.segments[l] * .7)); } t.generate();
    const bg = t.branchesMesh.geometry, lg = t.leavesMesh.geometry, bb = new THREE.Box3().setFromObject(t), sc = K.h / (bb.max.y - bb.min.y); for (const g of [bg, lg]) { g.translate(0, -bb.min.y, 0); g.scale(sc, sc, sc); g.computeBoundingBox(); }
    // leaves shade like one round crown instead of thousands of flat cards
    const lb = lg.boundingBox, c = lb.getCenter(new THREE.Vector3()), p = lg.attributes.position, n = lg.attributes.normal, v = new THREE.Vector3(), e = lb.getSize(new THREE.Vector3()).multiplyScalar(.5), ao = new Float32Array(p.count); c.y -= e.y * .35;
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).sub(c).divide(e); ao[i] = Math.min(1, .3 + .75 * v.length()); v.normalize(); n.setXYZ(i, v.x, v.y * .9 + .25, v.z); } lg.setAttribute('ao', new THREE.BufferAttribute(ao, 1));
    const R = Math.max(-bg.boundingBox.min.x, bg.boundingBox.max.x, -bg.boundingBox.min.z, bg.boundingBox.max.z, -lb.min.x, lb.max.x, -lb.min.z, lb.max.z) * 1.02, H = Math.max(lb.max.y, bg.boundingBox.max.y) * 1.02, tiles = new Map();
    const fade = 'float fd = smoothstep( uNear * .82, uNear, length( vViewPosition ) );', uni = { uNear: near };
    const bark = lit(new THREE.MeshStandardMaterial({ map: T[`bark_${K.bark}`], roughness: .95, color: ki === 3 ? 0xffffff : 0xb5a594 }), { key: 'bark', uniforms: uni, head: `uniform float uNear; ${DITHER}`, color: `${fade} if ( fd > dth( gl_FragCoord.xy ) ) discard;` });
    const leaf = lit(new THREE.MeshStandardMaterial({ map: T[`leaf_${K.leaf}`], roughness: .75, side: THREE.DoubleSide, alphaTest: .42, color: new THREE.Color(...K.tint) }), { key: 'leaf', uniforms: uni, vertexHead: 'attribute float ao; varying float vAo; varying vec3 vIC;', head: `uniform float uNear; varying float vAo; varying vec3 vIC; ${DITHER}`,
      vertex: 'vAo = ao; vIC = vec3( 1. );\n#ifdef USE_INSTANCING\nvec3 ip = instanceMatrix[ 3 ].xyz; vIC = vec3( .86 + .3 * fract( ip.x * .37 ), .9 + .2 * fract( ip.z * .71 ), .85 + .2 * fract( ip.x * .19 + ip.z * .3 ) ); float w = uTime * 1.1 + ip.x * .13 + ip.z * .11; transformed += vec3( sin( w + position.y * .6 ), sin( w * 1.7 + position.x ) * .4, cos( w * .9 + position.z * .5 ) ) * .035 * smoothstep( 1., 9., position.y );\n#endif', color: `${fade} if ( fd > dth( gl_FragCoord.xy ) ) discard; diffuseColor.rgb *= vIC * vAo;`,
      normal: 'normal = normalize( vNormal );', after: 'reflectedLight.directDiffuse += directionalLights[ 0 ].color * cSun * diffuseColor.rgb * vec3( .9, 1.05, .35 ) * .1 * pow( max( dot( - geometryViewDir, directionalLights[ 0 ].direction ), 0. ), 2. ) * RECIPROCAL_PI * 9.; reflectedLight.indirectDiffuse *= vAo;' });
    const cap = q.treeCap, mk = (g, m, depth) => { const im = new THREE.InstancedMesh(g, m, cap); im.instanceMatrix.setUsage(THREE.DynamicDrawUsage); im.castShadow = im.receiveShadow = true; im.frustumCulled = false; im.count = 0; if (depth) im.customDepthMaterial = depth; scene.add(im); return im; };
    const A = mk(bg, bark), B = mk(lg, leaf, new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: leaf.map, alphaTest: .4 }));
    // ---- cards
    const atlas = bakeCard(renderer, bg, lg, bark.map, leaf.map, K, R, H, q.lite ? 128 : 256), cg = new THREE.InstancedBufferGeometry(); cg.setAttribute('position', new THREE.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], 3)); cg.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], 3)); cg.setIndex([0, 1, 2, 0, 2, 3]); cg.instanceCount = 0;
    const card = lit(new THREE.MeshStandardMaterial({ roughness: .9 }), { key: 'card', uniforms: { uNear: near, uCard: { value: atlas }, uSize: { value: new THREE.Vector2(R, H) } }, vertexHead: 'attribute vec4 iP; attribute vec2 iR; uniform float uNear; uniform vec2 uSize; varying vec2 vQ; varying vec3 vR3, vIC; varying vec4 vFr;', head: `uniform float uNear; uniform sampler2D uCard; uniform vec2 uSize; varying vec2 vQ; varying vec3 vR3, vIC; varying vec4 vFr; vec4 cd; ${DITHER}`,
      begin: `vec3 toC = cameraPosition - iP.xyz; toC.y = 0.; toC = normalize( toC ); vec3 rt = vec3( toC.z, 0., - toC.x ); vec3 transformed = iP.xyz + rt * position.x * uSize.x * iR.y + vec3( 0., position.y * uSize.y * iP.w, 0. ); vQ = vec2( position.x * .5 + .5, position.y ); vR3 = rt;
float an = ( atan( toC.x, toC.z ) - iR.x ) / 6.2831853 * 8.; float fr = floor( an + .5 ); vFr = vec4( mod( fr, 8. ), 0., 0., 0. ); vIC = vec3( .86 + .3 * fract( iP.x * .37 ), .9 + .2 * fract( iP.z * .71 ), .85 + .2 * fract( iP.x * .19 + iP.z * .3 ) ); if ( distance( cameraPosition, iP.xyz ) < uNear * .8 ) transformed = iP.xyz;`,
      map: 'cd = texture2D( uCard, vec2( ( vFr.x + clamp( vQ.x, .01, .99 ) ) / 8., vQ.y ) ); if ( cd.a < .4 ) discard; float fd = smoothstep( uNear * .82, uNear, length( vViewPosition ) ); if ( fd <= dth( gl_FragCoord.xy ) ) discard; diffuseColor.rgb = cd.rgb / max( cd.a, .01 ) * mix( vec3( 1. ), vIC, .9 );',
      normal: '{ vec2 q = vec2( vQ.x * 2. - 1., vQ.y * 1.7 - .95 ); vec3 f = vec3( - vR3.z, 0., vR3.x ); normal = normalize( ( viewMatrix * vec4( vR3 * q.x + vec3( 0., q.y * .9 + .25, 0. ) + f * sqrt( max( 0., 1. - dot( q, q ) * .8 ) ), 0. ) ).xyz ); }' });
    const cm = new THREE.Mesh(cg, card); cm.visible = false; cm.frustumCulled = false; cm.receiveShadow = false; scene.add(cm); t.branchesMesh.material.dispose(); t.leavesMesh.material.dispose();
    return { tiles, A, B, cap, R, H, bare: K.bare, cm, cg, tris: bg.index.count / 3 + lg.index.count / 3 };
  });
  const m = new THREE.Matrix4(), Q = new THREE.Quaternion(), v = new THREE.Vector3(), s = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), last = new THREE.Vector3(1e9, 0, 0);
  const cards = (k) => { // one list of cards for all loaded tiles
    let n = 0; for (const t of k.tiles.values()) n += t.length; const P = k.cg.attributes.iP; if (!P || P.count < n) { k.cg.dispose(); for (const [name, size] of [['iP', 4], ['iR', 2]]) k.cg.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array(Math.ceil(n * 1.4 + 50) * size), size)); }
    const p = k.cg.attributes.iP, r = k.cg.attributes.iR; let i = 0; for (const t of k.tiles.values()) for (const a of t) { p.setXYZW(i, a.x, a.y, a.z, a.s); r.setXY(i++, a.r, a.w); } p.needsUpdate = r.needsUpdate = true; k.cg.instanceCount = n; k.cm.visible = n > 0; };
  let dirty = false;
  return { tris: kinds.map((k) => k.tris),
    add(t) { const [ox, , oz] = t.O, T = t.trees, by = kinds.map(() => []); for (let i = 0; i < T.length; i += 5) { const x = T[i] + ox, z = T[i + 1] + oz, h = T[i + 2], n = Math.round(x * 13 + z * 7), u = hash(n * 13 + 5), c = T[i + 3], k = c ? [0, 4, 3, 3, 1, 4][c] : u < .07 ? 3 : (u * 97 % 3) | 0, K0 = kinds.length > KIND5 && k !== 4 && (x - SQUARE[0]) ** 2 + (z - SQUARE[1]) ** 2 < 24000 ? KIND5 : k, thin = c === 3 || c === 5 ? .3 : .55, K = kinds[K0], s = h / K.H; by[K0].push({ x, z, y: t.ground.at(x, z) - .15, s, w: Math.min(Math.max(T[i + 4] / K.R * 1.12, s * thin), s * 1.7), r: hash(n * 7 + 1) * 6.283 }); } kinds.forEach((k, i) => { if (by[i].length) k.tiles.set(t.key, by[i]); }); t.trees = null; dirty = true; },
    remove(t) { for (const k of kinds) k.tiles.delete(t.key); dirty = true; },
    update(cam, force) {
      if (dirty) { for (const k of kinds) cards(k); dirty = false; force = true; } if (!force && cam.distanceToSquared(last) < 30) return; last.copy(cam); const N = (q.treeNear + 8) ** 2;
      for (const k of kinds) { let n = 0; for (const t of k.tiles.values()) for (const a of t) if ((a.x - cam.x) ** 2 + (a.z - cam.z) ** 2 < N && n < k.cap) { m.compose(v.set(a.x, a.y, a.z), Q.setFromAxisAngle(up, a.r), s.set(a.w, a.s, a.w)); k.A.setMatrixAt(n, m); k.B.setMatrixAt(n++, m); } k.A.count = k.B.count = n; k.A.visible = n > 0; k.B.visible = n > 0 && !k.bare; k.A.instanceMatrix.needsUpdate = k.B.instanceMatrix.needsUpdate = true; }
    } };
}
function bakeCard(renderer, bg, lg, bark, leaf, K, R, H, S) {
  const rt = new THREE.WebGLRenderTarget(S * 8, S * 2, { colorSpace: THREE.NoColorSpace, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, samples: 0 }), sc = new THREE.Scene(), cam = new THREE.OrthographicCamera(-R, R, H, 0, .1, 200);
  const mk = (map, col, ao) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { m: { value: map }, c: { value: new THREE.Color(...col) } }, vertexShader: `varying vec2 u; varying float a; ${ao ? 'attribute float ao;' : ''} void main() { u = uv; a = ${ao ? 'ao' : '1.'}; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1. ); }`, fragmentShader: 'uniform sampler2D m; uniform vec3 c; varying vec2 u; varying float a; void main() { vec4 t = texture2D( m, u ); if ( t.a < .42 ) discard; gl_FragColor = vec4( t.rgb * c * a, 1. ); }' });
  sc.add(new THREE.Mesh(bg, mk(bark, K.bark === 'birch' ? [1, 1, 1] : [.46, .38, .3])), new THREE.Mesh(lg, mk(leaf, K.tint, true))); sc.children[1].visible = !K.bare; const old = renderer.getRenderTarget(), cc = renderer.getClearColor(new THREE.Color()), ca = renderer.getClearAlpha(), sh = renderer.shadowMap.enabled; renderer.shadowMap.enabled = false; renderer.setRenderTarget(rt); renderer.setClearColor(0, 0); renderer.clear(); renderer.autoClear = false;
  for (let i = 0; i < 8; i++) { const a = i / 8 * Math.PI * 2; cam.position.set(Math.sin(a) * 60, 0, Math.cos(a) * 60); cam.lookAt(0, 0, 0); rt.viewport.set(i * S, 0, S, S * 2); rt.scissor.set(i * S, 0, S, S * 2); rt.scissorTest = true; renderer.setRenderTarget(rt); renderer.render(sc, cam); }
  renderer.autoClear = true; renderer.setRenderTarget(old); renderer.setClearColor(cc, ca); renderer.shadowMap.enabled = sh; return rt.texture;
}
