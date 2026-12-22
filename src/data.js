// Loads the prepared map (public/data, made by tools/build.py) and answers "how high is the ground here".
const T = { i2: Int16Array, u2: Uint16Array, u4: Uint32Array, u1: Uint8Array, f4: Float32Array };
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
function unpack(buf) {
  const n = new DataView(buf).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), base = 4 + n;
  for (const c of head.chunks) for (const k in c) if (Array.isArray(c[k]) && T[c[k][2]]) { const [o, len, t] = c[k]; c[k] = new T[t](buf, base + o, len); }
  return head;
}
/** decodes a picture to RGBA; into = { data, at } writes it into an existing array */
export async function imageData(url, into) {
  const bmp = await createImageBitmap(await (await fetch(ver(url))).blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const w = bmp.width, h = bmp.height, S = Math.min(h, 1024), cv = document.createElement('canvas'); cv.width = w; cv.height = S; // read in slices: one canvas for a long strip is too big for iOS
  const g = cv.getContext('2d', { willReadFrequently: true }), data = into ? into.data : new Uint8Array(w * h * 4); let o = into ? into.at : 0;
  for (let y = 0; y < h; y += S) { const k = Math.min(S, h - y); g.globalCompositeOperation = 'copy'; g.drawImage(bmp, 0, y, w, k, 0, 0, w, k); data.set(g.getImageData(0, 0, w, k).data, o); o += w * k * 4; }
  bmp.close(); cv.width = cv.height = 0; return { width: w, height: h, data };
}

export class Ground {
  constructor(m, h, surf, bounds) { Object.assign(this, { m, h, surf, bounds }); this.decks = new Map(); }

  // terrain only; the same triangle diagonal as the mesh
  at(x, z) {
    const m = this.m, h = this.h;
    const fx = Math.min(Math.max((x - m.x0) / m.step, 0), m.nx - 1.001), fz = Math.min(Math.max((z - m.z0) / m.step, 0), m.nz - 1.001);
    const i = fx | 0, j = fz | 0, u = fx - i, v = fz - j, k = j * m.nx + i, b = h[k + 1], c = h[k + m.nx];
    return u + v <= 1 ? h[k] + u * (b - h[k]) + v * (c - h[k]) : h[k + m.nx + 1] + (1 - u) * (c - h[k + m.nx + 1]) + (1 - v) * (b - h[k + m.nx + 1]);
  }

  // 0 = open ground, 1 = road, 2 = pavement
  kind(x, z) {
    const s = this.surf, i = ((x - this.bounds[0]) / 0.8) | 0, j = ((z - this.bounds[1]) / 0.8) | 0;
    if (i < 0 || j < 0 || i >= s.width || j >= s.height) return 0;
    const k = j * s.width + i; return s.data[k >> 2] >> (k & 3) * 2 & 3;
  }

  addDeck(d) {
    for (let i = 1; i < d.pts.length; i++) {
      const a = d.pts[i - 1], b = d.pts[i], r = d.w / 2, s = { a, b, r };
      for (let x = Math.floor((Math.min(a[0], b[0]) - r) / 16); x <= Math.floor((Math.max(a[0], b[0]) + r) / 16); x++)
        for (let z = Math.floor((Math.min(a[2], b[2]) - r) / 16); z <= Math.floor((Math.max(a[2], b[2]) + r) / 16); z++) { const k = x * 4096 + z; if (!this.decks.has(k)) this.decks.set(k, []); this.decks.get(k).push(s); }
    }
  }

  deck(x, z) {
    const l = this.decks.get(Math.floor(x / 16) * 4096 + Math.floor(z / 16)); let best = -1e9;
    if (l) for (const { a, b, r } of l) {
      const dx = b[0] - a[0], dz = b[2] - a[2], L = dx * dx + dz * dz || 1, t = ((x - a[0]) * dx + (z - a[2]) * dz) / L;
      if (t < -0.02 || t > 1.02) continue;
      if ((a[0] + dx * t - x) ** 2 + (a[2] + dz * t - z) ** 2 < r * r) best = Math.max(best, a[1] + (b[1] - a[1]) * t);
    }
    return best;
  }

  // what a wheel or a foot stands on
  top(x, z) {
    const t = this.at(x, z), k = this.kind(x, z), d = this.deck(x, z), y = t + (k === 2 ? 0.15 : k === 1 ? 0.02 : 0.0);
    return d > y - 1.5 ? Math.max(d, y) : y;
  }

  normal(x, z, out) { const e = 2.5, a = this.at(x - e, z), b = this.at(x + e, z), c = this.at(x, z - e), d = this.at(x, z + e); out[0] = a - b; out[1] = 2 * e; out[2] = c - d; const l = Math.hypot(...out); out[0] /= l; out[1] /= l; out[2] /= l; return out; }
}

export async function loadCity() {
  const J = (n) => track(gunzip(`data/${n}`));
  const [c, t, g, r, cov, surf, light] = await Promise.all([J('city.bin'), J('terrain.bin'), J('ground.bin'), J('roofs.bin'), J('covered.bin'), J('surf.bin'), track(imageData('data/light.webp'))]);
  const city = JSON.parse(new TextDecoder().decode(c)), m = city.terrain, q = new Int16Array(t), h = new Float32Array(q.length);
  for (let i = 0; i < q.length; i++) h[i] = m.min + q[i] / 100;
  const sh = new DataView(surf); city.ground = new Ground(m, h, { width: sh.getUint32(0, true), height: sh.getUint32(4, true), data: new Uint8Array(surf, 8) }, city.bounds); city.streets = unpack(g).chunks; city.roofs = unpack(r).chunks[0]; city.covered = new Uint8Array(cov); city.light = light;
  return city;
}
