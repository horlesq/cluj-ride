import * as THREE from 'three';
import { tex } from './textures.js';

// Hand-made parts for landmark buildings (listed in tools/build.py LANDMARKS).

const STONE = 0xd6ccb4;

function gothicTower(l) {
  const g = new THREE.Group();
  const stone = new THREE.MeshStandardMaterial({ color: STONE, roughness: 0.9, map: tex('white_plaster_02') });
  const dark = new THREE.MeshStandardMaterial({ color: 0x2a2c2e, roughness: 0.5 });
  const roof = new THREE.MeshStandardMaterial({ color: 0x4f5a5c, roughness: 0.55, metalness: 0.3 });
  const gold = new THREE.MeshStandardMaterial({ color: 0xd4b26a, roughness: 0.3, metalness: 0.9 });
  const add = (geo, mat, x, y, z, ry = 0) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z); m.rotation.y = ry; m.castShadow = m.receiveShadow = true;
    g.add(m); return m;
  };
  const w = l.w, h = l.h, base = l.y - 2;
  // shaft in three stages, slightly stepped in, with corner buttresses
  const stages = [[w, base, base + h * 0.45], [w * 0.92, base + h * 0.45, base + h * 0.78], [w * 0.84, base + h * 0.78, base + h]];
  for (const [sw, y0, y1] of stages) {
    add(new THREE.BoxGeometry(sw, y1 - y0, sw), stone, 0, (y0 + y1) / 2, 0);
    add(new THREE.BoxGeometry(sw + 0.5, 0.5, sw + 0.5), stone, 0, y1, 0); // cornice
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      const b = add(new THREE.BoxGeometry(1.4, y1 - y0 - 1, 1.4), stone, sx * (sw / 2 + 0.2), (y0 + y1) / 2 - 0.5, sz * (sw / 2 + 0.2));
      b.rotation.y = Math.PI / 4;
    }
  }
  // tall pointed openings on each face of the belfry and the middle stage
  for (let f = 0; f < 4; f++) {
    const a = f * Math.PI / 2;
    for (const [y0, y1, ww, sw] of [[base + h * 0.8, base + h * 0.97, 2.2, w * 0.84], [base + h * 0.52, base + h * 0.72, 1.6, w * 0.92], [base + h * 0.2, base + h * 0.36, 1.2, w]]) {
      const hgt = y1 - y0;
      const shape = new THREE.Shape();
      shape.moveTo(-ww / 2, 0); shape.lineTo(ww / 2, 0); shape.lineTo(ww / 2, hgt - ww * 0.8);
      shape.quadraticCurveTo(ww / 2, hgt - ww * 0.2, 0, hgt); shape.quadraticCurveTo(-ww / 2, hgt - ww * 0.2, -ww / 2, hgt - ww * 0.8);
      shape.closePath();
      const geo = new THREE.ShapeGeometry(shape);
      for (const off of [-ww * 0.75, ww * 0.75]) {
        const m = add(geo, dark, 0, y0, 0, a);
        m.translateX(off); m.translateZ(sw / 2 + 0.02);
      }
    }
    // clock faces
    const clock = add(new THREE.CircleGeometry(1.5, 24), new THREE.MeshStandardMaterial({ color: 0xf1ead8, roughness: 0.6 }), 0, base + h * 0.75, 0, a);
    clock.translateZ(w * 0.46 + 0.05);
    const ring = add(new THREE.RingGeometry(1.5, 1.75, 24), gold, 0, base + h * 0.75, 0, a);
    ring.translateZ(w * 0.46 + 0.06);
  }
  // octagonal spire with four corner pinnacles
  const sw = w * 0.84, sy = base + h + 0.25;
  add(new THREE.ConeGeometry(sw * 0.62, l.top - 3 - sy, 8, 1), roof, 0, sy + (l.top - 3 - sy) / 2, 0, Math.PI / 8);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    add(new THREE.ConeGeometry(0.75, 7, 6), stone, sx * sw / 2, sy + 3.5, sz * sw / 2);
  }
  // cross
  add(new THREE.BoxGeometry(0.18, 3, 0.18), gold, 0, l.top - 1.5, 0);
  add(new THREE.BoxGeometry(1.3, 0.18, 0.18), gold, 0, l.top - 0.9, 0);
  g.position.set(l.x, 0, l.z);
  return g;
}

export function buildLandmarks(city) {
  const group = new THREE.Group();
  group.name = 'landmarks';
  const colliders = [];
  for (const l of city.landmarks || []) {
    if (l.type === 'gothic_tower') {
      group.add(gothicTower(l));
      const hw = l.w / 2 + 0.6;
      const c = [[-hw, -hw], [hw, -hw], [hw, hw], [-hw, hw]];
      for (let i = 0; i < 4; i++) {
        const [ax, az] = c[i], [bx, bz] = c[(i + 1) % 4];
        colliders.push(l.x + ax, l.z + az, l.x + bx, l.z + bz, l.y - 3, l.y + l.h);
      }
    }
  }
  return { group, colliders };
}
