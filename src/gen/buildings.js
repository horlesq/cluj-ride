import { Buf } from '../buf.js';

// (No three.js in here: this runs in the tile worker, src/tile-worker.js, and in tools/cook.mjs.)
// Walls, cornices, eaves and roofs of all buildings, merged into tiles. Windows, gates and shopfronts are baked Blender
// models (tools/blender/facades.py) placed bay by bay in the wall shader, with relief and depth.
const F = Object.fromEntries(['cu_plain', 'cu_pediment', 'cu_arched', 'cu_baroque', 'cu_balcony', 'cu_twin', 'cg_window', 'cg_gate', 'cg_shop_arch', 'cg_shop_wood', 'cg_shop_door', 'cg_door', 'hs_window', 'hs_window2', 'hs_door', 'bl_window', 'bl_window_ac', 'bl_loggia', 'bl_balcony', 'bl_entry', 'pb_window', 'pb_door', 'md_glass', 'md_strip', 'in_shop', 'in_clad', 'ch_lancet'].map((n, i) => [n, i]));
const NONE = 255;
export const Q = 80; // positions are whole numbers of 1/80 m from the middle of the tile
export const hash = (n) => { let x = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };
const pick = (a, r) => a[Math.min(a.length - 1, (r * a.length) | 0)];

// look of a building: bay width, ground floor [common, second, third, door], upper floors [main, alternative, rule, first-floor accent]
function style(b, h) {
  const r = h(1), q = h(2);
  switch (b.k) {
    case 'core': { const up = pick([F.cu_plain, F.cu_pediment, F.cu_arched, F.cu_baroque, F.cu_plain, F.cu_twin], r), shop = pick([F.cg_shop_arch, F.cg_shop_wood, F.cg_shop_door], q); return { bay: 3.2, shop: [shop, pick([shop, F.cg_shop_door, F.cg_shop_wood], h(3)), F.cg_window, F.cg_gate], quiet: [F.cg_window, F.cg_window, F.cg_window, h(4) < .5 ? F.cg_door : F.cg_gate], up: [up, h(5) < .3 ? pick([F.cu_plain, F.cu_twin, F.cu_pediment], h(6)) : up, 1, h(7) < .45 ? F.cu_balcony : up] }; }
    case 'mid': { const old = r < .55, up = old ? pick([F.cu_plain, F.hs_window2, F.cu_pediment], q) : F.hs_window; return { bay: 3.2, shop: b.s ? [F.cg_shop_door, F.cg_window, up, F.cg_door] : [up, F.cg_window, up, F.cg_door], quiet: [old ? F.cg_window : up, up, up, F.cg_door], up: [up, up, 0, up] }; }
    case 'house': { const w = r < .5 ? F.hs_window : F.hs_window2; return { bay: 3.4, shop: [w, w, w, F.hs_door], quiet: [w, w, w, F.hs_door], up: [w, w, 0, w] }; }
    case 'block': return { bay: b.st ? b.st[0] / 100 : 3.4, shop: b.s ? (q < .5 ? [F.in_shop, F.cg_shop_door, F.in_shop, F.bl_entry] : [F.in_shop, F.bl_window, F.md_glass, F.bl_entry]) : [F.bl_window, F.bl_window, F.bl_window_ac, F.bl_entry], quiet: [F.bl_window, F.bl_window_ac, F.bl_window, F.bl_entry], up: [F.bl_window, r < .34 ? F.bl_loggia : F.bl_balcony, 2 + (b.st ? Math.min(85, Math.max(b.st[1], 24 + (h(6) * 26 | 0))) : 42), F.bl_window_ac] };
    case 'public': return r < .72 ? { bay: 3.4, shop: [F.pb_window, F.pb_window, F.pb_window, F.pb_door], quiet: [F.pb_window, F.pb_window, F.pb_window, F.pb_door], up: [F.pb_window, F.pb_window, 0, F.pb_window] } : { bay: 3.2, shop: b.s ? [F.in_shop, F.md_glass, F.in_shop, F.in_shop] : [F.md_glass, F.md_strip, F.md_glass, F.pb_door], quiet: [F.md_strip, F.md_strip, F.md_glass, F.pb_door], up: q < .5 ? [F.md_glass, F.md_glass, 0, F.md_glass] : [F.md_strip, F.md_strip, 0, F.md_strip] };
    case 'industrial': return { bay: 4, shop: [F.in_shop, F.in_shop, F.in_clad, F.in_shop], quiet: [F.in_clad, F.in_clad, F.in_clad, F.in_clad], up: [F.in_clad, F.in_clad, 0, F.in_clad] };
    case 'church': return { bay: 5.6, one: true, shop: [F.ch_lancet, F.ch_lancet, F.ch_lancet, F.ch_lancet], quiet: [F.ch_lancet, F.ch_lancet, F.ch_lancet, F.ch_lancet], up: [NONE, NONE, 0, NONE] };
    default: return { bay: 99, shop: [NONE, NONE, NONE, NONE], quiet: [NONE, NONE, NONE, NONE], up: [NONE, NONE, 0, NONE] };
  }
}

