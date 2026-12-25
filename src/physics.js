import RAPIER from '@dimforge/rapier3d-compat';

// Rapier (Apache-2.0, rapier.rs) handles everything solid that does not move: house walls, river banks, trees, lamps, parked cars.
// The bike is a capsule pushed by Rapier's character controller, which slides it along what it touches. Heights come from src/data.js.
const HALF = 0.45, RAD = 0.34;
export async function createPhysics(city) {
  await RAPIER.init();
  const world = new RAPIER.World({ x: 0, y: 0, z: 0 }), own = new Map(), junk = [];
  const mesh = (s) => { const k = s.length / 6 | 0; if (!k) return null; const v = new Float32Array(k * 12), ix = new Uint32Array(k * 6); for (let i = 0; i < k; i++) { const q = i * 6, b = i * 4; v.set([s[q], s[q + 4], s[q + 1], s[q + 2], s[q + 4], s[q + 3], s[q + 2], s[q + 5], s[q + 3], s[q], s[q + 5], s[q + 1]], i * 12); ix.set([b, b + 1, b + 2, b, b + 2, b + 3], i * 6); } return world.createCollider(RAPIER.ColliderDesc.trimesh(v, ix)); };
  const [x0, z0, x1, z1] = city.bounds, e = 14; mesh([[x0 + e, z0 + e, x1 - e, z0 + e], [x1 - e, z0 + e, x1 - e, z1 - e], [x1 - e, z1 - e, x0 + e, z1 - e], [x0 + e, z1 - e, x0 + e, z0 + e]].flatMap((a) => [...a, 200, 800]));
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
    // The solid things of a tile as small jobs, so that they can be spread over several frames; settle() makes them count.
    // box: [x, y, z, yaw, half x, half y, half z], post: [x, y, z, radius, half height]
    parts(t) {
      const c = [], { walls: w, box: s, post: p } = t, J = [], cut = (a, n, f) => { for (let k = 0; k < a.length; k += n) J.push(() => { if (own.get(t) === c) f(k, Math.min(a.length, k + n)); }); }; own.set(t, c);
      cut(w, 6 * 400, (a, b) => { const m = mesh(w.subarray(a, b)); if (m) c.push(m); });
      cut(s, 7 * 200, (a, b) => { for (let i = a; i < b; i += 7) c.push(world.createCollider(RAPIER.ColliderDesc.cuboid(s[i + 4], s[i + 5], s[i + 6]).setTranslation(s[i], s[i + 1] + s[i + 5], s[i + 2]).setRotation({ x: 0, y: Math.sin(s[i + 3] / 2), z: 0, w: Math.cos(s[i + 3] / 2) }))); });
      cut(p, 5 * 250, (a, b) => { for (let i = a; i < b; i += 5) c.push(world.createCollider(RAPIER.ColliderDesc.cylinder(p[i + 4], p[i + 3]).setTranslation(p[i], p[i + 1] + p[i + 4], p[i + 2]))); }); return J;
    },
    drop(t) { for (const o of own.get(t) || []) junk.push(o); own.delete(t); },
    /** makes the changes count, takes away at most n old shapes; true while there are more */
    settle(n) { for (; n > 0 && junk.length; n--) world.removeCollider(junk.pop(), false); world.step(); return junk.length > 0; },
  };
}
