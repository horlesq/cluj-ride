// Wheelies and jumps: the metres count up while the front wheel is in the air, and the best of every vehicle is kept.
const el = () => document.getElementById('toast');
export class Stunts {
  constructor(hud, sound, store) { Object.assign(this, { hud, sound, store }); this.m = 0; this.beat = false; }
  best(k, m) { const was = +this.store(k) || 0; if (m > was) this.store(k, m); return was; }
  /** e: what happened in this step of the ride */
  step(e, b) {
    if (e.wheelie > 5) { const m = Math.round(e.wheelie), was = this.best(`wheelie-${b.ride}`, m); if (m > was && was && !this.beat) this.sound.good(); this.m = 0; this.beat = false; this.hud.toast(e.loop ? `Over the back after ${m} m` : `Wheelie: ${m} m`, m > was && was ? `New record, ${was} m before` : was > m ? `Your best is ${was} m` : 'Your first record', 2.6); }
    if (e.airTime > .9 && !e.crash) { const m = Math.round(e.airTime * Math.abs(b.v)), was = this.best(`jump-${b.ride}`, m); this.hud.toast(`Jump: ${m} m`, `${e.airTime.toFixed(1)} s in the air${m > was && was ? `, new record` : was > m ? `, your best is ${was} m` : ''}`, 1.8); }
  }
  /** the counter during a wheelie; other messages go first */
  live(b) {
    if (!(b.wl > 0) || b.crash > 0) { this.m = 0; this.beat = false; return; } const m = Math.floor(b.wl / 10) * 10, t = el(); if (m === this.m || t.classList.contains('on') && !/^Wheelie/.test(t.children[0].textContent)) return; this.m = m;
    const was = +this.store(`wheelie-${b.ride}`) || 0, up = was && b.wl > was; if (up && !this.beat) { this.beat = true; this.sound.good(); } this.hud.toast(`Wheelie: ${m} m`, up ? 'New record' : was ? `Your best is ${was} m` : '', 2.6);
  }
}
