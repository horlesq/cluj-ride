import * as THREE from 'three';
import { MAT, geometries } from './models.js';
import { city as lit } from './shading.js';

// The player: bike and rider. Riding model: you lean to turn, as on a real bike (turn rate = g * tan(lean) / speed), with direct
// steering at walking pace; pedalling is power (watts) against air, rolling resistance and hills; the surface changes grip and drag.
const G = 9.81, WB = 1.08, R = .342, MASS = 88;
const B = { HT: [0, .865, .335], BB: [0, .285, -.10], seat: [0, .955, -.335], axis: [0, .956, -.294] }; // from tools/blender/bike.py, in game axes (+Z = forward, +X = left)
const V = (a) => new THREE.Vector3(...a), clamp = THREE.MathUtils.clamp, Y = new THREE.Vector3(0, 1, 0);

export class Bike {
  constructor(scene, gltf, rider, ground) {
    this.g = ground; this.lift = () => 0; const geo = geometries(gltf), pivot = { frame: [0, 0, 0], steer: B.HT, wheel_f: [0, R, WB / 2], wheel_r: [0, R, -WB / 2], crank: B.BB, pedal_l: [.132, B.BB[1] - .17, B.BB[2]], pedal_r: [-.132, B.BB[1] + .17, B.BB[2]], helmet: [0, 0, 0] };
    this.root = new THREE.Group(); this.lean = new THREE.Group(); this.root.add(this.lean); scene.add(this.root); this.o = {};
    for (const k in geo) { const p = pivot[k]; geo[k].translate(-p[0], -p[1], -p[2]); const m = this.o[k] = new THREE.Mesh(geo[k], MAT.solid); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; m.position.set(...p); }
    const { frame, steer, wheel_f, wheel_r, crank, pedal_l, pedal_r, helmet } = this.o; this.lean.add(frame, steer, wheel_r, crank); wheel_f.position.sub(steer.position); steer.add(wheel_f); for (const p of [pedal_l, pedal_r]) { p.position.sub(crank.position); crank.add(p); } this.axis = V(B.axis).normalize();
    this.rider = new Rider(rider, this, helmet); this.pos = new THREE.Vector3(); this.reset(0);
    this.parcel = null;
  }
  reset(h) { Object.assign(this, { h, v: 0, y: 0, vy: 0, phi: 0, steerA: 0, pitch: 0, crankA: 0, wheelA: 0, air: false, crash: 0, stamina: 1, power: 0, bump: 0, skid: 0, surf: 1, slope: 0, grade: 0, wob: 0 }); }
  get fx() { return Math.sin(this.h); } get fz() { return Math.cos(this.h); }
  get speed() { return this.v; }

