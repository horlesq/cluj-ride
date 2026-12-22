// A growing typed array: like a normal array with push(), at a fraction of the memory (phones have little).
const N = 6144; // values per piece
export class Buf {
  constructor(T) { this.T = T; this.full = []; this.a = new T(N); this.k = 0; this.length = 0; }
  push(...v) { for (let i = 0; i < v.length; i++) { if (this.k === N) { this.full.push(this.a); this.a = new this.T(N); this.k = 0; } this.a[this.k++] = v[i]; } this.length += v.length; }
  done() { const r = new this.T(this.length); let o = 0; for (const c of this.full) { r.set(c, o); o += N; } r.set(this.a.subarray(0, this.k), o); this.full = this.a = null; return r; }
}
// Geometry that never changes: forget the copy in main memory once the graphics card has it.
const drop = function () { this.array = null; };
export function still(g) { g.computeBoundingSphere(); for (const a of Object.values(g.attributes)) a.onUpload(drop); if (g.index) g.index.onUpload(drop); return g; }
