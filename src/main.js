import * as THREE from 'three';
import { loadCity } from './data.js';
import { setAnisotropy, waitForTextures } from './textures.js';
import { buildTerrain } from './terrain.js';
import { buildBuildings } from './buildings.js';
import { buildRoads } from './roads.js';
import { buildSky, buildWater, buildProps } from './world.js';
import { buildTrees } from './trees.js';
import { createPhysics } from './physics.js';
import { Bike } from './bike.js';
import { Hud } from './hud.js';
import { buildLandmarks } from './landmarks.js';

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const setLoad = (f, text) => { $('load-bar').style.width = `${Math.round(f * 100)}%`; if (text) $('load-text').textContent = text; };
const frame = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));

const START = { x: -18, z: 52, heading: 0 }; // Piața Unirii, south side, facing St. Michael's

async function main() {
  const canvas = $('view');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  setAnisotropy(renderer.capabilities.getMaxAnisotropy());

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.1, 4000);

  const city = await loadCity((f) => setLoad(f * 0.5, 'Loading the map…'));
  setLoad(0.5, 'Building the streets…'); await frame();
  const sky = buildSky(scene, renderer);
  const terrain = buildTerrain(city);
  scene.add(terrain.mesh);
  const roads = buildRoads(city);
  scene.add(roads.group);
  setLoad(0.6, 'Building 6,456 houses…'); await frame();
  const buildings = buildBuildings(city);
  scene.add(buildings.group);
  const landmarks = buildLandmarks(city);
  scene.add(landmarks.group);
  const water = buildWater(city);
  scene.add(water.mesh);
  scene.add(buildProps(city, roads.segments));
  setLoad(0.72, 'Growing the trees…'); await frame();
  const trees = buildTrees(city, scene);
  setLoad(0.85, 'Pumping the tyres…'); await frame();
  const physics = await createPhysics(city, new Float32Array([...buildings.colliders, ...landmarks.colliders]));
  const bike = new Bike(scene);
  const hud = new Hud(city, roads.segments);
  await waitForTextures();

  const place = (x, z, heading) => {
    const n = hud.nearestRoad(x, z, 80);
    if (n) { x = n.p[0]; z = n.p[1]; }
    const y = city.ground.at(x, z) + (n && n.road.b ? 6 : 0);
    physics.place(x, y + 0.6, z);
    bike.pos.set(x, y, z);
    if (heading !== undefined) bike.heading = heading;
    bike.speed = 0; bike.vy = 0;
  };
  place(START.x, START.z, START.heading);
  if (params.has('x')) place(+params.get('x'), +params.get('z'), +(params.get('h') || 0));

  // input
  const keys = {};
  const input = { pedal: false, brake: false, left: false, right: false };
  const KEYMAP = { KeyW: 'pedal', ArrowUp: 'pedal', KeyS: 'brake', ArrowDown: 'brake', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right' };
  let camMode = 0, mapOpen = false;
  addEventListener('keydown', (e) => {
    if (KEYMAP[e.code]) { keys[KEYMAP[e.code]] = true; e.preventDefault(); }
    if (e.code === 'KeyC') camMode = (camMode + 1) % 2;
    if (e.code === 'KeyR') { const n = hud.nearestRoad(bike.pos.x, bike.pos.z, 200); if (n) place(n.p[0], n.p[1], -n.p[2] - Math.PI / 2); }
    if (e.code === 'KeyM') {
      mapOpen = !mapOpen;
      if (mapOpen) hud.openBig(bike, (x, z) => { mapOpen = false; place(x, z); });
      else $('bigmap').hidden = true;
    }
  });
  addEventListener('keyup', (e) => { if (KEYMAP[e.code]) keys[KEYMAP[e.code]] = false; });
  for (const b of document.querySelectorAll('#touch button')) {
    const k = b.dataset.k;
    const on = (e) => { keys[k] = true; e.preventDefault(); }, off = (e) => { keys[k] = false; e.preventDefault(); };
    b.addEventListener('pointerdown', on); b.addEventListener('pointerup', off); b.addEventListener('pointerleave', off); b.addEventListener('pointercancel', off);
  }

  addEventListener('resize', () => {
    renderer.setSize(innerWidth, innerHeight);
    camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  });

  // chase camera
  const camPos = new THREE.Vector3(), camLook = new THREE.Vector3();
  const updateCamera = (dt, snap) => {
    const f = bike.forward;
    const head = bike.pos.clone().add(new THREE.Vector3(0, 1.55, 0));
    let want, look;
    if (camMode === 0) {
      want = bike.pos.clone().addScaledVector(f, -5.2).add(new THREE.Vector3(0, 2.4, 0));
      look = bike.pos.clone().addScaledVector(f, 3).add(new THREE.Vector3(0, 1.1, 0));
      // keep the camera out of walls
      const dir = want.clone().sub(head); const L = dir.length(); dir.normalize();
      const hit = physics.ray(head, dir, L);
      if (hit < L) want = head.clone().addScaledVector(dir, Math.max(0.6, hit - 0.3));
      const gy = city.ground.at(want.x, want.z) + 0.5;
      if (want.y < gy) want.y = gy;
    } else {
      want = head.clone().addScaledVector(f, 0.05).add(new THREE.Vector3(0, 0.08, 0));
      look = head.clone().addScaledVector(f, 10).add(new THREE.Vector3(0, -0.6, 0));
    }
    const k = snap ? 1 : 1 - Math.exp(-dt * (camMode === 0 ? 6 : 20));
    camPos.lerp(want, k); camLook.lerp(look, k);
    if (snap) { camPos.copy(want); camLook.copy(look); }
    camera.position.copy(camPos);
    camera.up.set(0, 1, 0);
    if (camMode === 1) camera.up.set(Math.sin(bike.leanA) * Math.cos(bike.heading) * -1, 1, Math.sin(bike.leanA) * Math.sin(bike.heading)).normalize();
    camera.lookAt(camLook);
    bike.rider.visible = camMode === 0;
  };

  $('loading').querySelector('#load-text').textContent = 'Ready.';
  setLoad(1);
  const go = () => { $('loading').hidden = true; $('hud').hidden = false; };
  if (params.has('auto')) go(); else { $('start').hidden = false; $('start').onclick = go; }

  const clock = new THREE.Clock();
  let acc = 0, time = 0, first = true;
  const STEP = 1 / 60;
  const demo = params.get('demo');
  const still = params.has('still'); // screenshot helper: ride forward on its own
  renderer.setAnimationLoop(() => {
    const dt = Math.min(clock.getDelta(), 0.1);
    time += dt;
    Object.assign(input, keys);
    if (demo) input.pedal = true;
    acc += dt;
    while (acc >= STEP) {
      acc -= STEP;
      const f = bike.forward;
      const ahead = city.ground.at(bike.pos.x + f.x * 1.5, bike.pos.z + f.z * 1.5), behind = city.ground.at(bike.pos.x - f.x * 1.5, bike.pos.z - f.z * 1.5);
      const slope = (ahead - behind) / 3;
      const d = bike.step(STEP, input, slope);
      bike.vy = Math.max(bike.vy - 9.81 * STEP, -20);
      const want = Math.hypot(d.x, d.z);
      const r = physics.move(d.x, bike.vy * STEP, d.z);
      if (r.grounded) bike.vy = -0.5;
      const got = Math.hypot(r.mv.x, r.mv.z);
      if (want > 0.02 && got < want * 0.5 && Math.abs(bike.speed) > 1.5) bike.speed *= 0.55; // hit a wall
      const p = physics.feet();
      bike.pos.set(p.x, p.y, p.z);
      if (bike.pos.y < city.terrain.min - 20) place(START.x, START.z, 0);
    }
    const f = bike.forward;
    const fy = city.ground.at(bike.pos.x + f.x * 0.53, bike.pos.z + f.z * 0.53), ry = city.ground.at(bike.pos.x - f.x * 0.52, bike.pos.z - f.z * 0.52);
    bike.sync(Math.atan2(fy - ry, 1.05), dt);
    updateCamera(dt, first);
    first = false;
    sky.follow(bike.pos);
    trees.update(camera.position, time);
    water.update(time);
    hud.update(dt, bike);
    if (!still) renderer.render(scene, camera);
  });
  window.__ride = {
    bike, camera, scene, renderer, place, setCam: (m) => { camMode = m; },
    // screenshot helper (?still): settle the simulation, then draw one frame
    renderOnce(steps = 60) {
      for (let i = 0; i < steps; i++) { updateCamera(1 / 30, i === 0); trees.update(camera.position, time); }
      sky.follow(bike.pos);
      const t0 = performance.now();
      renderer.render(scene, camera);
      renderer.getContext().finish();
      const r = renderer.info.render;
      return { ms: Math.round(performance.now() - t0), calls: r.calls, tris: r.triangles };
    },
  };
}

main().catch((e) => {
  console.error(e);
  $('load-text').textContent = 'Something went wrong: ' + e.message;
});