  // i: {pedal, brake, left, right, sprint, hop}, 0..1. Returns events for sound and score.
  step(dt, i, phys, city) {
    const ev = {}, g = this.g, p = this.pos; let v = this.v;
    if (this.crash > 0) { this.crash -= dt; this.v *= Math.exp(-dt * 3.2); this.phi += ((this.crashSide * 1.32) - this.phi) * Math.min(1, dt * 7); const m = phys.move(p, this.fx * this.v * dt, this.fz * this.v * dt, this.y); p.x += m.x; p.z += m.z; this.y = g.top(p.x, p.z); if (this.crash <= 0) { ev.recover = true; this.phi = 0; } p.y = this.y; return ev; }
    const kind = g.kind(p.x, p.z); this.surf = g.deck(p.x, p.z) > this.y - .5 ? 1 : kind; const soft = this.surf === 0, cobble = city.cobble && city.cobble(p.x, p.z);
    // ---- forward motion
    const sprint = i.sprint && i.pedal && this.stamina > .02 && !this.tired; if (this.stamina < .02) this.tired = true; if (this.stamina > .3) this.tired = false; this.stamina = clamp(this.stamina + dt * (sprint ? -.13 : i.pedal ? (this.grade > .05 && !this.electric ? -.12 * (this.grade - .03) : .045) : .09), 0, 1);
    const W = i.pedal * ((sprint ? 720 : 300) + (this.electric ? 380 * clamp((7.4 - v) / 1.2, 0, 1) : 0)), slope = this.grade; let a = 0; if (!this.air) { if (i.pedal) a += v < 0 ? 4 : Math.min(sprint ? 3.6 : 2.7, W / (MASS * Math.max(v, 1.3))); a -= G * Math.sin(Math.atan(slope)) * .9; a -= Math.sign(v) * (soft ? .42 : cobble ? .13 : .06); }
    a -= Math.sign(v) * .0043 * v * v; this.power += ((i.pedal && !this.air ? W : 0) - this.power) * Math.min(1, dt * 6); this.skid = 0;
    if (i.brake && !this.air) { if (v > .25) { a -= (soft ? 4.2 : 6.8) * i.brake; if (v > 5 && i.brake > .9) this.skid = 1; } else a -= v > -1.4 ? 1.6 : 0; }
    const nv = v + a * dt; v = !i.pedal && !i.brake && Math.abs(nv) < .12 && Math.abs(slope) < .03 ? 0 : i.brake && v > .25 && nv < .25 ? .1 : clamp(nv, -1.5, 19); this.v = v;
    // ---- lean and steer
    const inp = i.left - i.right, s = Math.abs(v), maxLean = soft ? .42 : .66, want = inp * maxLean * clamp((s - 1.2) / 4.5, 0, 1) * (s > 9 ? 1 - (s - 9) * .03 : 1); if (!this.air) this.phi += clamp((want - this.phi) * 6.5, -2.3, 2.3) * dt;
    const slow = clamp(1 - (s - 2) / 2.5, 0, 1), wSlow = v * Math.tan(inp * .62) / WB, wLean = G * Math.tan(this.phi) / Math.max(s, 2.6); let w = wSlow * slow + wLean * (1 - slow); w = clamp(w, -2.1, 2.1); if (this.air) w *= .35; this.h += w * dt;
    const steer = s > .4 ? Math.atan(w * WB / Math.max(s, .8)) : inp * .55; this.steerA += (clamp(steer, -.7, .7) - this.steerA) * Math.min(1, dt * 11);
    // ---- move, hit things
    const dx = this.fx * v * dt, dz = this.fz * v * dt, m = phys.move(p, dx, dz, this.y); p.x += m.x; p.z += m.z;
    if (m.hit && s > .5) { const into = -(this.fx * m.hit.x + this.fz * m.hit.z) * Math.sign(v) * s; if (into > 5.2) { this.fall(into, m.hit); ev.crash = into; return ev; } if (into > .8) { ev.bonk = into; this.v *= Math.max(0, 1 - into / s * .8); const t = Math.atan2(m.x, m.z), d = Math.atan2(Math.sin(t - this.h), Math.cos(t - this.h)); if (Math.abs(d) < 1.5 && Math.hypot(m.x, m.z) > 1e-4) this.h += d * Math.min(1, dt * 9); } }
    // ---- wheels on the ground, hops and drops
    const yf = g.top(p.x + this.fx * WB / 2, p.z + this.fz * WB / 2), yr = g.top(p.x - this.fx * WB / 2, p.z - this.fz * WB / 2), gy = Math.max((yf + yr) / 2, Math.min(yf, yr)), target = Math.atan2(yf - yr, WB);
    if (this.air) { this.vy -= G * dt; this.y += this.vy * dt; this.airT += dt; if (this.y <= gy) { ev.land = -this.vy; ev.airTime = this.airT; this.air = false; this.bump = Math.min(1, -this.vy / 6); this.y = gy; this.vy = 0; } }
    else { const rise = (gy - this.y) / dt; if (i.hop && s > 1.5) { this.air = true; this.airT = 0; this.vy = 3.15 + Math.max(0, this.slope * v * .5); ev.hop = true; } else if (rise < -2.2 - s * .16) { this.air = true; this.airT = 0; this.vy = this.slope * v; } else { const step = gy - this.y; if (step > .06) { this.bump = Math.max(this.bump, Math.min(1, step * 4 * Math.min(1, s / 6))); ev.kerb = step; } this.y += step * Math.min(1, dt * 28); } }
    const ahead = g.top(p.x + this.fx * 1.6, p.z + this.fz * 1.6), back = g.top(p.x - this.fx * 1.6, p.z - this.fz * 1.6); this.slope += (clamp((ahead - back) / 3.2, -.35, .35) - this.slope) * Math.min(1, dt * 7); this.grade = this.slope - (this.lift(p.x + this.fx * 12, p.z + this.fz * 12) - this.lift(p.x - this.fx * 12, p.z - this.fz * 12)) / 24; this.pitch += ((this.air ? .06 + this.vy * .035 : target) - this.pitch) * Math.min(1, dt * (this.air ? 4 : 16)); this.bump *= Math.exp(-dt * 7);
    p.y = this.y; const gear = v < 3 ? 1.9 : v < 6 ? 2.7 : v < 9.5 ? 3.6 : 4.6; if (i.pedal && !this.air) this.crankA += Math.max(v, .8) / (R * gear) * dt; else { const lv = Math.round(this.crankA / Math.PI - .5) * Math.PI + Math.PI / 2; this.crankA += (lv - this.crankA) * Math.min(1, dt * 3); } this.wheelA += v / R * dt; this.sprinting = sprint; this.i = i;
    if (cobble || soft) this.wob = Math.sin(this.wheelA * (cobble ? 3.1 : 1.3)) * Math.min(1, s / 5) * (cobble ? .006 : .009); else this.wob *= .8;
    return ev;
  }
  fall(into, n) { this.crash = 1.7; this.crashSide = Math.sin(this.h) * n.z - Math.cos(this.h) * n.x > 0 ? 1 : -1; this.v = Math.min(this.v, into) * .35; }