const lin = (v) => (v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4), rgb = (hex) => [1, 3, 5].map((i) => lin(parseInt(hex.slice(i, i + 2), 16) / 255));
const i16 = (v) => Math.max(-32767, Math.min(32767, Math.round(v)));

// real facades cut out of street panoramas (tools/facades_real.py): pages in an array texture
class Photo {
  constructor(O) { this.O = O; this.p = new Buf(Int16Array); this.n = new Buf(Int8Array); this.uv = new Buf(Float32Array); this.l = new Buf(Uint8Array); this.i = new Buf(Uint32Array); }
  quad(a, e, nx, nz, y0, y1, [, , page, x, y, w, h]) { const O = this.O, b = this.p.length / 4, S = 2048, u0 = (x + .5) / S, u1 = (x + w - .5) / S, v0 = (y + .5) / S, v1 = (y + h - .5) / S; for (const [P, Y, u, v] of [[a, y0, u1, v1], [a, y1, u1, v0], [e, y1, u0, v0], [e, y0, u0, v1]]) { this.p.push(i16((P[0] + nx * .02 - O[0]) * Q), i16((Y - O[1]) * Q), i16((P[1] + nz * .02 - O[2]) * Q), 0); this.n.push(nx * 127, 0, nz * 127, 0); this.uv.push(u, v); this.l.push(page, 0, 0, 0); } this.i.push(b, b + 1, b + 2, b, b + 2, b + 3); }
  geo() { return this.i.length ? { mat: 'photo', a: { position: [this.p.done(), 4], normal: [this.n.done(), 4, 1], fuv: [this.uv.done(), 2], lay: [this.l.done(), 4] }, i: this.i.done() } : null; }
}

/** Walls: position, normal, facade coordinates (cm), colour, aA = storey height, storeys + 64 x bays, seed, bay width; aG / aU = facade models of ground and upper floors. */
class Tile {
  constructor(O) { this.O = O; const b = Uint8Array, s = Int16Array; this.p = new Buf(s); this.n = new Buf(Int8Array); this.uv = new Buf(s); this.c = new Buf(b); this.a = new Buf(s); this.g = new Buf(b); this.u = new Buf(b); this.i = new Buf(Uint32Array); }
  quad(P, n, uv, c, A, g, u) { const O = this.O, b = this.p.length / 4, C = c.map((x) => Math.min(255, x * 255 + .5)); for (let k = 0; k < 4; k++) { const p = P[k]; this.p.push(i16((p[0] - O[0]) * Q), i16((p[1] - O[1]) * Q), i16((p[2] - O[2]) * Q), 0); this.n.push(n[0] * 127, n[1] * 127, n[2] * 127, 0); this.uv.push(i16(uv[k][0] * 100), i16(uv[k][1] * 100)); this.c.push(C[0], C[1], C[2], 255); this.a.push(i16(A[0] * 1000), A[1], i16(A[2] * 1000), i16(A[3] * 1000)); this.g.push(...g); this.u.push(...u); } this.i.push(b, b + 1, b + 2, b, b + 2, b + 3); }
  geo() { return this.i.length ? { mat: 'wall', shadow: 1, a: { position: [this.p.done(), 4], normal: [this.n.done(), 4, 1], fuv: [this.uv.done(), 2], color: [this.c.done(), 4, 1], aA: [this.a.done(), 4], aG: [this.g.done(), 4], aU: [this.u.done(), 4] }, i: this.i.done() } : null; }
}

