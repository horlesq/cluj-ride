import * as THREE from 'three';
import { city as lit } from './shading.js';
import { Buf, still } from './buf.js';

// Walls, cornices, eaves and roofs of all buildings, merged into tiles. Windows, gates and shopfronts are baked Blender
// models (tools/blender/facades.py) placed bay by bay in the wall shader, with relief and depth.
const F = Object.fromEntries(['cu_plain', 'cu_pediment', 'cu_arched', 'cu_baroque', 'cu_balcony', 'cu_twin', 'cg_window', 'cg_gate', 'cg_shop_arch', 'cg_shop_wood', 'cg_shop_door', 'cg_door', 'hs_window', 'hs_window2', 'hs_door', 'bl_window', 'bl_window_ac', 'bl_loggia', 'bl_balcony', 'bl_entry', 'pb_window', 'pb_door', 'md_glass', 'md_strip', 'in_shop', 'in_clad', 'ch_lancet'].map((n, i) => [n, i]));
const NONE = 255, SIZE = 180;
export const hash = (n) => { let x = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };
const pick = (a, r) => a[Math.min(a.length - 1, (r * a.length) | 0)];

// look of a building: bay width, ground floor [common, second, third, door], upper floors [main, alternative, rule, first-floor accent]
function style(b, h) {
  const r = h(1), q = h(2);
  switch (b.k) {
    case 'core': { const up = pick([F.cu_plain, F.cu_pediment, F.cu_arched, F.cu_baroque, F.cu_plain, F.cu_twin], r), shop = pick([F.cg_shop_arch, F.cg_shop_wood, F.cg_shop_door], q); return { bay: 3.2, shop: [shop, pick([shop, F.cg_shop_door, F.cg_shop_wood], h(3)), F.cg_window, F.cg_gate], quiet: [F.cg_window, F.cg_window, F.cg_window, h(4) < .5 ? F.cg_door : F.cg_gate], up: [up, h(5) < .3 ? pick([F.cu_plain, F.cu_twin, F.cu_pediment], h(6)) : up, 1, h(7) < .45 ? F.cu_balcony : up] }; }
    case 'mid': { const old = r < .55, up = old ? pick([F.cu_plain, F.hs_window2, F.cu_pediment], q) : F.hs_window; return { bay: 3.2, shop: [F.cg_shop_door, F.cg_window, up, F.cg_door], quiet: [old ? F.cg_window : up, up, up, F.cg_door], up: [up, up, 0, up] }; }
    case 'house': { const w = r < .5 ? F.hs_window : F.hs_window2; return { bay: 3.4, shop: [w, w, w, F.hs_door], quiet: [w, w, w, F.hs_door], up: [w, w, 0, w] }; }
    case 'block': return { bay: 3.4, shop: b.lv > 5 && q < .5 ? [F.in_shop, F.cg_shop_door, F.in_shop, F.bl_entry] : [F.bl_window, F.bl_window, F.bl_window, F.bl_entry], quiet: [F.bl_window, F.bl_window_ac, F.bl_window, F.bl_entry], up: [F.bl_window, r < .6 ? F.bl_loggia : F.bl_balcony, 2, F.bl_window_ac] };
    case 'public': return r < .72 ? { bay: 3.4, shop: [F.pb_window, F.pb_window, F.pb_window, F.pb_door], quiet: [F.pb_window, F.pb_window, F.pb_window, F.pb_door], up: [F.pb_window, F.pb_window, 0, F.pb_window] } : { bay: 3.2, shop: [F.in_shop, F.md_glass, F.in_shop, F.in_shop], quiet: [F.md_strip, F.md_strip, F.md_glass, F.pb_door], up: q < .5 ? [F.md_glass, F.md_glass, 0, F.md_glass] : [F.md_strip, F.md_strip, 0, F.md_strip] };
    case 'industrial': return { bay: 4, shop: [F.in_shop, F.in_shop, F.in_clad, F.in_shop], quiet: [F.in_clad, F.in_clad, F.in_clad, F.in_clad], up: [F.in_clad, F.in_clad, 0, F.in_clad] };
    case 'church': return { bay: 5.6, one: true, shop: [F.ch_lancet, F.ch_lancet, F.ch_lancet, F.ch_lancet], quiet: [F.ch_lancet, F.ch_lancet, F.ch_lancet, F.ch_lancet], up: [NONE, NONE, 0, NONE] };
    default: return { bay: 99, shop: [NONE, NONE, NONE, NONE], quiet: [NONE, NONE, NONE, NONE], up: [NONE, NONE, 0, NONE] };
  }
}

