// Loads the prepared map (public/data, made by tools/build.py) and gives fast terrain height lookups.

export class Ground {
  constructor(meta, heights) {
    this.m = meta;
    this.h = heights;
  }

  at(x, z) {
    const m = this.m;
    let fx = (x - m.x0) / m.step, fz = (z - m.z0) / m.step;
    fx = Math.min(Math.max(fx, 0), m.nx - 1.001);
    fz = Math.min(Math.max(fz, 0), m.nz - 1.001);
    const ix = fx | 0, iz = fz | 0, tx = fx - ix, tz = fz - iz;
    const h = this.h, i = iz * m.nx + ix;
    const a = h[i] * (1 - tx) + h[i + 1] * tx;
    const b = h[i + m.nx] * (1 - tx) + h[i + m.nx + 1] * tx;
    return a * (1 - tz) + b * tz;
  }
}

async function fetchWithProgress(url, onBytes) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  if (!res.body) return res.arrayBuffer();
  const reader = res.body.getReader();
  const chunks = [];
  let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    got += value.length;
    onBytes(got);
  }
  const out = new Uint8Array(got);
  let o = 0;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out.buffer;
}

export async function loadCity(onProgress) {
  let a = 0, b = 0;
  const report = () => onProgress(Math.min(1, (a + b) / 5.6e6));
  const [cityBuf, terBuf] = await Promise.all([
    fetchWithProgress('data/city.json', (n) => { a = n; report(); }),
    fetchWithProgress('data/terrain.bin', (n) => { b = n; report(); }),
  ]);
  const city = JSON.parse(new TextDecoder().decode(cityBuf));
  const t = city.terrain;
  const q = new Int16Array(terBuf);
  const heights = new Float32Array(q.length);
  for (let i = 0; i < q.length; i++) heights[i] = t.min + q[i] / 100;
  city.ground = new Ground(t, heights);
  return city;
}
