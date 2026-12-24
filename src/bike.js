import * as THREE from 'three';
import { MAT, geometries } from './models.js';
import { city as lit } from './shading.js';

// The player: bike and rider. Riding model: you lean to turn, as on a real bike (turn rate = g * tan(lean) / speed), with direct
// steering at walking pace; pedalling is power (watts) against air, rolling resistance and hills; the surface changes grip and drag.
const G = 9.81, WB = 1.08, R = .342, MASS = 88, TURN = 1.22; // TURN: how much tighter than a real bike it bends at the same lean
const B = { HT: [0, .865, .335], BB: [0, .285, -.10], seat: [0, .955, -.335], axis: [0, .956, -.294] }; // from tools/blender/bike.py, in game axes (+Z = forward, +X = left)
const V = (a) => new THREE.Vector3(...a), clamp = THREE.MathUtils.clamp, Y = new THREE.Vector3(0, 1, 0);

export class Bike {
  constructor(scene, gltf, rider, ground) {
    this.g = ground; this.lift = () => 0; const geo = geometries(gltf), pivot = { frame: [0, 0, 0], steer: B.HT, wheel_f: [0, R, WB / 2], wheel_r: [0, R, -WB / 2], crank: B.BB, pedal_l: [.132, B.BB[1] - .17, B.BB[2]], pedal_r: [-.132, B.BB[1] + .17, B.BB[2]], helmet: [0, 0, 0] };
    this.root = new THREE.Group(); this.lean = new THREE.Group(); this.root.add(this.lean); scene.add(this.root); this.o = {};
    for (const k in geo) { const p = pivot[k]; if (!geo[k].userData.moved) { geo[k].translate(-p[0], -p[1], -p[2]); geo[k].userData.moved = 1; } const m = this.o[k] = new THREE.Mesh(geo[k], MAT.solid); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; m.position.set(...p); }
    const { frame, steer, wheel_f, wheel_r, crank, pedal_l, pedal_r, helmet } = this.o; this.lean.add(frame, steer, wheel_r, crank); wheel_f.position.sub(steer.position); steer.add(wheel_f); for (const p of [pedal_l, pedal_r]) { p.position.sub(crank.position); crank.add(p); } this.axis = V(B.axis).normalize();
    this.rider = new Rider(rider, this, helmet); this.pos = new THREE.Vector3(); this.reset(0);
    this.parcel = null;
  }
  reset(h) { Object.assign(this, { h, v: 0, y: 0, vy: 0, phi: 0, steerA: 0, pitch: 0, crankA: 0, wheelA: 0, air: false, crash: 0, stamina: 1, power: 0, bump: 0, skid: 0, surf: 1, slope: 0, grade: 0, wob: 0, u: 0, t: 0, hold: 0, lock: false, dive: 0, slide: 0, nextSkid: 0, nextScrape: 0, load: 0, sy: 0, sv: 0, kx: 0, kz: 0, spin: 0, vg: 0, nextRail: 0, nextNear: 0, bumps: [], turn: 0, lat: 0 }); }
  get fx() { return Math.sin(this.h); } get fz() { return Math.cos(this.h); }
  get speed() { return this.v; }