// real facades cut out of street panoramas (tools/facades_real.py), one mesh, pages in an array texture
class Photo {
  constructor(size) { this.s = size || 2048; this.p = []; this.n = []; this.uv = []; this.l = []; this.i = []; }
  quad(a, e, nx, nz, y0, y1, [, , page, x, y, w, h]) { const b = this.p.length / 3, S = 2048, u0 = (x + .5) / S, u1 = (x + w - .5) / S, v0 = (y + .5) / S, v1 = (y + h - .5) / S; for (const [P, Y, u, v] of [[a, y0, u1, v1], [a, y1, u1, v0], [e, y1, u0, v0], [e, y0, u0, v1]]) { this.p.push(P[0] + nx * .01, Y, P[1] + nz * .01); this.n.push(nx * 127, 0, nz * 127); this.uv.push(u, v); this.l.push(page); } this.i.push(b, b + 1, b + 2, b, b + 2, b + 3); }
  mesh(tex) {
    if (!this.i.length) return null; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(this.n), 3, true)); g.setAttribute('fuv', new THREE.Float32BufferAttribute(this.uv, 2)); g.setAttribute('lay', new THREE.BufferAttribute(new Uint8Array(this.l), 1)); g.setIndex(this.i);
    const m = lit(new THREE.MeshStandardMaterial({ roughness: .9, shadowSide: THREE.DoubleSide }), { key: 'photo', push: '1.5', emissive: 'totalEmissiveRadiance += diffuseColor.rgb * .13;', uniforms: { tPh: { value: tex.photo } }, vertexHead: 'attribute vec2 fuv; attribute float lay; varying vec2 vF; flat varying float vL;', vertex: 'vF = fuv; vL = lay;', head: 'precision highp sampler2DArray; uniform sampler2DArray tPh; varying vec2 vF; flat varying float vL; float gls;', map: 'diffuseColor.rgb = texture( tPh, vec3( vF, vL ) ).rgb; { float l = dot( diffuseColor.rgb, vec3( .3, .59, .11 ) ); gls = 1. - smoothstep( .03, .11, l ); diffuseColor.rgb = pow( diffuseColor.rgb, vec3( 1.05 ) ) * 1.16; }', rough: 'roughnessFactor = mix( .9, .2, gls );', normal: '{ float l = dot( diffuseColor.rgb, vec3( .33 ) ); vec2 d = vec2( dFdx( l ), dFdy( l ) ) * exp( - vFogDepth * .03 ) * 1.1; normal = normalize( normal - vec3( d.x, d.y, 0. ) ); }' });
    const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; o.matrixAutoUpdate = false; o.name = 'photo facades'; return o;
  }
}

class Tile {
  constructor() { const f = Float32Array, b = Uint8Array; this.p = new Buf(f); this.n = new Buf(Int8Array); this.uv = new Buf(f); this.c = new Buf(b); this.a = new Buf(f); this.g = new Buf(b); this.u = new Buf(b); this.i = new Buf(Uint32Array); }
  quad(P, n, uv, c, A, g, u) { const b = this.p.length / 3; for (let k = 0; k < 4; k++) { this.p.push(...P[k]); this.n.push(n[0] * 127, n[1] * 127, n[2] * 127); this.uv.push(...uv[k]); this.c.push(Math.min(255, c[0] * 255 + .5), Math.min(255, c[1] * 255 + .5), Math.min(255, c[2] * 255 + .5)); this.a.push(...A); this.g.push(...g); this.u.push(...u); } this.i.push(b, b + 1, b + 2, b, b + 2, b + 3); }
  geo() {
    const g = new THREE.BufferGeometry(), f = (n, a, k, z) => g.setAttribute(n, new THREE.BufferAttribute(a.done(), k, z)); f('position', this.p, 3); f('normal', this.n, 3, true); f('fuv', this.uv, 2);
    f('color', this.c, 3, true); f('aA', this.a, 4); f('aG', this.g, 4); f('aU', this.u, 4); g.setIndex(new THREE.BufferAttribute(this.i.done(), 1)); return still(g);
  }
}