  sync(dt, t) {
    this.root.position.set(this.pos.x, this.y + this.wob, this.pos.z); this.root.rotation.y = this.h; const s = Math.abs(this.v), rock = this.sprinting && !this.air ? Math.sin(this.crankA) * .075 : this.i?.pedal ? Math.sin(this.crankA) * .012 : 0;
    this.lean.rotation.set(-this.pitch, 0, -(this.phi) + rock, 'YXZ'); this.o.steer.quaternion.setFromAxisAngle(this.axis, this.steerA - rock * .6); this.o.wheel_f.rotation.x = this.o.wheel_r.rotation.x = this.wheelA; this.o.crank.rotation.x = this.crankA; this.o.pedal_l.rotation.x = this.o.pedal_r.rotation.x = -this.crankA;
    this.root.updateMatrixWorld(true); this.rider.pose(dt, t, s, rock);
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
    this.root.position.set(-rock * .5, B.seat[1] + .035 + c * .075 + bob - this.hip0.y - bike.bump * .02, B.seat[2] + c * .13 - this.hip0.z); this.root.updateMatrixWorld(true);
    this.turn('Hips', .3 + c * .22, 0, -rock * .8); this.turn('LowerBack', .1 + c * .06); this.turn('Spine', .1 + c * .05); this.turn('Spine1', .06, this.look * .12, 0); this.turn('Neck', -.18 - c * .12, this.look * .3, 0); this.turn('Head', -.2 - c * .1, this.look * .5, -bike.phi * .35);
    for (const [S, x, ped] of [['Left', 1, bike.o.pedal_l], ['Right', -1, bike.o.pedal_r]]) {
      const l = this.len[S], foot = ped.getWorldPosition(new THREE.Vector3()).add(dir(-.028 * x, .098, -.085)), grip = bike.o.steer.localToWorld(new THREE.Vector3(.283 * x, .185, -.075)); this.limb(S, 'UpLeg', 'Leg', 'Foot', l.th, l.sh, foot, dir(.12 * x, .35, 1)); this.aim(S + 'Foot', S + 'ToeBase', this.b[S + 'Foot'].getWorldPosition(new THREE.Vector3()).add(dir(.06 * x, -.42 - Math.sin(bike.crankA) * x * .08, 1)));
      this.limb(S, 'Arm', 'ForeArm', 'Hand', l.ua, l.fa, grip, dir(.8 * x, -.75, -.35)); this.aim(S + 'Hand', S + 'FingerBase', this.b[S + 'Hand'].getWorldPosition(new THREE.Vector3()).add(dir(-.12 * x, -.32, 1))); this.turn(S + 'HandFinger1', 1.25); this.turn(S[0] + 'Thumb', .5, -.5 * x, 0);
    }
    const hd = this.b.Head; hd.getWorldPosition(v1); hd.getWorldQuaternion(q1); L.worldToLocal(v1); L.getWorldQuaternion(q2); this.helmet.quaternion.copy(q2.invert().multiply(q1)).multiply(this.headFix ??= this.fix()); this.helmet.position.copy(v1).add(v2.set(0, .118, .022).applyQuaternion(this.helmet.quaternion)); this.helmet.scale.setScalar(1.06);
  }
  fix() { const r = this.rest.get(this.b.Head); let q = r.q.clone(); for (let p = this.b.Head.parent; this.rest.has(p); p = p.parent) q.premultiply(this.rest.get(p).q); return q.invert(); }
}