  // i: {pedal, brake, left, right, sprint, hop}, 0..1. Returns events for sound and score.
  // The bike has a speed along its nose (v) and one sideways (u). Turning swings the nose; the tyres then have to pull the movement around, and
  // they can only do so up to the grip of the ground. Too fast on grass, or with a locked rear wheel, and it slides.
  step(dt, i, phys, city) {
    const ev = {}, g = this.g, p = this.pos; let v = this.v, u = this.u; this.t += dt;
    if (this.crash > 0) { this.crash -= dt; const k = Math.exp(-dt * 2.6); this.kx *= k; this.kz *= k; this.v = Math.hypot(this.kx, this.kz) * .3; this.u = 0; this.phi += (this.crashSide * 1.36 - this.phi) * Math.min(1, dt * 7); this.h += this.spin * dt; this.spin *= k; const m = phys.move(p, this.kx * dt, this.kz * dt, this.y); p.x += m.x; p.z += m.z; if (m.hit) { this.kx *= .5; this.kz *= .5; } const gy = g.top(p.x, p.z); if (this.y > gy + .02) { this.vy -= G * dt; this.y = Math.max(gy, this.y + this.vy * dt); } else { this.y = gy; this.vy = 0; } this.air = false; if (this.crash <= 0) { ev.recover = true; this.phi = 0; this.v = 0; } p.y = this.y; return ev; }
    const kind = g.kind(p.x, p.z); this.surf = g.deck(p.x, p.z) > this.y - .5 ? 1 : kind; const soft = this.surf === 0, cobble = this.cobble = !soft && !!(city.cobble && city.cobble(p.x, p.z)), mu = soft ? .7 : cobble ? .94 : 1.12, s = Math.abs(v);
    // ---- forward motion: legs push twice per turn of the crank, against hills, rolling and air
    const sprint = i.sprint && i.pedal && this.stamina > .02 && !this.tired; if (this.stamina < .02) this.tired = true; if (this.stamina > .3) this.tired = false; this.stamina = clamp(this.stamina + dt * (sprint ? -.1 : i.pedal ? (this.grade > .05 && !this.electric ? -.12 * (this.grade - .03) : .06) : .11), 0, 1);
    const beat = 1 + .26 * Math.cos(2 * this.crankA) * clamp(1 - s / 14, .25, 1), ease = 1 - .6 * clamp((Math.abs(this.phi) - .34) / .3, 0, 1) * clamp((s - 5) / 2, 0, 1), W = i.pedal * ease * ((sprint ? 1050 : 450) * beat + (this.electric ? 420 * clamp((8.3 - v) / 1.2, 0, 1) : 0)), slope = this.grade; let a = 0;
    if (!this.air) { if (i.pedal) a += v < 0 ? 4 : Math.min((sprint ? 4.8 : 3.5) * beat, W / (MASS * Math.max(v, 1.3))); a -= G * Math.sin(Math.atan(slope)) * .9; a -= Math.sign(v) * (soft ? .34 + s * .03 : cobble ? .14 : .055); }
    a -= Math.sign(v) * (.0042 * v * v + .9 * clamp((Math.abs(this.phi) - .3) / .4, 0, 1) * clamp((s - 6) / 4, 0, 1)); this.power += ((i.pedal && !this.air ? W : 0) - this.power) * Math.min(1, dt * 6);
    // ---- steering: a tap on a key is a small correction, held down it goes to full in a seventh of a second, let go it is over at once
    const raw = clamp(i.left - i.right, -1, 1), from = Math.sign(raw) === Math.sign(this.turn) ? Math.abs(this.turn) : 0; this.turn = Math.sign(raw) * Math.min(Math.abs(raw), Math.max(from, Math.abs(raw) * .4) + dt * 4.2); const turnIn = this.turn;
    // ---- brakes: in a bend they leave the tyres enough grip to keep turning. Only on purpose, with sprint held as well, the rear wheel locks and steps out
    const lock = i.brake > .85 && i.sprint > .5 && s > 3.2 && (Math.abs(turnIn) > .35 || this.lock && Math.abs(u) > .3) && !this.air; this.lock = lock; let used = 0;
    if (i.brake && !this.air) { if (v > .25) { const b = Math.min(7.4, lock ? mu * G * .5 : Math.max(mu * G * .34, Math.sqrt(Math.max(0, mu * mu * G * G * .85 - this.lat * this.lat)))) * i.brake * Math.min(1, .35 + this.hold * 3); a -= b; used = b / G; } else a -= v > -1.4 ? 1.6 : 0; this.hold = Math.min(1, this.hold + dt); } else this.hold = 0;
    this.skid = lock ? 1 : i.brake > .9 && s > 6 ? .4 : 0; this.dive += ((!this.air ? clamp(-a / 7, -.25, 1) : 0) - this.dive) * Math.min(1, dt * 9);
    const nv = v + a * dt; v = !i.pedal && !i.brake && Math.abs(nv) < .12 && Math.abs(slope) < .03 ? 0 : i.brake && v > .25 && nv < .25 ? .1 : clamp(nv, -1.5, 21);
    // ---- lean and steer: a real bike leans first and turns after
    const maxLean = Math.min(soft ? .46 : .7, Math.atan(mu * .92 / TURN)), want = turnIn * maxLean * clamp((s - 1.2) / 4.5, 0, 1) * (s > 10 ? 1 - Math.min(.3, (s - 10) * .03) : 1), up = want * this.phi < 0 || Math.abs(want) < Math.abs(this.phi); if (!this.air) this.phi += clamp((want - this.phi) * (up ? 11 : 8), -3.6, 3.6) * dt; else this.phi += (turnIn ? turnIn * .5 : -this.phi * 1.5) * dt;
    const slow = clamp(1 - (s - 2) / 2.5, 0, 1), wSlow = v * Math.tan(turnIn * .62) / WB, wLean = TURN * G * Math.tan(this.phi + (this.air ? 0 : (want - this.phi) * .35)) / Math.max(s, 2.6); let w = wSlow * slow + wLean * (1 - slow); if (lock) w += Math.sign(turnIn || u) * 1.15 * clamp(s / 8, .3, 1); w = clamp(w, -2.6, 2.6); if (this.air) w *= .35; this.lat = w * s; const th = w * dt; this.h += th;
    { const c = Math.cos(th), n = Math.sin(th), v1 = v * c + u * n; u = this.air ? u * c - v * n * .4 : u * c - v * n; v = v1; }
    const hold = Math.sqrt(Math.max(.05, mu * mu - used * used)) * (lock ? .42 : 1) * G * dt; if (!this.air) u -= clamp(u, -hold, hold); const slide = Math.abs(u); if (slide > .55 && !this.air) { if (this.t > this.nextSkid) { ev.skid = clamp(slide / 4, .25, 1); this.nextSkid = this.t + .42; } v -= Math.sign(v) * Math.min(Math.abs(v), slide * .5 * dt); } this.slide = this.air ? 0 : slide; if (slide > 5.4 && !this.air) { this.fall(3.4, { x: Math.cos(this.h) * -Math.sign(u), z: -Math.sin(this.h) * -Math.sign(u) }); ev.crash = 3.4; return ev; }
    this.v = v; this.u = u; const steer = s > .4 ? Math.atan(w * WB / Math.max(s, .8)) - clamp(u / Math.max(s, 3), -.5, .5) : turnIn * .55; this.steerA += (clamp(steer, -.75, .75) - this.steerA) * Math.min(1, dt * 11);
    // ---- speed bumps
    if (city.bumps && !this.air) { if (this.t > this.nextNear) { this.nextNear = this.t + .4; this.bumps = city.bumps.filter((q) => Math.abs(q[0] - p.x) < 16 && Math.abs(q[1] - p.z) < 16).map((q) => [...q, null]); } for (const q of this.bumps) { const ax = Math.cos(q[2]), az = Math.sin(q[2]), f = (p.x - q[0]) * ax + (p.z - q[1]) * az, o = Math.abs(-(p.x - q[0]) * az + (p.z - q[1]) * ax); if (q[4] !== null && Math.sign(q[4]) !== Math.sign(f) && o < q[3] / 2 && s > .8) { this.sv -= Math.min(1.7, s * .2); this.bump = Math.min(1, s / 9); ev.kerb = Math.min(.12, .03 + s * .009); if (s > 6.5) { this.air = true; this.airT = 0; this.vy = Math.min(2.4, s * .17); } } q[4] = f; } }
    // ---- tram rails: crossed at an angle they only click; almost along them, the front wheel drops into the groove
    if (city.rail && !this.air && s > 1.5 && this.t > this.nextRail) { const q = city.rail(p.x + this.fx * WB / 2, p.z + this.fz * WB / 2); if (q && q[0] < .045) { const c = this.fz * q[1] - this.fx * q[2], along = Math.sign(this.fx * q[1] + this.fz * q[2]) || 1, ang = Math.abs(Math.asin(clamp(c, -1, 1))); ev.rail = 1; this.nextRail = this.t + .22; if (ang < .3 && ang > .015) { const k = 1 - ang / .3; ev.caught = k; this.h += clamp(Math.atan2(Math.sin(Math.atan2(q[1] * along, q[2] * along) - this.h), Math.cos(Math.atan2(q[1] * along, q[2] * along) - this.h)), -.07, .07) * k; this.phi += (this.phi || c) > 0 ? .18 * k : -.18 * k; this.nextRail = this.t + .7; if (ang < .1 && s > 8.5 && Math.abs(turnIn) > .5) { this.fall(3.2, { x: Math.cos(this.h) * Math.sign(this.phi) * -1, z: Math.sin(this.h) * Math.sign(this.phi) }); ev.crash = 3.2; ev.caught = 1; return ev; } } } }
    // ---- move, hit things
    const sx = Math.cos(this.h), sz = -Math.sin(this.h), dx = (this.fx * v + sx * u) * dt, dz = (this.fz * v + sz * u) * dt, m = phys.move(p, dx, dz, this.y); p.x += m.x; p.z += m.z;
    if (m.hit && s > .5) { const into = -(this.fx * m.hit.x + this.fz * m.hit.z) * Math.sign(v) * s; if (into > 6.2) { this.fall(into, m.hit); ev.crash = into; return ev; } if (into > .8) { ev.bonk = into; this.v *= Math.max(0, 1 - into / s * .8); this.u *= .5; const t = Math.atan2(m.x, m.z), d = Math.atan2(Math.sin(t - this.h), Math.cos(t - this.h)); if (Math.abs(d) < 1.5 && Math.hypot(m.x, m.z) > 1e-4) this.h += d * Math.min(1, dt * 9); } else if (s > 2 && this.t > this.nextScrape) { ev.scrape = 1; this.nextScrape = this.t + .09; } }
    // ---- wheels on the ground: each finds its own height, frame and knees swing after on a spring
    const yf = g.top(p.x + this.fx * WB / 2, p.z + this.fz * WB / 2), yr = g.top(p.x - this.fx * WB / 2, p.z - this.fz * WB / 2), gy = Math.max((yf + yr) / 2, Math.min(yf, yr)), target = Math.atan2(yf - yr, WB);
    if (this.air) { this.vy -= G * dt; this.y += this.vy * dt; this.airT += dt; if (this.y <= gy) { const down = -this.vy + Math.max(0, this.slope * v) * .3; ev.land = down; ev.airTime = this.airT; this.air = false; this.y = gy; this.vy = 0; this.vg = this.slope * v; this.sv -= Math.min(2.6, down * .42); this.bump = Math.min(1, down / 6); if (down > 7.2 || Math.abs(this.phi) > .85) { this.fall(3, { x: -this.fx, z: -this.fz }); ev.crash = 3; return ev; } this.v *= 1 - Math.min(.14, down * .02); } }
    else {
      const drop = gy < this.y + this.vg * dt - .5 * G * dt * dt - .018 && gy < this.y - .03; if (i.hop && s > 1.2) this.load = Math.min(1, this.load + dt * 3.2);
      if (!i.hop && this.load > 0) { this.air = true; this.airT = 0; this.vy = 2.35 + this.load * 1.5 + Math.max(0, this.slope * v * .5); this.load = 0; ev.hop = true; }
      else if (drop && s > .8) { this.air = true; this.airT = 0; this.vy = clamp(this.vg, -2.5, 4); this.load = 0; }
      else { const step = gy - this.y; if (step > .05) { ev.kerb = step; this.sv -= Math.min(1.6, step * 5 * Math.min(1, s / 5)); this.bump = Math.max(this.bump, Math.min(1, step * 4 * Math.min(1, s / 6))); if (s > 3) { this.v *= 1 - Math.min(.22, step * 1.1); if (step > .1 && s > 6) this.phi += (Math.random() - .5) * step * 1.2; } } const y0 = this.y; this.y += step * Math.min(1, dt * (step < 0 ? 60 : 32)); this.vg += (clamp((this.y - y0) / dt, -3, 4) - this.vg) * .22; }
    }
    const rough = !this.air && s > 1 ? (cobble ? .16 : soft ? .2 : .025) * Math.min(1, s / 6) : 0; if (rough) this.sv += (Math.sin(this.wheelA * (cobble ? 5.3 : 2.1)) + Math.sin(this.wheelA * (cobble ? 8.9 : 3.7) + 1)) * rough * dt * 26; this.sv += (-210 * this.sy - 15 * this.sv - (this.load ? 9 * this.load : 0)) * dt; this.sy = clamp(this.sy + this.sv * dt, -.085, .05);
    const ahead = g.top(p.x + this.fx * 1.6, p.z + this.fz * 1.6), back = g.top(p.x - this.fx * 1.6, p.z - this.fz * 1.6); this.slope += (clamp((ahead - back) / 3.2, -.35, .35) - this.slope) * Math.min(1, dt * 7); this.grade = this.slope - (this.lift(p.x + this.fx * 12, p.z + this.fz * 12) - this.lift(p.x - this.fx * 12, p.z - this.fz * 12)) / 24; this.pitch += ((this.air ? .06 + this.vy * .035 : target) - this.pitch) * Math.min(1, dt * (this.air ? 4 : 16)); this.bump *= Math.exp(-dt * 7);
    p.y = this.y; const gear = v < 3 ? 1.9 : v < 6 ? 2.7 : v < 9.5 ? 3.6 : v < 12 ? 4.6 : 5.4; if (i.pedal && !this.air && !i.brake && (Math.abs(this.phi) < .5 || s < 5)) this.crankA += Math.max(v, .8) / (R * gear) * dt; else { const lv = Math.round(this.crankA / Math.PI - .5) * Math.PI + Math.PI / 2; this.crankA += (lv - this.crankA) * Math.min(1, dt * 3); } this.wheelA += v / R * dt; this.sprinting = sprint; this.i = i; this.wob = this.sy * .22;
    return ev;
  }
  /** n: direction away from what was hit */
  fall(into, n) { const vx = this.fx * this.v + Math.cos(this.h) * this.u, vz = this.fz * this.v - Math.sin(this.h) * this.u, d = vx * n.x + vz * n.z; this.crash = 1.35 + Math.min(.9, into * .07); this.crashSide = Math.sin(this.h) * n.z - Math.cos(this.h) * n.x > 0 ? 1 : -1; const b = d < 0 ? 1.35 : 0; this.kx = (vx - n.x * d * b) * .55; this.kz = (vz - n.z * d * b) * .55; this.spin = this.crashSide * Math.min(2.6, into * .28); this.vy = 0; this.load = 0; }