export function buildBuildings(city, tex, q) {
  const photo = new Photo(tex.photoSize), tiles = new Map(), roofs = new Map(), col = new THREE.Color(), colliders = [], onRoof = { chimney: [], dormer: [], antenna: [] }, facades = [], R = city.roofs, PL = [NONE, NONE, NONE, NONE];
  const get = (m, x, z, C) => { const k = `${Math.floor(x / SIZE)},${Math.floor(z / SIZE)}`; if (!m.has(k)) m.set(k, C()); return m.get(k); };
  for (const b of city.buildings) {
    const top = b.yt + b.wh, rings = [b.o, ...b.h], h = (s) => hash((b.id % 2147483647) * 31 + s * 977), [cx, cz] = b.o;
    rings.forEach((r) => { for (let i = 0; i < r.length; i += 2) { const j = (i + 2) % r.length; colliders.push(r[i], r[i + 1], r[j], r[j + 1], b.y - 2, top); } });
    if (b.hide) continue;
    const T = get(tiles, cx, cz, () => new Tile()), S = style(b, h), seed = h(9), k = .94 + h(10) * .12; col.set(b.c); const c = [col.r * k, col.g * k, col.b * k], fh = S.one ? b.wh - .4 : b.fh, lv = S.one ? 1 : b.lv, fancy = b.k === 'core' || b.k === 'public' || b.k === 'church' || (b.k === 'mid' && h(1) < .55);
    const trim = b.k === 'stone' || b.k === 'church' ? c.map((x) => x * .9) : c.map((x) => x * .55 + .33); let doorDone = false;
    rings.forEach((r, ri) => {
      const n = r.length / 2, fl = b.e[ri], V = (i) => [r[2 * ((i + n) % n)], r[2 * ((i + n) % n) + 1]], N = []; for (let i = 0; i < n; i++) { const a = V(i), e = V(i + 1), dx = e[0] - a[0], dz = e[1] - a[1], L = Math.hypot(dx, dz) || 1; N.push([dz / L, -dx / L, L]); }
      const miter = (i, d) => { const a = N[(i - 1 + n) % n], e = N[i % n], p = V(i); let mx = a[0] + e[0], mz = a[1] + e[1]; const l = Math.hypot(mx, mz) || 1; mx /= l; mz /= l; const s = d / Math.max(.45, mx * e[0] + mz * e[1]); return [p[0] + mx * s, p[1] + mz * s]; };
      for (let i = 0; i < n; i++) {
        const a = V(i), e = V(i + 1), [nx, nz, L] = N[i], kind = fl[i]; if (L < .05) continue;
        let nb = kind === '2' ? 0 : Math.floor((L - .9) / S.bay); if (!nb && L > 2.3 && kind !== '2' && S.bay < 5) nb = 1; const bay = nb ? Math.min(S.bay * 1.18, (L - .5) / nb) : 1, street = kind === '0'; let g = street ? S.shop : S.quiet;
        if (street && !doorDone && nb) doorDone = true; else if (nb < 3 || !street) g = [g[0], g[1], g[2], g[0]];
        const A = [fh, lv + (nb ? nb * 64 : 0), seed + (i * 7 % 13), nb ? bay : 0], yb = b.y - 1.6, mg = nb ? (L - nb * bay) / 2 : 0;
        // seen from the street, a wall runs from e (left) to a (right)
        const ph = q.photo && b.ph?.find((f) => f[0] === ri && f[1] === i); if (ph) { photo.quad(a, e, nx, nz, b.yt, top, ph); T.quad([[a[0], yb, a[1]], [a[0], b.yt + .02, a[1]], [e[0], b.yt + .02, e[1]], [e[0], yb, e[1]]], [nx, 0, nz], [[L, yb - b.yt], [L, 0], [0, 0], [0, yb - b.yt]], c, [fh, lv, seed, 0], PL, PL); }
        else T.quad([[a[0], yb, a[1]], [a[0], top, a[1]], [e[0], top, e[1]], [e[0], yb, e[1]]], [nx, 0, nz], [[L - mg, yb - b.yt], [L - mg, b.wh], [-mg, b.wh], [-mg, yb - b.yt]], c, A, nb ? g : PL, nb ? S.up : PL);
        if (street && L > 2.4) facades.push({ b, a, e, nx, nz, L, nb, bay, photo: !!ph, shop: b.k === 'core' || b.k === 'mid' || b.k === 'block' || b.k === 'industrial' || b.k === 'public' });
        if (kind === '2' && !b.f) continue;
        // mouldings: a profile (out, up) swept along the edge
        const sweep = (prof, cc, y0) => { if (q.lite && prof.length === 7) prof = [prof[0], prof[4], prof[6]]; for (let j = 1; j < prof.length; j++) { const [o0, u0] = prof[j - 1], [o1, u1] = prof[j], p0 = miter(i, o0), p1 = miter(i, o1), q0 = miter(i + 1, o0), q1 = miter(i + 1, o1); let no = u1 - u0, nu = o0 - o1; const l = Math.hypot(no, nu) || 1; no /= l; nu /= l; T.quad([[p0[0], y0 + u0, p0[1]], [p1[0], y0 + u1, p1[1]], [q1[0], y0 + u1, q1[1]], [q0[0], y0 + u0, q0[1]]], [nx * no, nu, nz * no], [[0, 0], [0, 1], [1, 1], [1, 0]], cc, [0, 0, 0, -1], PL, PL); } };
        if (ph) { if (b.f) sweep([[0, -.12], [.16, -.1], [.16, .1], [-.2, .1]], trim, top); } else if (fancy && b.k !== 'public') { sweep([[0, -.62], [.05, -.6], [.05, -.42], [.16, -.36], [.2, -.24], [.34, -.2], [.38, -.02]], trim, top); if (b.f) sweep([[.38, -.02], [.38, .03], [0, .06]], trim, top); }
        else if (b.f) sweep([[.0, -.32], [.09, -.3], [.09, .12], [-.2, .12]], trim, top);
        if (!b.f) { const o = fancy ? .5 : .42, dn = -o * b.t; sweep([[0, fancy ? -.05 : dn * .3], [o, dn - .03], [o + .1, dn - .02], [o + .12, dn + .1], [o, dn + .11]], [.2, .19, .18], top); sweep([[o, dn + .1], [0, .1]], roofTint(b), top); }
      }
    });
    // ---- roof
    const [v0, f0, nf, ng] = b.ri, ro = get(roofs, cx, cz, () => ({ p: new Buf(Float32Array), n: new Buf(Int8Array), c: new Buf(Uint8Array), l: new Buf(Uint8Array) })), rc = roofTint(b), layer = b.f ? 3 : b.k === 'church' ? 9 : h(11) < .16 && b.k !== 'house' ? 10 : h(12) < .45 ? 9 : 11, P = (t) => { const o = (v0 + R.f[t]) * 3; return [cx + R.v[o] / 50, top + R.v[o + 2] / 100 + (b.f ? .02 : .1), cz + R.v[o + 1] / 50]; };
    for (let t = f0; t < f0 + nf; t += 3) { let x = P(t), y = P(t + 1), z = P(t + 2); let u = [y[0] - x[0], y[1] - x[1], y[2] - x[2]], w = [z[0] - x[0], z[1] - x[1], z[2] - x[2]], m = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]; if (m[1] < 0) { [y, z] = [z, y]; m = m.map((q) => -q); } const l = Math.hypot(...m) || 1; for (const q of [x, y, z]) { ro.p.push(...q); ro.n.push(m[0] / l * 127, m[1] / l * 127, m[2] / l * 127); ro.c.push(...rc.map((x) => Math.min(255, x * 255))); ro.l.push(layer); } }
    for (let t = f0 + nf; t < f0 + nf + ng; t += 3) { // gable walls
      let x = P(t), y = P(t + 1), z = P(t + 2); const ap = [x, y, z].sort((p, q) => q[1] - p[1])[0], [p, s] = [x, y, z].filter((q) => q !== ap), dx = s[0] - p[0], dz = s[2] - p[2], L = Math.hypot(dx, dz) || 1; let nx = dz / L, nz = -dx / L; const mid = [(p[0] + s[0]) / 2 + nx * .4, (p[2] + s[2]) / 2 + nz * .4]; if (inside(b.o, mid)) { nx = -nx; nz = -nz; }
      const hgt = ap[1] - p[1]; T.quad([p, s, ap, ap], [nx, 0, nz], [[0, b.wh], [L, b.wh], [L / 2, b.wh + hgt], [L / 2, b.wh + hgt]], c, [fh, lv, seed, 0], PL, PL); T.quad([p, ap, s, s], [nx, 0, nz], [[0, b.wh], [L / 2, b.wh + hgt], [L, b.wh], [L, b.wh]], c, [fh, lv, seed, 0], PL, PL);
    }
    if (!b.f && b.k !== 'church') {
      const N = b.k === 'core' ? 2 : 1;
      for (let j = 0; j < N; j++) { const t = f0 + 3 * Math.floor(h(20 + j) * nf / 3); if (nf && h(30 + j) < .75) { const x = P(t), y = P(t + 1), z = P(t + 2), w = [.4, .35, .25], q = [0, 1, 2].map((i) => x[i] * w[0] + y[i] * w[1] + z[i] * w[2]); onRoof.chimney.push([q[0], q[1] - .5, q[2], h(40) * 6.28, .8 + h(41 + j) * .3]); } }
      if (b.k === 'core' && b.t > .5) { const n = b.o.length / 2; for (let i = 0; i < n; i++) { if (b.e[0][i] !== '0') continue; const ax = b.o[2 * i], az = b.o[2 * i + 1], j = (i + 1) % n, dx = b.o[2 * j] - ax, dz = b.o[2 * j + 1] - az, L = Math.hypot(dx, dz); if (L < 9 || h(50) > .5) continue; const m = Math.floor(L / 5.2); for (let s = 0; s < m; s++) { const t = (s + .5) / m, nx = dz / L, nz = -dx / L, q = [ax + dx * t - nx * 1.5, az + dz * t - nz * 1.5]; if (inside(b.o, [q[0] - nx * 2.5, q[1] - nz * 2.5]) && t * L > 2.6 && (1 - t) * L > 2.6) onRoof.dormer.push([q[0], top + 1.5 * b.t - .25, q[1], Math.atan2(nx, nz), 1]); } } }
    } else if (b.k === 'block' && h(60) < .8) onRoof.antenna.push([cx + (b.o[4] - cx) * .4, top, cz + (b.o[5] - cz) * .4, h(61) * 6, 1.4]);
  }
  const group = new THREE.Group(); group.name = 'buildings'; const wm = wallMaterial(tex, q), rm = roofMaterial(tex);
  const put = (g, mat) => { const o = new THREE.Mesh(g, mat); o.castShadow = o.receiveShadow = true; o.matrixAutoUpdate = false; group.add(o); };
  for (const [k, t] of tiles) { put(t.geo(), wm); tiles.delete(k); }
  for (const [k, r] of roofs) { roofs.delete(k); const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(r.p.done(), 3)); g.setAttribute('normal', new THREE.BufferAttribute(r.n.done(), 3, true)); g.setAttribute('color', new THREE.BufferAttribute(r.c.done(), 3, true)); g.setAttribute('lay', new THREE.BufferAttribute(r.l.done(), 1)); put(still(g), rm); }
  const pm = photo.mesh(tex); if (pm) group.add(pm);
  city.roofs = null; return { group, colliders: new Float32Array(colliders), onRoof, facades };
}
const tc = new THREE.Color(); function roofTint(b) { tc.set(b.rc); return b.f ? [.36, .355, .34] : [tc.r, tc.g, tc.b]; }
export function inside(r, [x, z]) { let c = false; for (let i = 0, n = r.length, j = n - 2; i < n; j = i, i += 2) if ((r[i + 1] > z) !== (r[j + 1] > z) && x < (r[j] - r[i]) * (z - r[i + 1]) / (r[j + 1] - r[i + 1]) + r[i]) c = !c; return c; }