/** t = { buildings, roofs: { v, f }, O }; geo = false only lists the street fronts (for the furniture). Returns { geos, colliders, onRoof, facades }. */
/** Colours measured against grey asphalt come out too pale; creams and ochres get their strength back, cold tints (often a windscreen) do not. */
const warm = (c) => { const m = (c[0] + c[1] + c[2]) / 3, sat = (Math.max(...c) - Math.min(...c)) / Math.max(.02, ...c), k = c[0] >= c[1] && c[1] >= c[2] ? 1 + .7 * Math.max(0, Math.min(1, (.6 - sat) / .35)) : c[0] >= c[2] ? 1.2 : .6; return c.map((x) => Math.max(.01, m + (x - m) * k)); };
const f32 = Math.fround, h11 = (p) => { p = f32(p * f32(.1031)); p = f32(p - Math.floor(p)); p = f32(p * f32(p + f32(33.33))); p = f32(p * f32(p + p)); return p - Math.floor(p); }; // the same dice as in the wall shader
const FRAC = { [F.bl_window]: .559, [F.hs_window]: .4375, [F.hs_window2]: .344, [F.pb_window]: .647, [F.cu_plain]: .3625, [F.cu_pediment]: .3625, [F.cu_arched]: .375, [F.cu_baroque]: .3625, [F.cg_window]: .344, [F.bl_balcony]: .93, [F.bl_loggia]: .93, [F.in_shop]: .95, [F.cg_shop_door]: .844, [F.cg_door]: .375, [F.hs_door]: .3125, [F.bl_entry]: .47 };
const BALC = ['#b9b4a8', '#c9c2b0', '#a4552f', '#7a8f9c', '#8fa37d', '#d8d3c4', '#b7783f', '#90403a'];
export function buildBuildings(t, q, geo = true) {
  const O = t.O, photo = new Photo(O), T = new Tile(O), ro = { p: new Buf(Int16Array), n: new Buf(Int8Array), c: new Buf(Uint8Array) }, colliders = [], onRoof = { chimney: [], dormer: [], antenna: [], roof_hut: [], roof_vents: [] }, facades = [], doors = [], parts = {}, R = t.roofs, PL = [NONE, NONE, NONE, NONE];
  for (const b of t.buildings) {
    const top = b.yt + b.wh, rings = [b.o, ...b.h], h = (s) => hash((b.id % 2147483647) * 31 + s * 977), [cx, cz] = b.o;
    rings.forEach((r) => { for (let i = 0; i < r.length; i += 2) { const j = (i + 2) % r.length; colliders.push(r[i], r[i + 1], r[j], r[j + 1], b.y - 2, top); } });
    if (b.hide) continue;
    const S = style(b, h), seed = h(9), k = b.nw ? 1 : .94 + h(10) * .12, c = (b.nw ? rgb(b.c) : warm(rgb(b.c))).map((x) => x * k), fh = S.one ? b.wh - .4 : b.fh, lv = S.one ? 1 : b.lv, fancy = b.nw ? !b.f : b.k === 'core' || b.k === 'public' || b.k === 'church' || (b.k === 'mid' && h(1) < .55);
    const trim = b.k === 'stone' || b.k === 'church' ? c.map((x) => x * .9) : c.map((x) => x * .55 + .33); let doorDone = !!b.en;
    const put = (n, x, y, z, yaw, k, c, sx = 1) => (parts[n] ??= []).push(x, y, z, yaw, k, c[0], c[1], c[2], sx), balcony = rgb(b.st?.[2] || (h(22) < .45 ? b.c : BALC[h(23) * BALC.length | 0])), open = h(21) < .55 ? 'balc_solid' : 'balc_bars', shut = b.k === 'block' ? .2 + h(24) * .5 : 0;
    const stairs = (x, z, y, nx, nz, out) => { // down to the ground where the slope leaves a door hanging: straight out, or along the wall if that would end in the street
      if (!q.ground) return; const run = (dx, dz, x0, z0, w) => { const S = []; for (let k = 0; k < 14; k++) { const Y = y - .17 * (k + 1), X = x0 + dx * k * .3, Z = z0 + dz * k * .3; if (q.ground.at(X, Z) > Y - .06) return S; const g = q.ground.kind(X, Z); if (g === 1 || g === 2 && k > 3 && w === 1) return null; S.push([X, Y, Z, Math.atan2(dx, dz), w]); } return S; };
      const m = Math.max(.6, out - .8), S = run(nx, nz, x + nx * out, z + nz * out, 1) || run(nz, -nx, x + nx * m + nz * 1.2, z + nz * m - nx * 1.2, .75) || run(-nz, nx, x + nx * m - nz * 1.2, z + nz * m + nx * 1.2, .75) || []; for (const [X, Y, Z, w, k] of S) put('stair', X, Y, Z, w, 1, [1, 1, 1], k);
    };
    const hang = (X, w, y, a, e, L, nx, nz, id) => { const t = X / L, r = hash(b.id % 99991 + id * 7919); put(r < shut ? 'balc_closed' : open, e[0] + (a[0] - e[0]) * t, y, e[1] + (a[1] - e[1]) * t, Math.atan2(nx, nz), 1, r < shut * .4 ? [.72, .72, .7] : balcony, Math.max(.45, Math.min(2.4, w / 3))); };
    rings.forEach((r, ri) => {
      const n = r.length / 2, fl = b.e[ri], V = (i) => [r[2 * ((i + n) % n)], r[2 * ((i + n) % n) + 1]], N = []; for (let i = 0; i < n; i++) { const a = V(i), e = V(i + 1), dx = e[0] - a[0], dz = e[1] - a[1], L = Math.hypot(dx, dz) || 1; N.push([dz / L, -dx / L, L]); }
      const miter = (i, d) => { const a = N[(i - 1 + n) % n], e = N[i % n], p = V(i); let mx = a[0] + e[0], mz = a[1] + e[1]; const l = Math.hypot(mx, mz) || 1; mx /= l; mz /= l; const s = d / Math.max(.45, mx * e[0] + mz * e[1]); return [p[0] + mx * s, p[1] + mz * s]; };
      for (let i = 0; i < n; i++) {
        const a = V(i), e = V(i + 1), [nx, nz, L] = N[i], kind = fl[i]; if (L < .05) continue;
        let nb = kind === '2' || b.nw ? 0 : Math.floor((L - .9) / S.bay); if (!nb && L > 2.3 && !b.nw && kind !== '2' && S.bay < 5) nb = 1; const bay = nb ? Math.min(S.bay * 1.18, (L - .5) / nb) : 1, street = kind === '0'; let g = street ? S.shop : S.quiet;
        if (street && !doorDone && nb) doorDone = true; else if (nb < 3 || !street) g = [g[0], g[1], g[2], g[0]];
        const A = [fh, lv + (nb ? nb * 64 : 0), seed + (i * 7 % 13), nb ? bay : 0], yb = b.y - 1.6, mg = nb ? (L - nb * bay) / 2 : 0;
        // a layout of its own: measured in photos, or the regular rhythm with the doors where the map has entrances; long blocks have one for every staircase
        const own = kind !== '2' && b.mw?.find((m) => m[0] === ri && m[1] === i), ents = kind !== '2' && b.en ? b.en.filter((m) => m[0] === ri && m[1] === i).map((m) => m[2] / 100) : [], bl = b.k === 'block', win0 = bl ? F.bl_window : b.k === 'core' ? S.up[0] : b.k === 'public' ? F.pb_window : F.hs_window;
        const M = own || (nb && kind !== '2' && lv > 1 && !S.one && FRAC[win0] && (ents.length || bl && street && L > 24 && !b.en) ? (() => { const sd = Math.round(A[2] * 1000) / 1000, X = (k) => mg + (k + .5) * bay, D = ents.length ? ents : Array.from({ length: b.s ? 1 : Math.max(1, Math.round(L / 16)) }, (_, j, n = b.s ? 1 : Math.max(1, Math.round(L / 16))) => X(Math.min(nb - 1, Math.floor((j + .5) / n * nb)))), up = [], gr = []; for (let k = 0; k < nb; k++) { const balc = bl && h11(f32(f32((k % 4) * f32(2.3)) + f32(Math.floor(sd) * f32(9.1)))) < (S.up[2] - 2) / 100, d = D.find((x) => Math.abs(x - X(k)) <= bay / 2 + .01); up.push(X(k) * 100, bay * (balc ? 93 : FRAC[win0] * 100), balc ? (S.up[1] === F.bl_balcony ? 1 : 2) : 0); if (d !== undefined) gr.push(d * 100, bay * 47, 3); else gr.push(X(k) * 100, bay * (b.s && street ? 95 : FRAC[win0] * 100), b.s && street && b.k !== 'house' ? 4 : 0); } return [ri, i, up, gr]; })() : null);
        // seen from the street, a wall runs from e (left) to a (right)
        const ph = q.photo && b.ph?.find((f) => f[0] === ri && f[1] === i); if (ph) { photo.quad(a, e, nx, nz, b.yt, top, ph); T.quad([[a[0], yb, a[1]], [a[0], b.yt + .02, a[1]], [e[0], b.yt + .02, e[1]], [e[0], yb, e[1]]], [nx, 0, nz], [[L, yb - b.yt], [L, 0], [0, 0], [0, yb - b.yt]], c, [fh, lv, seed, 0], PL, PL); }
        else if (M) { // every column where it belongs
          const m = M, at = (x) => [e[0] + (a[0] - e[0]) * x / L, e[1] + (a[1] - e[1]) * x / L], g0 = own ? b.g0 : fh, win = win0, sd = seed + (i * 7 % 13);
          const zone = (cols, y0, y1, fh, lv, v0, mod) => { let x0 = 0; const q = (x1, x2, A, u, off) => { if (x2 - x1 < .02) return; const p = at(x1), r = at(x2); T.quad([[r[0], y0, r[1]], [r[0], y1, r[1]], [p[0], y1, p[1]], [p[0], y0, p[1]]], [nx, 0, nz], [[x2 - off, v0], [x2 - off, v0 + y1 - y0], [x1 - off, v0 + y1 - y0], [x1 - off, v0]], c, A, u, u); };
            cols.forEach(([x, w, ty], k) => { const u = mod(ty, w), s = Math.max(.5, w / (FRAC[u] || .5)), l = Math.max(x0, k ? (cols[k - 1][0] + cols[k - 1][1] / 2 + x - w / 2) / 2 : 0, x - s / 2, 0), r = Math.min(L, x + s / 2, k < cols.length - 1 ? (x + w / 2 + cols[k + 1][0] - cols[k + 1][1] / 2) / 2 : L); if (r - l < .2) return; q(x0, l, [fh, lv, sd, 0], PL, 0); q(l, r, [fh, lv + 64, sd + k * .037, s], [u, u, u, u], x - s / 2); x0 = r; }); q(x0, L, [fh, lv, sd, 0], PL, 0); };
          const tri = (v) => { const o = []; for (let k = 0; k < v.length; k += 3) o.push([v[k] / 100, v[k + 1] / 100, v[k + 2]]); return o; }, up = tri(m[2]), gr = m[3].length ? tri(m[3]) : up.map(([x, w]) => [x, w, 0]); let door = gr.some((q) => q[2] === 3);
          if (!door && street && !doorDone && gr.length > 1) { const k = gr.length >> 1; gr[k] = [gr[k][0], 1.5, 3]; } if (street) doorDone = true;
          zone(gr, yb, b.yt + g0, g0, 1, yb - b.yt, (ty, w) => ty === 4 ? (b.k === 'block' || b.k === 'public' ? F.in_shop : F.cg_shop_door) : ty === 3 ? (b.k === 'block' ? F.bl_entry : b.k === 'core' ? F.cg_door : F.hs_door) : b.k === 'core' ? F.cg_window : win);
          zone(up, b.yt + g0, top, b.fh, lv, b.fh, (ty, w) => ty === 1 ? F.bl_balcony : ty === 2 ? F.bl_loggia : win);
          up.forEach(([x, w, ty], k) => { if (ty) for (let f = 1; f < lv; f++) { const y = b.yt + g0 + (f - 1) * b.fh; if (y + 2.3 < top) hang(x, w, y + .1, a, e, L, nx, nz, f * 41 + k); } });
          for (const [x, w, ty] of gr) { const p = at(x), yw = Math.atan2(nx, nz); if (ty === 3) doors.push({ b, x: p[0], z: p[1], nx, nz }); if (ty === 3 && b.k === 'block') { put('canopy', p[0], b.yt + .05, p[1], yw, 1, balcony); stairs(p[0], p[1], b.yt, nx, nz, 1.7); } else if (ty === 3 && !q.lite && (b.k === 'house' || b.k === 'mid')) { put('stoop', p[0], b.yt - .12, p[1], yw, 1, [1, 1, 1]); stairs(p[0], p[1], b.yt - .16, nx, nz, .9); if (h(33) < .6) put('porch', p[0], b.yt - .05, p[1], yw, 1, [1, 1, 1]); } if (ty === 4 && hash(x * 977 + b.id % 9973) < .45) put('awning', p[0], b.yt - .1, p[1], yw, 1, rgb(BALC[hash(x * 31 + b.id % 997) * BALC.length | 0]), Math.max(.5, w / 3)); }
        }
        else T.quad([[a[0], yb, a[1]], [a[0], top, a[1]], [e[0], top, e[1]], [e[0], yb, e[1]]], [nx, 0, nz], [[L - mg, yb - b.yt], [L - mg, b.wh], [-mg, b.wh], [-mg, yb - b.yt]], c, A, nb ? g : PL, nb ? S.up : PL);
        if (!ph && nb && b.k === 'block' && kind !== '2' && !M) {
          const sd = Math.round(A[2] * 1000) / 1000, yw = Math.atan2(nx, nz); if (S.up[1] === F.bl_balcony) for (let k = 0; k < nb; k++) if (h11(f32(f32((k % 4) * f32(2.3)) + f32(Math.floor(sd) * f32(9.1)))) < (S.up[2] - 2) / 100) for (let f = 1; f < lv; f++) if ((f + .8) * fh < b.wh) hang(mg + (k + .5) * bay, bay * .92, b.yt + f * fh + .08, a, e, L, nx, nz, f * 41 + k + i * 1009);
          if (street && g[3] === F.bl_entry) { const k = Math.floor(nb * h11(f32(sd * f32(5.1)))), x = mg + (k + .5) * bay; put('canopy', e[0] + (a[0] - e[0]) * x / L, b.yt + .05, e[1] + (a[1] - e[1]) * x / L, yw, 1, balcony); stairs(e[0] + (a[0] - e[0]) * x / L, e[1] + (a[1] - e[1]) * x / L, b.yt, nx, nz, 1.7); }
        }
        if (!ph && nb && b.k === 'core' && S.up[2] === 1 && S.up[3] === F.cu_balcony && kind !== '2' && !M && lv > 1) { // the iron balconies of the old town, where the picture has a balcony door
          const c0 = Math.floor((nb - .5) * .5); for (const k of new Set(nb > 6.5 ? [c0, 1, nb - 2] : [c0])) { const x = mg + (k + .5) * bay; put('balc_bars', e[0] + (a[0] - e[0]) * x / L, b.yt + fh + .1, e[1] + (a[1] - e[1]) * x / L, Math.atan2(nx, nz), .78, [1, 1, 1], bay * .3); }
        }
        if (!ph && kind !== '2' && !q.lite) { // steps and little roofs at the doors, downpipes, boxes and dishes on the walls
          const yw = Math.atan2(nx, nz), at = (x) => [e[0] + (a[0] - e[0]) * x / L, e[1] + (a[1] - e[1]) * x / L], sd = Math.round(A[2] * 1000) / 1000, m = !!M;
          if (nb && !m && street && [F.hs_door, F.cg_door, F.pb_door].includes(g[3])) { const x = mg + (Math.floor(nb * h11(f32(sd * f32(5.1)))) + .5) * bay, p = at(x); if (b.k === 'house' || b.k === 'mid') { put('stoop', p[0], b.yt - .12, p[1], yw, 1, [1, 1, 1]); stairs(p[0], p[1], b.yt - .16, nx, nz, .9); if (h(33) < .6) put('porch', p[0], b.yt - .05, p[1], yw, 1, [1, 1, 1]); } }
          if (b.k === 'block' && !own) for (let f = 1; f < lv; f++) for (let k = 0; k < nb; k++) { const r = hash(b.id % 9973 + f * 131 + k * 17 + i * 1013); if (r < .05 || r > .975) { const p = at(mg + (k + .5) * bay + (r < .05 ? 1.25 : -1.3)); put(r < .05 ? 'ac' : 'wall_dish', p[0], b.yt + f * fh + (r < .05 ? .55 : 1.1), p[1], yw, 1, [1, 1, 1]); } }
          if (L > 5 && (street || h(34 + i) < .5) && b.wh > 3) { const x = h(35 + i) < .5 ? .22 : L - .22, w = .055, o = .1, c2 = b.k === 'block' ? [.42, .42, .41] : trim.map((v) => v * .75), y0 = b.yt - .3, y1 = top - .05; for (const [xa, oa, xb, ob, n1] of [[x - w, .02, x - w, o, -1], [x - w, o, x + w, o, 0], [x + w, o, x + w, .02, 1]]) { const p = at(xa), r = at(xb), P = [p[0] + nx * oa, p[1] + nz * oa], R2 = [r[0] + nx * ob, r[1] + nz * ob], tx = (a[0] - e[0]) / L, tz = (a[1] - e[1]) / L; T.quad([[R2[0], y0, R2[1]], [R2[0], y1, R2[1]], [P[0], y1, P[1]], [P[0], y0, P[1]]], n1 ? [tx * n1, 0, tz * n1] : [nx, 0, nz], [[0, 0], [0, 1], [1, 1], [1, 0]], c2, [0, 0, 0, -1], PL, PL); } }
        }
        if (!ph && !M && nb && street && g[3] !== g[0]) { const x = mg + (Math.floor(nb * h11(f32(Math.round(A[2] * 1000) / 1000 * f32(5.1)))) + .5) * bay; doors.push({ b, x: e[0] + (a[0] - e[0]) * x / L, z: e[1] + (a[1] - e[1]) * x / L, nx, nz }); }
        if (street && L > 2.4) facades.push({ b, a, e, nx, nz, L, nb, bay, photo: !!ph, shop: b.k === 'core' || b.k === 'mid' || b.k === 'block' || b.k === 'industrial' || b.k === 'public' });
        if (kind === '2' && !b.f) continue;
        // mouldings: a profile (out, up) swept along the edge
        const sweep = (prof, cc, y0) => { if (q.lite && prof.length === 7) prof = [prof[0], prof[4], prof[6]]; for (let j = 1; j < prof.length; j++) { const [o0, u0] = prof[j - 1], [o1, u1] = prof[j], p0 = miter(i, o0), p1 = miter(i, o1), q0 = miter(i + 1, o0), q1 = miter(i + 1, o1); let no = u1 - u0, nu = o0 - o1; const l = Math.hypot(no, nu) || 1; no /= l; nu /= l; T.quad([[p0[0], y0 + u0, p0[1]], [p1[0], y0 + u1, p1[1]], [q1[0], y0 + u1, q1[1]], [q0[0], y0 + u0, q0[1]]], [nx * no, nu, nz * no], [[0, 0], [0, 1], [1, 1], [1, 0]], cc, [0, 0, 0, -1], PL, PL); } };
        if (b.bd && !ph) { const cc = rgb(b.bd), g0 = b.g0 || fh; for (let f = 0; f < lv - (g0 ? 1 : 0); f++) sweep([[0, -.26], [.035, -.24], [.035, .1], [0, .12]], cc, b.yt + g0 + f * fh); } // painted bands at the floor lines, as in the photos
        if (ph) { if (b.f) sweep([[0, -.12], [.16, -.1], [.16, .1], [-.2, .1]], trim, top); } else if (fancy && b.k !== 'public') { sweep([[0, -.62], [.05, -.6], [.05, -.42], [.16, -.36], [.2, -.24], [.34, -.2], [.38, -.02]], trim, top); if (b.f) sweep([[.38, -.02], [.38, .03], [0, .06]], trim, top); }
        else if (b.f) sweep([[.0, -.32], [.09, -.3], [.09, .12], [-.2, .12]], trim, top);
        if (!b.f) { const o = fancy ? .5 : .42, dn = -o * b.t; sweep([[0, fancy ? -.05 : dn * .3], [o, dn - .03], [o + .1, dn - .02], [o + .12, dn + .1], [o, dn + .11]], [.2, .19, .18], top); sweep([[o, dn + .1], [0, .1]], roofTint(b), top); }
      }
    });
    // ---- roof
    const [v0, f0, nf, ng] = b.ri, rc = roofTint(b), layer = b.f ? 3 : b.k === 'church' ? 9 : h(11) < .16 && b.k !== 'house' ? 10 : h(12) < .45 ? 9 : 11, P = (t) => { const o = (v0 + R.f[t]) * 3; return [cx + R.v[o] / 50, top + R.v[o + 2] / 100 + (b.f ? .02 : .1), cz + R.v[o + 1] / 50]; };
    for (let t = f0; t < f0 + nf; t += 3) { let x = P(t), y = P(t + 1), z = P(t + 2); let u = [y[0] - x[0], y[1] - x[1], y[2] - x[2]], w = [z[0] - x[0], z[1] - x[1], z[2] - x[2]], m = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]; if (m[1] < 0) { [y, z] = [z, y]; m = m.map((q) => -q); } const l = Math.hypot(...m) || 1; for (const p of [x, y, z]) { ro.p.push(i16((p[0] - O[0]) * Q), i16((p[1] - O[1]) * Q), i16((p[2] - O[2]) * Q), 0); ro.n.push(m[0] / l * 127, m[1] / l * 127, m[2] / l * 127, 0); ro.c.push(Math.min(255, rc[0] * 255), Math.min(255, rc[1] * 255), Math.min(255, rc[2] * 255), layer); } }
    for (let t = f0 + nf; t < f0 + nf + ng; t += 3) { // gable walls
      let x = P(t), y = P(t + 1), z = P(t + 2); const ap = [x, y, z].sort((p, q) => q[1] - p[1])[0], [p, s] = [x, y, z].filter((q) => q !== ap), dx = s[0] - p[0], dz = s[2] - p[2], L = Math.hypot(dx, dz) || 1; let nx = dz / L, nz = -dx / L; const mid = [(p[0] + s[0]) / 2 + nx * .4, (p[2] + s[2]) / 2 + nz * .4]; if (inside(b.o, mid)) { nx = -nx; nz = -nz; }
      const hgt = ap[1] - p[1]; T.quad([p, s, ap, ap], [nx, 0, nz], [[0, b.wh], [L, b.wh], [L / 2, b.wh + hgt], [L / 2, b.wh + hgt]], c, [fh, lv, seed, 0], PL, PL); T.quad([p, ap, s, s], [nx, 0, nz], [[0, b.wh], [L / 2, b.wh + hgt], [L, b.wh], [L, b.wh]], c, [fh, lv, seed, 0], PL, PL);
    }
    if (!b.f && b.k !== 'church') {
      const N = b.k === 'core' ? 2 : 1;
      for (let j = 0; j < N; j++) { const t = f0 + 3 * Math.floor(h(20 + j) * nf / 3); if (nf && h(30 + j) < .75) { const x = P(t), y = P(t + 1), z = P(t + 2), w = [.4, .35, .25], q = [0, 1, 2].map((i) => x[i] * w[0] + y[i] * w[1] + z[i] * w[2]); onRoof.chimney.push([q[0], q[1] - .5, q[2], h(40) * 6.28, .8 + h(41 + j) * .3]); } }
      if (b.k === 'core' && b.t > .5) { const n = b.o.length / 2; for (let i = 0; i < n; i++) { if (b.e[0][i] !== '0') continue; const ax = b.o[2 * i], az = b.o[2 * i + 1], j = (i + 1) % n, dx = b.o[2 * j] - ax, dz = b.o[2 * j + 1] - az, L = Math.hypot(dx, dz); if (L < 9 || h(50) > .5) continue; const m = Math.floor(L / 5.2); for (let s = 0; s < m; s++) { const t = (s + .5) / m, nx = dz / L, nz = -dx / L, q = [ax + dx * t - nx * 1.5, az + dz * t - nz * 1.5]; if (inside(b.o, [q[0] - nx * 2.5, q[1] - nz * 2.5]) && t * L > 2.6 && (1 - t) * L > 2.6) onRoof.dormer.push([q[0], top + 1.5 * b.t - .25, q[1], Math.atan2(nx, nz), 1]); } } }
    } else if (b.f && (b.k === 'block' || b.k === 'public') && b.lv > 3) { // lift huts and vents along the longest side
      let bi = 0, bl = 0; const n = b.o.length; for (let i = 0; i < n; i += 2) { const j = (i + 2) % n, L = Math.hypot(b.o[j] - b.o[i], b.o[j + 1] - b.o[i + 1]); if (L > bl) { bl = L; bi = i; } } const j = (bi + 2) % n, dx = (b.o[j] - b.o[bi]) / bl, dz = (b.o[j + 1] - b.o[bi + 1]) / bl, m = Math.max(1, Math.round(bl / 19));
      for (let k = 0; k < m; k++) { const s = (k + .5) / m * bl, X = b.o[bi] + dx * s - dz * 5.4, Z = b.o[bi + 1] + dz * s + dx * 5.4, y = Math.atan2(dz, -dx); if ([[2, 0], [-2, 0], [0, 1.6], [0, -1.6]].every(([u, v]) => inside(b.o, [X + dx * u - dz * v, Z + dz * u + dx * v]))) onRoof.roof_hut.push([X, top, Z, y, 1]); const vx = X + dx * 5, vz = Z + dz * 5; if (inside(b.o, [vx, vz]) && h(70 + k) < .7) onRoof.roof_vents.push([vx, top, vz, y, 1]); }
      if (h(60) < .8) onRoof.antenna.push([cx + (b.o[4] - cx) * .4, top, cz + (b.o[5] - cz) * .4, h(61) * 6, 1.4]);
    } else if (b.k === 'block' && h(60) < .8) onRoof.antenna.push([cx + (b.o[4] - cx) * .4, top, cz + (b.o[5] - cz) * .4, h(61) * 6, 1.4]);
  }
  const geos = geo ? [T.geo(), ro.p.length ? { mat: 'roof', shadow: 1, a: { position: [ro.p.done(), 4], normal: [ro.n.done(), 4, 1], rcl: [ro.c.done(), 4] } } : null, photo.geo()].filter(Boolean) : [];
  return { geos, colliders: new Float32Array(colliders), onRoof, facades, doors, parts };
}
function roofTint(b) { return b.f ? [.36, .355, .34] : rgb(b.rc); }
export function inside(r, [x, z]) { let c = false; for (let i = 0, n = r.length, j = n - 2; i < n; j = i, i += 2) if ((r[i + 1] > z) !== (r[j + 1] > z) && x < (r[j] - r[i]) * (z - r[i + 1]) / (r[j + 1] - r[i + 1]) + r[i]) c = !c; return c; }

