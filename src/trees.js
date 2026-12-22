import * as THREE from 'three';
import { Tree } from 'ez-tree-src';

// Trees from ez-tree (MIT, github.com/dgreenheck/ez-tree): a few generated species, instanced.
// Trees near the camera use the full ez-tree model; the rest use a cheap stand-in of the same shape.
const SPECIES = [
  { preset: 'Oak Medium', h: 13, far: 0x55703a },
  { preset: 'Ash Medium', h: 14, far: 0x5f7a3c },
  { preset: 'Aspen Medium', h: 15, far: 0x6c8442 },
  { preset: 'Pine Medium', h: 16, far: 0x3f5a35, conifer: true },
];
const NEAR = 130;

export function buildTrees(city, scene) {
  const G = city.ground;
  const list = city.trees.map(([x, z, s, kind], i) => {
    const r = ((Math.sin(i * 78.233) * 43758.5453) % 1 + 1) % 1;
    const sp = kind === 1 ? 3 : Math.floor(r * 3);
    return { x, z, y: G.at(x, z), s, sp, rot: r * 6.283 };
  });

  const species = SPECIES.map((S, si) => {
    const t = new Tree();
    t.loadPreset(S.preset);
    t.options.seed = 1000 + si * 77;
    // lighter than the presets: fewer, bigger leaf cards
    t.options.leaves.count = Math.round(t.options.leaves.count * 0.45);
    t.options.leaves.size *= 1.45;
    for (const k of Object.keys(t.options.branch.sections)) {
      t.options.branch.sections[k] = Math.max(1, Math.round(t.options.branch.sections[k] * 0.6));
      t.options.branch.segments[k] = Math.max(3, Math.round(t.options.branch.segments[k] * 0.7));
    }
    t.generate();
    // ez-tree's leaf shader rewrites project_vertex without instancing: add the instance transform back
    const lm = t.leavesMesh.material, orig = lm.onBeforeCompile;
    lm.onBeforeCompile = (sh, r) => {
      orig(sh, r);
      sh.vertexShader = sh.vertexShader.replace('vec4 mvPosition = vec4(transformed, 1.0);',
        'vec4 mvPosition = vec4(transformed, 1.0);\n#ifdef USE_INSTANCING\nmvPosition = instanceMatrix * mvPosition;\n#endif');
    };
    const bb = new THREE.Box3().setFromObject(t);
    const scale = S.h / (bb.max.y - bb.min.y);
    const members = list.filter((p) => p.sp === si);
    const cap = Math.min(members.length, 420);
    const mk = (geo, mat) => {
      const m = new THREE.InstancedMesh(geo, mat, Math.max(1, cap));
      m.castShadow = true; m.receiveShadow = true; m.frustumCulled = false; m.count = 0;
      scene.add(m);
      return m;
    };
    const branches = mk(t.branchesMesh.geometry, t.branchesMesh.material);
    const leaves = mk(t.leavesMesh.geometry, t.leavesMesh.material);
    // stand-in: trunk + one or two blobs
    const far = farGeometry(S, bb, scale);
    const farMesh = new THREE.InstancedMesh(far, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95 }), Math.max(1, members.length));
    farMesh.castShadow = false; farMesh.receiveShadow = true; farMesh.frustumCulled = false; farMesh.count = 0;
    scene.add(farMesh);
    return { S, scale, members, cap, branches, leaves, farMesh, leafMat: t.leavesMesh.material };
  });

  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  let last = new THREE.Vector3(1e9, 0, 0);
  function update(cam, time) {
    for (const s of species) if (s.leafMat.userData.shader) s.leafMat.userData.shader.uniforms.uTime.value = time;
    if (cam.distanceToSquared(last) < 15 * 15) return;
    last.copy(cam);
    for (const s of species) {
      let n = 0, f = 0;
      for (const p of s.members) {
        const d2 = (p.x - cam.x) ** 2 + (p.z - cam.z) ** 2;
        q.setFromAxisAngle(up, p.rot);
        const k = s.scale * p.s;
        v.set(p.x, p.y - 0.3, p.z);
        sc.set(k, k, k);
        m4.compose(v, q, sc);
        if (d2 < NEAR * NEAR && n < s.cap) {
          s.branches.setMatrixAt(n, m4); s.leaves.setMatrixAt(n, m4); n++;
        } else {
          s.farMesh.setMatrixAt(f++, m4);
        }
      }
      s.branches.count = s.leaves.count = n; s.farMesh.count = f;
      s.branches.instanceMatrix.needsUpdate = s.leaves.instanceMatrix.needsUpdate = s.farMesh.instanceMatrix.needsUpdate = true;
    }
  }
  return { update, count: list.length };
}

function farGeometry(S, bb, scale) {
  // built in ez-tree units so the same instance matrix works for both versions
  const H = bb.max.y - bb.min.y, R = Math.max(bb.max.x - bb.min.x, bb.max.z - bb.min.z) / 2;
  const parts = [];
  const trunk = new THREE.CylinderGeometry(H * 0.012, H * 0.02, H * 0.45, 5).translate(0, H * 0.225, 0);
  paint(trunk, 0x4a3b2e);
  parts.push(trunk);
  if (S.conifer) {
    const c = new THREE.ConeGeometry(R * 0.75, H * 0.8, 7).translate(0, H * 0.58, 0);
    paint(c, S.far); parts.push(c);
  } else {
    const a = new THREE.IcosahedronGeometry(R * 0.72, 1).scale(1, 0.8, 1).translate(0, H * 0.62, 0);
    const b = new THREE.IcosahedronGeometry(R * 0.5, 1).translate(R * 0.25, H * 0.8, R * 0.1);
    paint(a, S.far); paint(b, new THREE.Color(S.far).multiplyScalar(1.12).getHex());
    parts.push(a, b);
  }
  return merge(parts);
}

function paint(g, hex) {
  const c = new THREE.Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const k = 0.85 + ((Math.sin(i * 12.9) * 4375.5) % 1 + 1) % 1 * 0.3;
    a[i * 3] = c.r * k; a[i * 3 + 1] = c.g * k; a[i * 3 + 2] = c.b * k;
  }
  g.setAttribute('color', new THREE.BufferAttribute(a, 3));
}

function merge(geos) {
  const gs = geos.map((g) => (g.index ? g.toNonIndexed() : g));
  let n = 0;
  for (const g of gs) n += g.attributes.position.count;
  const p = new Float32Array(n * 3), nn = new Float32Array(n * 3), c = new Float32Array(n * 3);
  let o = 0;
  for (const g of gs) {
    p.set(g.attributes.position.array, o * 3);
    nn.set(g.attributes.normal.array, o * 3);
    c.set(g.attributes.color.array, o * 3);
    o += g.attributes.position.count;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(p, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nn, 3));
  out.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return out;
}
