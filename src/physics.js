import RAPIER from '@dimforge/rapier3d-compat';

// Rapier (Apache-2.0, rapier.rs): static colliders for the ground, building walls, river banks and
// bridge decks, and a kinematic character controller that moves the bike: it climbs kerbs and slopes,
// slides along walls and stays on the ground.
const HALF = 0.45, RAD = 0.32;   // capsule: centre sits HALF + RAD above the wheels' contact point

export async function createPhysics(city, wallSegs) {
  await RAPIER.init();
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  const G = city.ground, m = city.terrain;

  // ground
  const nx = m.nx, nz = m.nz;
  const tv = new Float32Array(nx * nz * 3);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const k = (j * nx + i) * 3;
    tv[k] = m.x0 + i * m.step; tv[k + 1] = G.h[j * nx + i]; tv[k + 2] = m.z0 + j * m.step;
  }
  const ti = new Uint32Array((nx - 1) * (nz - 1) * 6);
  let o = 0;
  for (let j = 0; j < nz - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = j * nx + i, b = a + 1, c = a + nx, d = c + 1;
    ti[o++] = a; ti[o++] = c; ti[o++] = b; ti[o++] = b; ti[o++] = c; ti[o++] = d;
  }
  world.createCollider(RAPIER.ColliderDesc.trimesh(tv, ti));

  // vertical walls from segments [ax, az, bx, bz, y0, y1]
  const wallMesh = (segs, stride) => {
    const n = segs.length / stride;
    const v = new Float32Array(n * 12), idx = new Uint32Array(n * 6);
    for (let s = 0; s < n; s++) {
      const q = s * stride, [ax, az, bx, bz, y0, y1] = [segs[q], segs[q + 1], segs[q + 2], segs[q + 3], segs[q + 4], segs[q + 5]];
      v.set([ax, y0, az, bx, y0, bz, bx, y1, bz, ax, y1, az], s * 12);
      const b = s * 4;
      idx.set([b, b + 1, b + 2, b, b + 2, b + 3], s * 6);
    }
    world.createCollider(RAPIER.ColliderDesc.trimesh(v, idx));
  };
  wallMesh(wallSegs, 6);

  // river banks: walls along the water outlines (bridges were cut out in tools/build.py)
  const banks = [];
  for (const w of city.water) for (const ring of [w.o, ...w.h]) {
    const n = ring.length / 2;
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, ax = ring[2 * i], az = ring[2 * i + 1], bx = ring[2 * j], bz = ring[2 * j + 1];
      const y = Math.min(G.at(ax, az), G.at(bx, bz));
      banks.push(ax, az, bx, bz, y - 6, y + 2.5);
    }
  }
  if (banks.length) wallMesh(banks, 6);

  // bridge decks
  for (const r of city.roads) {
    if (!r.b) continue;
    const pts = [];
    for (let i = 0; i < r.p.length; i += 2) pts.push([r.p[i], r.p[i + 1]]);
    let total = 0;
    const d = [0];
    for (let i = 1; i < pts.length; i++) { total += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); d.push(total); }
    const v = [], idx = [];
    pts.forEach(([x, z], i) => {
      const [px, pz] = pts[Math.max(0, i - 1)], [qx, qz] = pts[Math.min(pts.length - 1, i + 1)];
      let tx = qx - px, tz = qz - pz; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
      const t = total ? d[i] / total : 0;
      const y = Math.max(G.at(x, z), r.b[0] + (r.b[1] - r.b[0]) * t) + 0.25;
      const hw = r.w / 2 + 0.5;
      v.push(x - tz * hw, y, z + tx * hw, x + tz * hw, y, z - tx * hw);
    });
    for (let i = 0; i < pts.length - 1; i++) { const a = i * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
    world.createCollider(RAPIER.ColliderDesc.trimesh(new Float32Array(v), new Uint32Array(idx)));
  }

  // the bike
  const body = world.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased().setTranslation(0, 400, 0));
  const collider = world.createCollider(RAPIER.ColliderDesc.capsule(HALF, RAD), body);
  const cc = world.createCharacterController(0.04);
  cc.setUp({ x: 0, y: 1, z: 0 });
  cc.enableAutostep(0.32, 0.15, false);
  cc.enableSnapToGround(0.6);
  cc.setMaxSlopeClimbAngle(45 * Math.PI / 180);
  cc.setMinSlopeSlideAngle(55 * Math.PI / 180);
  cc.setSlideEnabled(true);

  const api = {
    world, RAPIER,
    place(x, y, z) { body.setTranslation({ x, y: y + HALF + RAD + 0.05, z }, true); world.step(); },
    // move by (dx, dy, dz); returns the actual movement and whether we stand on something
    move(dx, dy, dz) {
      cc.computeColliderMovement(collider, { x: dx, y: dy, z: dz });
      const mv = cc.computedMovement();
      const t = body.translation();
      body.setNextKinematicTranslation({ x: t.x + mv.x, y: t.y + mv.y, z: t.z + mv.z });
      world.step();
      return { mv, grounded: cc.computedGrounded() };
    },
    feet() { const t = body.translation(); return { x: t.x, y: t.y - HALF - RAD, z: t.z }; },
    // distance from (ox,oy,oz) along unit dir until something solid, or max
    ray(o, dir, max) {
      const hit = world.castRay(new RAPIER.Ray(o, dir), max, true, undefined, undefined, collider);
      return hit ? hit.timeOfImpact : max;
    },
  };
  return api;
}
