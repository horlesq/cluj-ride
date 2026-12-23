// Loads what the whole city needs at the start: roads and names (city.bin) and the distant view (far.bin). The tiles follow in src/tiles.js.
import { unpack, decodeCity } from './gen/format.js';
import { Ground } from './tiles.js';
let done = 0, total = 0, report = () => {};
export function onProgress(f) { report = f; }
export const ver = (u) => `${u}?v=${__V__}`;
export async function track(p) { total++; const r = await p; done++; report(done / total); return r; }

async function gunzip(url) {
  const res = await fetch(ver(url));
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  const buf = await res.arrayBuffer(), head = new Uint8Array(buf, 0, 2);
  if (head[0] !== 0x1f || head[1] !== 0x8b) return buf; // the server already unpacked it
  return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
/** decodes a picture to RGBA; into = { data, at } writes it into an existing array */
export async function imageData(url, into) {
  const bmp = await createImageBitmap(await (await fetch(ver(url))).blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const w = bmp.width, h = bmp.height, S = Math.min(h, 1024), cv = document.createElement('canvas'); cv.width = w; cv.height = S; // read in slices: one canvas for a long strip is too big for iOS
  const g = cv.getContext('2d', { willReadFrequently: true }), data = into ? into.data : new Uint8Array(w * h * 4); let o = into ? into.at : 0;
  for (let y = 0; y < h; y += S) { const k = Math.min(S, h - y); g.globalCompositeOperation = 'copy'; g.drawImage(bmp, 0, y, w, k, 0, 0, w, k); data.set(g.getImageData(0, 0, w, k).data, o); o += w * k * 4; }
  bmp.close(); cv.width = cv.height = 0; return { width: w, height: h, data };
}

export async function loadCity() {
  const [c, f, tr] = await Promise.all(['city.bin', 'far.bin', 'transit.bin'].map((n) => track(gunzip(`data/${n}`)))), city = decodeCity(JSON.parse(new TextDecoder().decode(c))), far = unpack(f).chunks, S = city.tile;
  city.transit = JSON.parse(new TextDecoder().decode(tr));
  // how far the game's ground lies above the real one (gentle relief is stretched, see tools/build.py): effort and display use the real slope and altitude
  city.liftAt = (x, z) => { const L = city.lift; if (!L) return 0; const [x0, z0] = city.bounds, nz = L.d.length / L.nx, u = Math.min(L.nx - 1.001, Math.max(0, (x - x0) / L.step)), v = Math.min(nz - 1.001, Math.max(0, (z - z0) / L.step)), i = u | 0, j = v | 0, a = u - i, b = v - j, q = (m, n) => L.d[n * L.nx + m] / 10; return (q(i, j) * (1 - a) + q(i + 1, j) * a) * (1 - b) + (q(i, j + 1) * (1 - a) + q(i + 1, j + 1) * a) * b; };
  // tram rails for the bike: distance to the nearest groove and its direction
  { const C = new Map(), K = 14; for (const r of city.roads) if (r.t === 'tram' && !(r.ly < 0)) for (let i = 2; i < r.p.length; i += 2) { const a = r.p[i - 2], b = r.p[i - 1], c = r.p[i], d = r.p[i + 1], L = Math.hypot(c - a, d - b); if (L < .05) continue; for (let t = 0; t <= L + K / 2; t += K / 2) { const k = `${Math.floor((a + (c - a) * Math.min(1, t / L)) / K)},${Math.floor((b + (d - b) * Math.min(1, t / L)) / K)}`; if (!C.has(k)) C.set(k, new Set()); C.get(k).add([a, b, (c - a) / L, (d - b) / L, L].join()); } }
    for (const [k, v] of C) C.set(k, [...v].map((q) => q.split(',').map(Number))); city.rail = (x, z) => { let best = null, bd = .3; const i = Math.floor(x / K), j = Math.floor(z / K); for (let u = -1; u <= 1; u++) for (let w = -1; w <= 1; w++) for (const [a, b, dx, dz, L] of C.get(`${i + u},${j + w}`) || []) { const t = (x - a) * dx + (z - b) * dz; if (t < 0 || t > L) continue; const o = Math.abs(Math.abs((x - a) * dz - (z - b) * dx) - .72); if (o < bd) { bd = o; best = [o, dx, dz]; } } return best; }; }
  for (const n of city.nodes) n[2] -= city.liftAt(n[0], n[1]); // routes weigh the real climb
  city.ground = new Ground(S, far.find((q) => q.kind === 'coarse'), city.bounds[0], city.bounds[1], city.base); city.far = far;
  const at = new Map(); for (const e of city.edges) { const p = city.roads[e[2]].p, m = (e[3] + e[4]) >> 1, k = `${Math.floor(p[2 * m] / S)}_${Math.floor(p[2 * m + 1] / S)}`; if (!at.has(k)) at.set(k, []); at.get(k).push(e); } city.edgesOf = (k) => at.get(k) || []; return city;
}