  sync(dt, t) {
    this.root.position.set(this.pos.x, this.y + this.wob, this.pos.z); this.root.rotation.y = this.h; const s = Math.abs(this.v), rock = this.sprinting && !this.air ? Math.sin(this.crankA) * .075 : this.i?.pedal ? Math.sin(this.crankA) * .012 : 0;
    this.lean.rotation.set(-this.pitch + this.dive * .035, 0, -(this.phi) + rock, 'YXZ'); this.o.steer.quaternion.setFromAxisAngle(this.axis, this.steerA - rock * .6); this.o.wheel_f.rotation.x = this.o.wheel_r.rotation.x = this.wheelA; this.o.crank.rotation.x = this.crankA; this.o.pedal_l.rotation.x = this.o.pedal_r.rotation.x = -this.crankA;
    this.root.updateMatrixWorld(true); this.rider.pose(dt, t, s, rock);
  }
}

/** Black rubber on the ground where a wheel slides: one ribbon of quads, the oldest are overwritten. */
export class Marks {
  constructor(scene, ground, n = 220) {
    this.g = ground; this.n = n; this.k = 0; this.last = null; const g = new THREE.BufferGeometry(), ix = []; for (let i = 0; i < n; i++) ix.push(i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 1, i * 4 + 3, i * 4 + 2); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 12), 3).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 16), 4).setUsage(THREE.DynamicDrawUsage)); g.setIndex(ix);
    this.m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, side: THREE.DoubleSide })); this.m.frustumCulled = false; this.m.renderOrder = 5; scene.add(this.m);
  }
  update(b) {
    const on = !b.air && !b.crash && (b.lock || b.slide > .55) && Math.abs(b.v) > 1; if (!on) { this.last = null; return; } const x = b.pos.x - b.fx * WB / 2, z = b.pos.z - b.fz * WB / 2, l = this.last; if (!l) { this.last = [x, z]; return; } const dx = x - l[0], dz = z - l[1], L = Math.hypot(dx, dz); if (L < .16) return; if (L > 2) { this.last = [x, z]; return; }
    const w = .022, nx = -dz / L * w, nz = dx / L * w, P = this.m.geometry.attributes.position, C = this.m.geometry.attributes.color, o = this.k * 4, soft = b.surf === 0, c = soft ? [.12, .08, .04] : [.01, .01, .012], a = Math.min(.62, .2 + b.slide * .14 + (b.lock ? .15 : 0)); [[l[0] + nx, l[1] + nz], [l[0] - nx, l[1] - nz], [x + nx, z + nz], [x - nx, z - nz]].forEach(([X, Z], i) => { P.setXYZ(o + i, X, this.g.top(X, Z) + .012, Z); C.setXYZW(o + i, ...c, a); }); P.needsUpdate = C.needsUpdate = true; this.k = (this.k + 1) % this.n; this.last = [x, z];
  }
}

