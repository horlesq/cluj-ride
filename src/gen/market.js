// The Christmas market on Piata Unirii: two rows of huts, a big tree and a wheel, on the empty part of the square. Placed by hand, not surveyed.
// Runs in the tile worker (for its lamps and walls) and on the main thread (src/market.js) for the wheel, the garlands and the visitors.
import { hash } from './buildings.js';
export const KEY = '0_0', C = [40, 60], A = [.919, -.394], YAW = .405; // middle, direction of the lane, its angle
export const at = (u, v) => [C[0] + A[0] * u - A[1] * v, C[1] + A[1] * u + A[0] * v];
export const ROW = [-24, -19.6, -15.2, -8.4, -4, .4, 7.2, 11.6], TREE = at(-35, 0), WHEEL = at(27, -2.5), LANES = [[at(-29, -2.2), at(17, -2.2)], [at(-29, 2.2), at(17, 2.2)], [at(-29, -2.2), at(-29, 2.2)], [at(17, -2.2), at(17, 2.2)], [at(-12, -12), at(-12, 12)], [at(4, -12), at(4, 12)]];
/** lights for the ground of the tiles next door: [x, z, kind] */
export const LIGHTS = [[...TREE, 'xtree'], ...[-1, 1].flatMap((s) => ROW.map((u) => [...at(u, 4.2 * s), 'hut'])), [...WHEEL, 'wheel_stand']];
const ROOF = [[.42, .1, .08], [.1, .24, .14], [.5, .36, .2], [.16, .2, .32], [.45, .12, .1]];
export function market(t, G) {
  if (`${t.key}`.replace(',', '_') !== KEY) return []; const box = [], add = (n, x, z, yaw, c, hx, hz, hy, k = 0) => { let y = 1e9; for (const [i, j] of [[-1, -1], [1, -1], [1, 1], [-1, 1], [0, 0]]) y = Math.min(y, G.top(x + i * hx * .8, z + j * hz * .8)); (t.items[n] ??= [8, []])[1].push(x, y, z, yaw, 1, ...c); box.push(x, y, z, yaw, hx, hy, hz); return k; };
  for (const s of [-1, 1]) ROW.forEach((u, i) => { const [x, z] = at(u, 5.6 * s); add('hut', x, z, YAW + (s > 0 ? Math.PI : 0), ROOF[hash(i * 7.3 + s) * ROOF.length | 0], 1.6, 1.3, 1.6); });
  add('xtree', ...TREE, .3, [1, 1, 1], 1.75, 1.75, 2); add('wheel_stand', ...WHEEL, YAW, [1, 1, 1], 5.25, 2.6, 2); return box;
}
