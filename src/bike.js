import * as THREE from 'three';

// The bike and its rider (built from simple shapes), and the riding model:
// pedalling, braking, steering geometry (yaw rate = v * tan(steer) / wheelbase) and lean into turns.
// Collisions and the ground come from Rapier (physics.js).

const WHEEL_R = 0.34, WHEELBASE = 1.05;
const REAR = new THREE.Vector3(0, WHEEL_R, 0.52), FRONT = new THREE.Vector3(0, WHEEL_R, -0.53);
const BB = new THREE.Vector3(0, 0.29, 0.1), SEAT = new THREE.Vector3(0, 0.82, 0.32);
const HEAD_T = new THREE.Vector3(0, 0.84, -0.38), HEAD_B = new THREE.Vector3(0, 0.66, -0.43);
const CRANK = 0.17;

function tube(a, b, r, mat) {
  const len = a.distanceTo(b);
  const g = new THREE.CylinderGeometry(r, r, len, 10);
  const m = new THREE.Mesh(g, mat);
  m.position.copy(a).add(b).multiplyScalar(0.5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
  m.castShadow = true;
  return m;
}

function wheel(mats) {
  const g = new THREE.Group();
  const tire = new THREE.Mesh(new THREE.TorusGeometry(WHEEL_R - 0.018, 0.02, 10, 40), mats.tire);
  const rim = new THREE.Mesh(new THREE.TorusGeometry(WHEEL_R - 0.04, 0.009, 6, 40), mats.chrome);
  tire.rotation.y = rim.rotation.y = Math.PI / 2;
  tire.castShadow = true;
  g.add(tire, rim);
  const spokes = [];
  for (let i = 0; i < 18; i++) {
    const a = (i / 18) * Math.PI * 2;
    spokes.push(0, 0, 0, 0, Math.sin(a) * (WHEEL_R - 0.045), Math.cos(a) * (WHEEL_R - 0.045));
  }
  const sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.Float32BufferAttribute(spokes, 3));
  g.add(new THREE.LineSegments(sg, new THREE.LineBasicMaterial({ color: 0xb8bcbf })));
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.1, 10).rotateZ(Math.PI / 2), mats.chrome);
  g.add(hub);
  return g;
}

// a limb segment that we re-aim every frame
class Limb {
  constructor(r, mat, parent) {
    this.m = new THREE.Mesh(new THREE.CapsuleGeometry(r, 1, 4, 10), mat);
    this.m.castShadow = true;
    this.r = r;
    parent.add(this.m);
  }
  set(a, b) {
    const len = a.distanceTo(b);
    this.m.position.copy(a).add(b).multiplyScalar(0.5);
    this.m.quaternion.setFromUnitVectors(Y, _d.copy(b).sub(a).normalize());
    this.m.scale.set(1, Math.max(0.01, len / 1), 1);
  }
}
const Y = new THREE.Vector3(0, 1, 0), _d = new THREE.Vector3();

// two-bone IK: joint position between a and c with bone lengths l1, l2, bending towards `pole`
function ik(a, c, l1, l2, pole, out) {
  const ac = _v1.copy(c).sub(a);
  let d = ac.length();
  d = Math.min(d, l1 + l2 - 1e-3);
  const x = (l1 * l1 - l2 * l2 + d * d) / (2 * d);
  const h = Math.sqrt(Math.max(0, l1 * l1 - x * x));
  ac.normalize();
  const side = _v2.copy(pole).sub(a);
  side.addScaledVector(ac, -side.dot(ac)).normalize();
  return out.copy(a).addScaledVector(ac, x).addScaledVector(side, h);
}
const _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3();