function roofMaterial(tex) {
  return lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .85, shadowSide: THREE.DoubleSide }), { key: 'roof', uniforms: { tAlb: { value: tex.surfAlb }, tNor: { value: tex.surfNor } }, vertexHead: 'attribute float lay; flat varying float vL; varying vec3 vRN;', vertex: 'vL = lay; vRN = normal;', head: 'precision highp sampler2DArray; uniform sampler2DArray tAlb, tNor; flat varying float vL; varying vec3 vRN; vec3 rT, rB, rN;', map: `
vec3 n0 = normalize( vRN ); rT = n0.y > .995 ? vec3( 1, 0, 0 ) : normalize( vec3( n0.z, 0., - n0.x ) ); rB = cross( n0, rT );
vec2 p = vec2( dot( vCW, rT ), dot( vCW, rB ) ); vec3 a = texture( tAlb, vec3( p.x / 2.6, - p.y / 2.6, vL ) ).rgb; rN = texture( tNor, vec3( p.x / 2.6, - p.y / 2.6, vL ) ).rgb - .5;
float big = vnoise( vCW.xz / 6. ) * .6 + vnoise( vCW.xz / 1.7 ) * .4; diffuseColor.rgb *= vL < 5. ? a / .4 * .8 : a / vec3( .2, .075, .045 ) * vec3( .62, .62, .6 ); if ( vL > 9.5 && vL < 10.5 ) diffuseColor.rgb = a; diffuseColor.rgb *= mix( .62, 1.16, big );`, color: 'if ( ! ( vL > 9.5 && vL < 10.5 ) ) diffuseColor.rgb *= vColor.rgb; float rl = dot( diffuseColor.rgb, vec3( .3, .59, .11 ) ); diffuseColor.rgb = mix( vec3( rl ) * vec3( 1.06, 1., .94 ), diffuseColor.rgb, vL < 5. ? 1. : .62 ) * 1.05;', normal: 'normal = normalize( normal + ( viewMatrix * vec4( ( rT * rN.x + rB * rN.y ) * 1.3 * exp( - vFogDepth * .015 ), 0. ) ).xyz );' });
}

