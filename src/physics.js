import RAPIER from '@dimforge/rapier3d-compat';

// Rapier (Apache-2.0, rapier.rs) handles everything solid that does not move: house walls, river banks, trees, lamps, parked cars.
// The bike is a capsule pushed by Rapier's character controller, which slides it along what it touches. Heights come from src/data.js.
const HALF = 0.45, RAD = 0.34;
export async function createPhysics(city, walls, solids) {
  await RAPIER.init();
  const world = new RAPIER.World({ x: 0, y: 0, z: 0 }), n = walls.length / 6, banks = [];
  const mesh = (s, k) => { const v = new Float32Array(k * 12), ix = new Uint32Array(k * 6); for (let i = 0; i < k; i++) { const q = i * 6, b = i * 4; v.set([s[q], s[q + 4], s[q + 1], s[q + 2], s[q + 4], s[q + 3], s[q + 2], s[q + 5], s[q + 3], s[q], s[q + 5], s[q + 1]], i * 12); ix.set([b, b + 1, b + 2, b, b + 2, b + 3], i * 6); } world.createCollider(RAPIER.ColliderDesc.trimesh(v, ix)); };
  mesh(walls, n);
  for (const w of city.water) for (const r of [w.o, ...w.h]) for (let i = 0; i < r.length; i += 2) { const j = (i + 2) % r.length, y = city.ground.at(r[i], r[i + 1]); banks.push(r[i], r[i + 1], r[j], r[j + 1], y - 8, y + 9); }
  if (banks.length) mesh(banks, banks.length / 6);
  const [x0, z0, x1, z1] = city.bounds, e = 14; mesh([[x0 + e, z0 + e, x1 - e, z0 + e], [x1 - e, z0 + e, x1 - e, z1 - e], [x1 - e, z1 - e, x0 + e, z1 - e], [x0 + e, z1 - e, x0 + e, z0 + e]].flatMap((a) => [...a, 300, 500]), 4);
  // solids: [x, y, z, yaw, half x, half y, half z] or [x, y, z, radius, half height]
  for (const s of solids) { const d = s.length === 5 ? RAPIER.ColliderDesc.cylinder(s[4], s[3]).setTranslation(s[0], s[1] + s[4], s[2]) : RAPIER.ColliderDesc.cuboid(s[4], s[5], s[6]).setTranslation(s[0], s[1] + s[5], s[2]).setRotation({ x: 0, y: Math.sin(s[3] / 2), z: 0, w: Math.cos(s[3] / 2) }); world.createCollider(d); }
  const body = world.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased()), col = world.createCollider(RAPIER.ColliderDesc.capsule(HALF, RAD), body), cc = world.createCharacterController(0.03); cc.setSlideEnabled(true); cc.setUp({ x: 0, y: 1, z: 0 }); world.step();
  const lift = HALF + RAD + 0.12;
  return {
    place(x, y, z) { body.setTranslation({ x, y: y + lift, z }, true); body.setNextKinematicTranslation({ x, y: y + lift, z }); world.step(); },
    // moves horizontally; returns the real movement and the wall normal if something was hit
    move(pos, dx, dz, y) {
      body.setTranslation({ x: pos.x, y: y + lift, z: pos.z }, true); col.setTranslation({ x: pos.x, y: y + lift, z: pos.z }); cc.computeColliderMovement(col, { x: dx, y: 0, z: dz });
      const m = cc.computedMovement(); let hit = null; for (let i = 0; i < cc.numComputedCollisions(); i++) { const c = cc.computedCollision(i); if (c && Math.abs(c.normal1.y) < .6) hit = c.normal1; }
      return { x: m.x, z: m.z, hit };
    },
    ray(o, d, max) { const h = world.castRay(new RAPIER.Ray(o, d), max, true, undefined, undefined, undefined, body); return h ? h.timeOfImpact : max; },
    count: solids.length,
  };
}