export class Bike {
  constructor(scene) {
    const mats = {
      frame: new THREE.MeshStandardMaterial({ color: 0x1f6f6a, roughness: 0.35, metalness: 0.4 }),
      tire: new THREE.MeshStandardMaterial({ color: 0x1b1b1b, roughness: 0.9 }),
      chrome: new THREE.MeshStandardMaterial({ color: 0xc9cdd0, roughness: 0.25, metalness: 0.9 }),
      black: new THREE.MeshStandardMaterial({ color: 0x222222, roughness: 0.6 }),
      skin: new THREE.MeshStandardMaterial({ color: 0xd9a989, roughness: 0.7 }),
      jacket: new THREE.MeshStandardMaterial({ color: 0xb8553a, roughness: 0.8 }),
      jeans: new THREE.MeshStandardMaterial({ color: 0x2e3f5c, roughness: 0.85 }),
      helmet: new THREE.MeshStandardMaterial({ color: 0xe9e4d8, roughness: 0.4 }),
      shoe: new THREE.MeshStandardMaterial({ color: 0x3a3330, roughness: 0.8 }),
    };
    this.root = new THREE.Group();      // position + heading
    this.lean = new THREE.Group();      // roll around the contact line
    this.root.add(this.lean);
    scene.add(this.root);
    const L = this.lean;
    const seatCluster = new THREE.Vector3(0, 0.78, 0.29);
    for (const [a, b, r] of [[REAR, BB, 0.014], [REAR, seatCluster, 0.012], [BB, seatCluster, 0.018],
      [seatCluster, HEAD_T, 0.017], [BB, HEAD_B, 0.022], [HEAD_B, HEAD_T, 0.024]]) L.add(tube(a, b, r, mats.frame));
    L.add(tube(seatCluster, SEAT, 0.012, mats.chrome));
    const saddle = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.05, 0.26), mats.black);
    saddle.position.copy(SEAT).add(new THREE.Vector3(0, 0.03, 0.02));
    saddle.castShadow = true;
    L.add(saddle);
    // steering: fork + bars + front wheel turn around the head tube axis
    this.steerPivot = new THREE.Group();
    this.steerPivot.position.copy(HEAD_T);
    const axis = HEAD_B.clone().sub(HEAD_T).normalize();
    this.steerAxis = axis.clone().negate();
    L.add(this.steerPivot);
    const local = (v) => v.clone().sub(HEAD_T);
    this.steerPivot.add(tube(local(HEAD_B), local(FRONT), 0.014, mats.chrome));
    const stemTop = new THREE.Vector3(0, 0.98, -0.4);
    this.steerPivot.add(tube(local(HEAD_T), local(stemTop), 0.016, mats.chrome));
    this.barL = new THREE.Vector3(-0.29, 0.99, -0.43); this.barR = new THREE.Vector3(0.29, 0.99, -0.43);
    this.steerPivot.add(tube(local(this.barL), local(this.barR), 0.013, mats.chrome));
    for (const b of [this.barL, this.barR]) {
      const grip = tube(local(b).add(new THREE.Vector3(Math.sign(b.x) * -0.06, 0, 0)), local(b).add(new THREE.Vector3(Math.sign(b.x) * 0.02, 0, 0)), 0.017, mats.black);
      this.steerPivot.add(grip);
    }
    this.front = wheel(mats); this.front.position.copy(local(FRONT)); this.steerPivot.add(this.front);
    this.rear = wheel(mats); this.rear.position.copy(REAR); L.add(this.rear);
    // crank + pedals
    this.crank = new THREE.Group(); this.crank.position.copy(BB); L.add(this.crank);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.008, 6, 24), mats.chrome); ring.rotation.y = Math.PI / 2; ring.position.x = 0.05;
    this.crank.add(ring);
    this.pedals = [];
    for (const s of [1, -1]) {
      const arm = tube(new THREE.Vector3(0.06 * s, 0, 0), new THREE.Vector3(0.06 * s, -CRANK * s, 0), 0.01, mats.chrome);
      this.crank.add(arm);
      const p = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.02, 0.07), mats.black);
      p.position.set(0.1 * s, -CRANK * s, 0);
      this.crank.add(p);
      this.pedals.push(p);
    }
    // rider
    this.rider = new THREE.Group(); L.add(this.rider);
    const R = this.rider;
    this.hip = new THREE.Vector3(0, 0.93, 0.33);
    this.chest = new THREE.Vector3(0, 1.38, 0.0);
    const torso = new Limb(0.15, mats.jacket, R); torso.set(this.hip.clone().add(new THREE.Vector3(0, 0.08, 0)), this.chest);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.11, 16, 12), mats.skin);
    head.position.set(0, 1.6, -0.08); head.castShadow = true; R.add(head);
    const helmet = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2), mats.helmet);
    helmet.position.set(0, 1.63, -0.07); helmet.scale.set(1, 0.85, 1.15); helmet.castShadow = true; R.add(helmet);
    this.legs = [1, -1].map((s) => ({ s, thigh: new Limb(0.07, mats.jeans, R), shin: new Limb(0.055, mats.jeans, R), foot: new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.07, 0.24), mats.shoe) }));
    for (const l of this.legs) { l.foot.castShadow = true; R.add(l.foot); }
    this.arms = [1, -1].map((s) => ({ s, upper: new Limb(0.05, mats.jacket, R), fore: new Limb(0.042, mats.skin, R) }));

    // riding state
    this.pos = new THREE.Vector3();
    this.heading = 0;
    this.speed = 0;
    this.steer = 0;
    this.leanA = 0;
    this.pitch = 0;
    this.crankA = 0;
    this.wheelA = 0;
    this.vy = 0;
  }

  get forward() { return new THREE.Vector3(-Math.sin(this.heading), 0, -Math.cos(this.heading)); }

  // input: {pedal, brake, left, right} booleans (or 0..1); slope = rise/run ahead
  step(dt, input, slope) {
    const v = this.speed;
    let a = 0;
    if (input.pedal) a += v < 0 ? 4 : Math.min(2.6, 230 / (88 * Math.max(v, 1.2)));
    if (input.brake) a += v > 0.3 ? -5.5 : (v > -1.6 ? -1.2 : 0);
    a -= 9.81 * Math.sin(Math.atan(slope));                 // hills
    a -= Math.sign(v) * (0.06 + 0.0042 * v * v);           // rolling + air
    if (!input.pedal && !input.brake && Math.abs(v) < 0.15) this.speed = 0;
    else this.speed = Math.max(-2, Math.min(16, v + a * dt));
    const sIn = (input.left ? 1 : 0) - (input.right ? 1 : 0);
    const maxSteer = 0.55 / (1 + Math.abs(this.speed) * 0.22);
    this.steer += (sIn * maxSteer - this.steer) * Math.min(1, dt * 7);
    const yawRate = this.speed * Math.tan(this.steer) / WHEELBASE;
    this.heading += yawRate * dt;
    const targetLean = THREE.MathUtils.clamp(Math.atan(this.speed * yawRate / 9.81), -0.6, 0.6);
    this.leanA += (targetLean - this.leanA) * Math.min(1, dt * 5);
    this.crankA += (input.pedal || Math.abs(this.speed) > 0.5 && a > -0.5 ? this.speed / (WHEEL_R * 2.6) : 0) * dt;
    this.wheelA += this.speed / WHEEL_R * dt;
    return this.forward.multiplyScalar(this.speed * dt);
  }

  sync(pitchTarget, dt) {
    this.pitch += (pitchTarget - this.pitch) * Math.min(1, dt * 8);
    this.root.position.copy(this.pos);
    this.root.rotation.set(0, this.heading, 0);
    this.lean.rotation.set(this.pitch, 0, this.leanA, 'YXZ');
    this.steerPivot.quaternion.setFromAxisAngle(this.steerAxis, this.steer * 1.2);
    this.front.rotation.x = -this.wheelA;
    this.rear.rotation.x = -this.wheelA;
    this.crank.rotation.x = -this.crankA;
    for (const p of this.pedals) p.rotation.x = this.crankA;
    this.updateRider();
  }

  updateRider() {
    this.crank.updateMatrix();
    this.steerPivot.updateMatrix();
    const pole = new THREE.Vector3();
    const tmp = new THREE.Vector3(), knee = new THREE.Vector3(), foot = new THREE.Vector3();
    for (const l of this.legs) {
      const hip = tmp.copy(this.hip).add(new THREE.Vector3(0.1 * l.s, 0, 0));
      foot.copy(this.pedals[l.s > 0 ? 0 : 1].position).applyMatrix4(this.crank.matrix);
      foot.y += 0.05;
      pole.copy(hip).add(new THREE.Vector3(0.05 * l.s, 0.3, -0.8));
      ik(hip, foot, 0.46, 0.47, pole, knee);
      l.thigh.set(hip.clone(), knee.clone());
      l.shin.set(knee.clone(), foot.clone());
      l.foot.position.copy(foot).add(new THREE.Vector3(0, -0.02, -0.03));
    }
    const elbow = new THREE.Vector3();
    for (const a of this.arms) {
      const sh = new THREE.Vector3(0.19 * a.s, this.chest.y + 0.04, this.chest.z + 0.02);
      const hand = (a.s > 0 ? this.barR : this.barL).clone().sub(HEAD_T).applyMatrix4(this.steerPivot.matrix);
      pole.copy(sh).add(new THREE.Vector3(0.4 * a.s, -0.3, 0.3));
      ik(sh, hand, 0.3, 0.31, pole, elbow);
      a.upper.set(sh, elbow.clone());
      a.fore.set(elbow.clone(), hand);
    }
  }
}
