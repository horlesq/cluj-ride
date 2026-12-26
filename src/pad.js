// Gamepad (standard layout): left stick steers, right stick looks around, RT and LT are gas and brake with all their travel, A sprints, X hops, LB wheelie, RB next vehicle,
// Y camera, B bell, up courier job, Back map, Start menu. Also read while the game stands, or Start could open the menu and never close it.
const dead = (v) => (v > .06 ? Math.min(1, (v - .06) / .9) : 0);
export class Pad {
  /** acts: { menu, map } always, { cam, ring, job, next } only while riding, look(x, y) for the right stick */
  constructor(acts, fine) { this.a = acts; this.fine = fine; this.was = {}; this.p = null; }
  read(inp) {
    const l = navigator.getGamepads?.() || []; let p = null; for (const g of l) if (g?.connected && (!p || p.mapping !== 'standard' && g.mapping === 'standard')) p = g; this.p = p; if (!p) return; const b = (i) => p.buttons[i]?.value || 0, a = this.a, tap = (i, f) => { const v = b(i) > .5; if (v && !this.was[i]) f?.(); this.was[i] = v; };
    if (inp) { const x = this.fine(p.axes[0] || 0, .12); if (x < 0) inp.left = -x; if (x > 0) inp.right = x; inp.pedal = Math.max(inp.pedal, dead(b(7))); inp.brake = Math.max(inp.brake, dead(b(6))); for (const [k, i] of [['sprint', 0], ['hop', 2], ['wheelie', 4]]) if (b(i) > .5) inp[k] = 1; if (p.mapping === 'standard' && Math.hypot(p.axes[2], p.axes[3]) > .2) a.look(p.axes[2], p.axes[3]); }
    for (const [i, k] of [[3, 'cam'], [1, 'ring'], [12, 'job'], [5, 'next']]) tap(i, inp && a[k]); tap(9, a.menu); tap(8, a.map);
  }
  /** a short shake of the gamepad or the phone, k from 0 to 1 */
  buzz(k) { const ms = 60 + k * 160; try { if (this.p) this.p.vibrationActuator?.playEffect?.('dual-rumble', { duration: ms, strongMagnitude: Math.min(1, k), weakMagnitude: Math.min(1, k * .6) })?.catch?.(() => {}); else if (matchMedia('(pointer: coarse)').matches) navigator.vibrate?.(ms * .5); } catch { /* not allowed */ } }
}
