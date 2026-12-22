import * as THREE from 'three';
import earcut from 'earcut';
import { Sky } from 'three/addons/objects/Sky.js';

// Sky + sun, water surfaces and street furniture.

export function buildSky(scene, renderer) {
  const sky = new Sky();
  sky.scale.setScalar(20000);
  const u = sky.material.uniforms;
  u.turbidity.value = 4.5;
  u.rayleigh.value = 1.4;
  u.mieCoefficient.value = 0.004;
  u.mieDirectionalG.value = 0.82;
  // late afternoon sun from the south-west
  const elev = THREE.MathUtils.degToRad(32), az = THREE.MathUtils.degToRad(215);
  const sunDir = new THREE.Vector3(Math.sin(az) * Math.cos(elev), Math.sin(elev), -Math.cos(az) * Math.cos(elev)).normalize();
  u.sunPosition.value.copy(sunDir);
  scene.add(sky);

  // reflections for glass and water: a soft sky gradient (the real sky's sun disk overflows half floats)
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  const sphere = new THREE.SphereGeometry(500, 48, 24);
  const cols = [], top = new THREE.Color(0x6f9fd6), hor = new THREE.Color(0xdfe6ea), gnd = new THREE.Color(0x58534a), sunC = new THREE.Color(0xfff0d0);
  const pv = sphere.attributes.position, tmp = new THREE.Vector3(), c = new THREE.Color();
  for (let i = 0; i < pv.count; i++) {
    tmp.fromBufferAttribute(pv, i).normalize();
    if (tmp.y >= 0) c.copy(hor).lerp(top, Math.pow(tmp.y, 0.6)); else c.copy(hor).lerp(gnd, Math.min(1, -tmp.y * 4));
    const glow = Math.pow(Math.max(0, tmp.dot(sunDir)), 24) * 2.5;
    c.lerp(sunC, Math.min(1, glow * 0.5)).multiplyScalar(1 + glow);
    cols.push(c.r, c.g, c.b);
  }
  sphere.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  envScene.add(new THREE.Mesh(sphere, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  scene.environment = pmrem.fromScene(envScene, 0.02).texture;
  scene.environmentIntensity = 0.55;

  const sun = new THREE.DirectionalLight(0xfff1dc, 2.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  const sc = sun.shadow.camera;
  sc.left = -70; sc.right = 70; sc.top = 70; sc.bottom = -70; sc.near = 150; sc.far = 450;
  sun.shadow.bias = -0.0006;
  sun.shadow.normalBias = 0.08;
  scene.add(sun, sun.target);
  const hemi = new THREE.HemisphereLight(0xbcd2ec, 0x6b6151, 0.9);
  scene.add(hemi);
  scene.fog = new THREE.Fog(0xc9d3dc, 250, 1700);
  return {
    sunDir,
    follow(p) {
      sun.target.position.copy(p);
      sun.position.copy(p).addScaledVector(sunDir, 300);
      // snap to texels so shadows do not shimmer while riding
      const t = 140 / 2048;
      sun.position.x = Math.round(sun.position.x / t) * t; sun.position.z = Math.round(sun.position.z / t) * t;
      sun.target.position.x = sun.position.x - sunDir.x * 300; sun.target.position.z = sun.position.z - sunDir.z * 300;
    },
  };
}

export function buildWater(city) {
  const pos = [], idx = [];
  for (const a of city.areas) {
    if (a.k !== 'water') continue;
    const flat = [...a.o], holes = [];
    for (const h of a.h) { holes.push(flat.length / 2); flat.push(...h); }
    const tri = earcut(flat, holes, 2);
    const base = pos.length / 3;
    for (let i = 0; i < flat.length; i += 2) pos.push(flat[i], a.y, flat[i + 1]);
    for (const t of tri) idx.push(base + t);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({ color: 0x3b5546, roughness: 0.12, metalness: 0.1 });
  const uTime = { value: 0 };
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = uTime;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vW; uniform float uTime;')
      .replace('#include <normal_fragment_maps>', `
{ vec2 p = vW.xz; float t = uTime;
  vec2 g = vec2(cos(p.x * 0.9 + t * 1.3) + 0.6 * cos(p.x * 2.3 - p.y * 1.7 + t * 2.1),
                sin(p.y * 1.1 - t * 1.1) + 0.6 * sin(p.y * 2.7 + p.x * 1.3 + t * 1.7)) * 0.045;
  normal = normalize(normal + (viewMatrix * vec4(g.x, 0.0, g.y, 0.0)).xyz); }`);
  };
  const m = new THREE.Mesh(g, mat);
  m.receiveShadow = true;
  return { mesh: m, update: (t) => { uTime.value = t; } };
}

// ---------------------------------------------------------------- street furniture

function colored(g, hex) {
  const c = new THREE.Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { a[i * 3] = c.r; a[i * 3 + 1] = c.g; a[i * 3 + 2] = c.b; }
  g.setAttribute('color', new THREE.BufferAttribute(a, 3));
  return g.index ? g.toNonIndexed() : g;
}
function merge(parts) {
  let n = 0;
  for (const g of parts) n += g.attributes.position.count;
  const p = new Float32Array(n * 3), nn = new Float32Array(n * 3), c = new Float32Array(n * 3);
  let o = 0;
  for (const g of parts) {
    p.set(g.attributes.position.array, o * 3); nn.set(g.attributes.normal.array, o * 3); c.set(g.attributes.color.array, o * 3);
    o += g.attributes.position.count;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(p, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nn, 3));
  out.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return out;
}

const METAL = 0x2f3433, WOOD = 0x7a5a3c;
const MODELS = {
  lamp: () => merge([
    colored(new THREE.CylinderGeometry(0.07, 0.1, 7, 8).translate(0, 3.5, 0), METAL),
    colored(new THREE.BoxGeometry(0.08, 0.08, 1.4).translate(0, 6.9, 0.65), METAL),
    colored(new THREE.BoxGeometry(0.32, 0.14, 0.6).translate(0, 6.85, 1.3), 0x3a3f3e),
    colored(new THREE.BoxGeometry(0.26, 0.03, 0.5).translate(0, 6.77, 1.3), 0xfff4d6),
  ]),
  bench: () => merge([
    colored(new THREE.BoxGeometry(1.8, 0.06, 0.45).translate(0, 0.45, 0), WOOD),
    colored(new THREE.BoxGeometry(1.8, 0.4, 0.05).translate(0, 0.72, -0.22), WOOD),
    colored(new THREE.BoxGeometry(0.06, 0.45, 0.45).translate(-0.8, 0.22, 0), METAL),
    colored(new THREE.BoxGeometry(0.06, 0.45, 0.45).translate(0.8, 0.22, 0), METAL),
  ]),
  bin: () => merge([colored(new THREE.CylinderGeometry(0.22, 0.2, 0.8, 10).translate(0, 0.6, 0), 0x3d4a40),
    colored(new THREE.CylinderGeometry(0.04, 0.04, 0.4, 6).translate(0, 0.2, 0), METAL)]),
  signal: () => merge([
    colored(new THREE.CylinderGeometry(0.07, 0.07, 3.4, 8).translate(0, 1.7, 0), METAL),
    colored(new THREE.BoxGeometry(0.32, 0.95, 0.25).translate(0, 3.0, 0), 0x222424),
    colored(new THREE.SphereGeometry(0.09, 8, 6).translate(0, 3.3, 0.13), 0xd23b2f),
    colored(new THREE.SphereGeometry(0.09, 8, 6).translate(0, 3.0, 0.13), 0x3a3320),
    colored(new THREE.SphereGeometry(0.09, 8, 6).translate(0, 2.7, 0.13), 0x1f3a26),
  ]),
  bikepark: () => merge([
    colored(new THREE.TorusGeometry(0.4, 0.03, 6, 12, Math.PI).translate(-0.5, 0.4, 0), 0x8b8f8c),
    colored(new THREE.TorusGeometry(0.4, 0.03, 6, 12, Math.PI).translate(0.5, 0.4, 0), 0x8b8f8c),
  ]),
  art: () => merge([
    colored(new THREE.BoxGeometry(1.4, 1.6, 1.4).translate(0, 0.8, 0), 0xb9b2a3),
    colored(new THREE.CapsuleGeometry(0.35, 1.1, 4, 8).translate(0, 2.4, 0), 0x4b5a4e),
    colored(new THREE.SphereGeometry(0.26, 10, 8).translate(0, 3.3, 0), 0x4b5a4e),
  ]),
  stop: () => merge([
    colored(new THREE.BoxGeometry(3.6, 0.08, 1.5).translate(0, 2.5, 0), 0x50595a),
    colored(new THREE.BoxGeometry(3.6, 2.4, 0.04).translate(0, 1.25, -0.72), 0x9fb4bb),
    colored(new THREE.BoxGeometry(0.08, 2.5, 0.08).translate(-1.75, 1.25, 0.7), METAL),
    colored(new THREE.BoxGeometry(0.08, 2.5, 0.08).translate(1.75, 1.25, 0.7), METAL),
    colored(new THREE.BoxGeometry(2.2, 0.08, 0.4).translate(0, 0.5, -0.45), METAL),
  ]),
};

export function buildProps(city, segments) {
  const G = city.ground, P = city.props;
  const group = new THREE.Group();
  group.name = 'props';
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, metalness: 0.2 });
  const add = (name, items) => {
    if (!items.length) return;
    const m = new THREE.InstancedMesh(MODELS[name](), mat, items.length);
    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), one = new THREE.Vector3(1, 1, 1);
    items.forEach(([x, z, ang], i) => {
      q.setFromAxisAngle(up, ang || 0);
      m4.compose(new THREE.Vector3(x, G.at(x, z), z), q, one);
      m.setMatrixAt(i, m4);
    });
    m.castShadow = true; m.receiveShadow = true;
    group.add(m);
  };
  // the map has few lamps: add one every ~32 m along streets, on alternating sides
  const lamps = P.lamp.map(([x, z]) => [x, z, 0]);
  const CAR = new Set(['primary', 'secondary', 'tertiary', 'residential', 'living_street', 'pedestrian', 'unclassified']);
  city.roads.forEach((r) => {
    if (!CAR.has(r.t)) return;
    let acc = 16, side = 1;
    for (let i = 2; i < r.p.length; i += 2) {
      const ax = r.p[i - 2], az = r.p[i - 1], bx = r.p[i], bz = r.p[i + 1];
      const L = Math.hypot(bx - ax, bz - az);
      if (L < 0.01) continue;
      const dx = (bx - ax) / L, dz = (bz - az) / L;
      while (acc < L) {
        const off = r.w / 2 + 1.1;
        const x = ax + dx * acc + -dz * off * side, z = az + dz * acc + dx * off * side;
        // the lamp arm points over the road
        lamps.push([x, z, Math.atan2(dz * side, -dx * side) + Math.PI]);
        acc += 32; side = -side;
      }
      acc -= L;
    }
  });
  add('lamp', lamps);
  add('bench', P.bench);
  add('bin', P.bin.map(([x, z]) => [x, z, 0]));
  add('bikepark', P.bikepark.map(([x, z]) => [x, z, 0.3]));
  add('art', P.art.map(([x, z]) => [x, z, 0]));
  add('stop', P.stop.map(([x, z]) => [x, z, nearestAngle(segments, x, z)]));
  add('signal', P.signal.map(([x, z, a]) => [x + Math.cos(a + Math.PI / 2) * 5.5, z + Math.sin(a + Math.PI / 2) * 5.5, -a]));
  return group;
}

function nearestAngle(seg, x, z) {
  let best = 1e9, ang = 0;
  for (let i = 0; i < seg.length; i += 5) {
    const ax = seg[i], az = seg[i + 1], bx = seg[i + 2], bz = seg[i + 3];
    const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / L2));
    const d = (ax + dx * t - x) ** 2 + (az + dz * t - z) ** 2;
    if (d < best) { best = d; ang = -Math.atan2(dz, dx); }
  }
  return ang;
}