function wallMaterial(tex, q) {
  return lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .92, shadowSide: THREE.DoubleSide }), {
    key: `wall${q.parallax ? 'P' : ''}`, uniforms: { fAlb: { value: tex.facAlb }, fNor: { value: tex.facNor }, fMsk: { value: tex.facMsk }, tAlb: { value: tex.surfAlb } },
    vertexHead: 'attribute vec2 fuv; attribute vec4 aA, aG, aU; varying vec2 vF; varying vec3 vWN; flat varying vec4 vA, vG, vU2;', vertex: 'vF = fuv; vA = aA; vG = aG; vU2 = aU; vWN = normal;',
    head: `precision highp sampler2DArray; uniform sampler2DArray fAlb, fNor, fMsk, tAlb; varying vec2 vF; varying vec3 vWN; flat varying vec4 vA, vG, vU2; vec3 wN; float wR, wG, wO, wE = 0.;
float layerAt( float fl, float b, float nb, float sd ) {
  float r = h11( b * 3.71 + sd * 17.3 ), c = floor( ( nb - .5 ) * .5 );
  if ( fl < .5 ) return b == floor( nb * h11( sd * 5.1 ) ) ? vG.w : r < .5 ? vG.x : r < .8 ? vG.y : vG.z;
  if ( vU2.z > 1.5 ) { float k = h11( mod( b, 4. ) * 2.3 + floor( sd ) * 9.1 ); return k < .42 ? vU2.y : h11( b + fl * 7.7 + sd ) < .22 ? vU2.w : vU2.x; }
  if ( vU2.z > .5 ) return fl < 1.5 && ( b == c || ( nb > 6.5 && ( b == 1. || b == nb - 2. ) ) ) ? vU2.w : fl > 1.5 ? vU2.y : vU2.x;
  return vU2.x; }`,
    map: `
vec3 Nw = normalize( vWN ), Rw = vec3( Nw.z, 0., - Nw.x ); vec4 msk = vec4( 1., .46, .5, 0. ); vec3 tile = vec3( .9 ), tn = vec3( .5, .5, 1. ); wN = vec3( 0. ); wG = 0.; wO = 1.;
float nb = floor( vA.y / 64. ), lv = vA.y - nb * 64., fh = vA.x, bay = abs( vA.w ), lay = 255.; bool plain = vA.w < 0.; vec2 P = vF; float flr = 0., bi = 0.;
if ( nb > .5 ) { vec2 dx = dFdx( P ), dy = dFdy( P );
  vec2 u = vec2( P.x / bay, P.y / fh );
  bi = floor( u.x ); flr = floor( u.y );
  if ( u.x > 0. && bi < nb && u.y > 0. && flr < lv ) { lay = layerAt( flr, bi, nb, vA.z ); if ( lay < 200. ) {
    vec2 s = vec2( 1. / bay, 1. / fh ), gx = dx * s, gy = dy * s, f = fract( u ); gx.y = - gx.y; gy.y = - gy.y;
    ${q.parallax ? `float dist = length( vViewPosition ); if ( dist < 34. ) { vec3 V = normalize( cameraPosition - vCW ); vec2 dir = - vec2( dot( V, Rw ), V.y ) / max( dot( V, Nw ), .3 ) * s; float h0 = 0., d0 = 0., t = 0.; for ( int i = 0; i < 9; i ++ ) { t = float( i ) * .055 - .06; float d = .5 - textureGrad( fMsk, vec3( clamp( f.x + dir.x * t, .003, .997 ), 1. - clamp( f.y + dir.y * t, .003, .997 ), lay ), gx, gy ).b; if ( d <= t ) { float a = d0 - h0, c = t - d; t = mix( h0, t, a / max( a + c, 1e-4 ) ); break; } h0 = t; d0 = d; } f = clamp( f + dir * t * smoothstep( 34., 22., dist ), .003, .997 ); }` : ''}
    vec3 uv = vec3( f.x, 1. - f.y, lay ); tile = textureGrad( fAlb, uv, gx, gy ).rgb; tn = textureGrad( fNor, uv, gx, gy ).rgb; msk = textureGrad( fMsk, uv, gx, gy ); } } }
vec3 pl = texture( tAlb, vec3( P / 3.1 + vA.z, 12. ) ).rgb / .62; float dirt = vnoise( vec2( P.x * .7 + vA.z * 9., P.y * .22 ) ) * .6 + vnoise( P * .33 + vA.z * 5. ) * .4;
vec3 tint = vColor.rgb * pl * mix( .84, 1.07, dirt ); if ( ! plain ) { tint *= mix( .74, 1., smoothstep( -.3, 1.6, P.y + dirt * .8 ) ); if ( P.y < 0. ) { tint = vec3( .33, .31, .28 ) * pl; msk.r = 1.; } }
wG = smoothstep( .62, .9, msk.g ); wO = tn.b; diffuseColor.rgb = plain ? tint : tile * mix( vec3( 1. ), tint, msk.r ) * mix( .45, 1., wO );
if ( wG > 0. ) { float r = h11( bi * 1.3 + flr * 7.1 + vA.z * 3. ); bool shop = ( lay > 7.5 && lay < 10.5 ) || lay == 24.; wE = shop ? wG * smoothstep( .15, .5, r ) * .62 : 0.; diffuseColor.rgb *= mix( 1., shop ? .5 : mix( .1, .42, r * r ), wG ); }
wN = Rw * ( tn.x - .5 ) * 2. + vec3( 0., ( tn.y - .5 ) * 2., 0. ); float dv = length( vViewPosition ); wN *= mix( 1., .25, smoothstep( 25., 110., dv ) ); wR = mix( clamp( msk.g * 2., .3, 1. ), mix( .07, .3, smoothstep( 20., 120., dv ) ), wG );`,
    color: ' ', rough: 'roughnessFactor = plain ? .85 : wR;', metal: 'metalnessFactor = wG * .12;', emissive: 'totalEmissiveRadiance += diffuseColor.rgb * vec3( 1., .82, .58 ) * wE;', normal: 'normal = normalize( normal * ( 1. - .85 * min( 1., dot( wN, wN ) ) ) + ( viewMatrix * vec4( wN, 0. ) ).xyz * ( 1. - wG ) );', after: 'reflectedLight.indirectDiffuse *= mix( .5, 1., wO ); reflectedLight.indirectSpecular *= 1. + wG * 1.3;', push: '1.5',
  });
}