const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3(), E = new THREE.Euler();
class Rider {
  constructor(gltf, bike, helmet) {
    this.bike = bike; this.root = new THREE.Group(); this.root.add(gltf.scene); bike.lean.add(this.root); this.b = {}; gltf.scene.traverse((o) => { if (o.isBone) this.b[o.name] = o; if (o.isSkinnedMesh) this.mesh = o; });
    const m = this.mesh, map = m.material.map; m.material = lit(new THREE.MeshStandardMaterial({ map, roughness: .8, alphaTest: .4, side: THREE.DoubleSide }), { key: 'rider', begin: '#include <begin_vertex>' }); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; m.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map, alphaTest: .4 });
    this.rest = new Map(Object.values(this.b).map((o) => [o, { q: o.quaternion.clone(), p: o.position.clone() }])); this.root.updateMatrixWorld(true);
    const at = (n) => this.root.worldToLocal(this.b[n].getWorldPosition(new THREE.Vector3())); this.hip0 = at('Hips'); this.len = {}; for (const S of ['Left', 'Right']) { const d = (a, b) => at(S + a).distanceTo(at(S + b)); this.len[S] = { th: d('UpLeg', 'Leg'), sh: d('Leg', 'Foot'), ua: d('Arm', 'ForeArm'), fa: d('ForeArm', 'Hand') }; }
    helmet.position.set(0, 0, 0); this.helmet = helmet; bike.lean.add(helmet); this.headTop = at('Head'); this.look = 0; this.crouch = 0;
  }
  turn(n, x, y = 0, z = 0) { const b = this.b[n]; b.parent.getWorldQuaternion(q1); this.root.getWorldQuaternion(q2); q1.invert().multiply(q2); q2.setFromEuler(E.set(x, y, z)); q2.premultiply(q1).multiply(q1.invert()); b.quaternion.premultiply(q2); b.updateWorldMatrix(false, true); } // rotation about the rider's own axes
  aim(bone, child, target) { const b = this.b[bone]; b.getWorldPosition(v1); this.b[child].getWorldPosition(v2).sub(v1).normalize(); v3.copy(target).sub(v1).normalize(); q1.setFromUnitVectors(v2, v3); b.getWorldQuaternion(q2).premultiply(q1); b.parent.getWorldQuaternion(q1); b.quaternion.copy(q1.invert().multiply(q2)); b.updateWorldMatrix(false, true); }
  limb(S, up, lo, end, l1, l2, target, pole) { // two-bone IK in world space
    const a = this.b[S + up].getWorldPosition(new THREE.Vector3()), d = new THREE.Vector3().subVectors(target, a), L = Math.min(d.length(), (l1 + l2) * .995); d.normalize(); const x = (l1 * l1 - l2 * l2 + L * L) / (2 * L), h = Math.sqrt(Math.max(0, l1 * l1 - x * x)), s = new THREE.Vector3().copy(pole).addScaledVector(d, -pole.dot(d)).normalize(), k = a.clone().addScaledVector(d, x).addScaledVector(s, h); this.aim(S + up, S + lo, k); this.aim(S + lo, S + end, a.addScaledVector(d, L));
  }
  pose(dt, t, s, rock) {
    const { bike } = this, L = bike.lean, LQ = L.getWorldQuaternion(new THREE.Quaternion()), dir = (x, y, z) => new THREE.Vector3(x, y, z).applyQuaternion(LQ); for (const [o, r] of this.rest) { o.quaternion.copy(r.q); o.position.copy(r.p); }
    this.crouch += ((bike.sprinting ? 1 : bike.air ? .8 : 0) - this.crouch) * Math.min(1, dt * 5); const c = this.crouch, bob = Math.sin(bike.crankA * 2) * .006 * (bike.i?.pedal || 0); this.look += (clamp(bike.steerA * 1.1 + bike.phi * .5, -.7, .7) - this.look) * Math.min(1, dt * 6);
    this.root.position.set(-rock * .5, B.seat[1] + .035 + c * .075 + bob - this.hip0.y - bike.bump * .02 + bike.sy * .95 - bike.load * .06, B.seat[2] + c * .13 - this.hip0.z); this.root.updateMatrixWorld(true);
    this.turn('Hips', .3 + c * .22 + bike.load * .22 - Math.max(0, bike.dive) * .05, 0, -rock * .8); this.turn('LowerBack', .1 + c * .06); this.turn('Spine', .1 + c * .05); this.turn('Spine1', .06, this.look * .12, 0); this.turn('Neck', -.18 - c * .12, this.look * .3, 0); this.turn('Head', -.2 - c * .1, this.look * .5, -bike.phi * .35);
    for (const [S, x, ped] of [['Left', 1, bike.o.pedal_l], ['Right', -1, bike.o.pedal_r]]) {
      const l = this.len[S], foot = ped.getWorldPosition(new THREE.Vector3()).add(dir(-.028 * x, .098, -.085)), grip = bike.o.steer.localToWorld(new THREE.Vector3(.283 * x, .185, -.075)); this.limb(S, 'UpLeg', 'Leg', 'Foot', l.th, l.sh, foot, dir(.12 * x, .35, 1)); this.aim(S + 'Foot', S + 'ToeBase', this.b[S + 'Foot'].getWorldPosition(new THREE.Vector3()).add(dir(.06 * x, -.42 - Math.sin(bike.crankA) * x * .08, 1)));
      this.limb(S, 'Arm', 'ForeArm', 'Hand', l.ua, l.fa, grip, dir(.8 * x, -.75, -.35)); this.aim(S + 'Hand', S + 'FingerBase', this.b[S + 'Hand'].getWorldPosition(new THREE.Vector3()).add(dir(-.12 * x, -.32, 1))); this.turn(S + 'HandFinger1', 1.25); this.turn(S[0] + 'Thumb', .5, -.5 * x, 0);
    }
    const hd = this.b.Head; hd.getWorldPosition(v1); hd.getWorldQuaternion(q1); L.worldToLocal(v1); L.getWorldQuaternion(q2); this.helmet.quaternion.copy(q2.invert().multiply(q1)).multiply(this.headFix ??= this.fix()); this.helmet.position.copy(v1).add(v2.set(0, .118, .022).applyQuaternion(this.helmet.quaternion)); this.helmet.scale.setScalar(1.06);
  }
  fix() { const r = this.rest.get(this.b.Head); let q = r.q.clone(); for (let p = this.b.Head.parent; this.rest.has(p); p = p.parent) q.premultiply(this.rest.get(p).q); return q.invert(); }
}
