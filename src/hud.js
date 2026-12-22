// Speed, current street name, the round minimap and the full map (click to ride from there).

const MAP_RES = 1.5; // metres per pixel in the pre-drawn map
const CAR = new Set(['primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link',
  'residential', 'living_street', 'unclassified', 'service', 'pedestrian']);
const TYPE_NAME = { cycleway: 'Bike path', footway: 'Footpath', path: 'Path', steps: 'Steps', pedestrian: 'Pedestrian street', service: 'Service road', living_street: 'Shared street' };

export function drawMap(city) {
  const [x0, z0, x1, z1] = city.bounds;
  const cv = document.createElement('canvas');
  cv.width = Math.ceil((x1 - x0) / MAP_RES); cv.height = Math.ceil((z1 - z0) / MAP_RES);
  const g = cv.getContext('2d');
  const s = 1 / MAP_RES;
  g.setTransform(s, 0, 0, s, -x0 * s, -z0 * s);
  g.fillStyle = '#2b2925'; g.fillRect(x0, z0, x1 - x0, z1 - z0);
  const ring = (p) => { g.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]); g.closePath(); };
  const fill = (a, c) => { g.beginPath(); ring(a.o); for (const h of a.h || []) ring(h); g.fillStyle = c; g.fill('evenodd'); };
  const AC = { grass: '#34462f', park: '#34462f', wood: '#2f4129', pitch: '#3a4d33', water: '#2c4a5e', plaza: '#4a4640', playground: '#4a4640' };
  for (const a of city.areas) if (AC[a.k]) fill(a, AC[a.k]);
  g.lineCap = g.lineJoin = 'round';
  for (const r of city.roads) {
    if (r.t === 'tram') continue;
    g.beginPath(); g.moveTo(r.p[0], r.p[1]);
    for (let i = 2; i < r.p.length; i += 2) g.lineTo(r.p[i], r.p[i + 1]);
    if (CAR.has(r.t)) { g.lineWidth = Math.max(r.w, 4); g.strokeStyle = r.t === 'pedestrian' ? '#6d665b' : '#8f887c'; }
    else if (r.t === 'cycleway') { g.lineWidth = 3; g.strokeStyle = '#c0604a'; }
    else { g.lineWidth = 1.6; g.strokeStyle = '#5f594f'; }
    g.stroke();
    if (r.c && CAR.has(r.t)) { g.lineWidth = 1.6; g.strokeStyle = '#c0604a'; g.stroke(); }
  }
  for (const b of city.buildings) fill(b, '#5d564c');
  return cv;
}

export class Hud {
  constructor(city, segments) {
    this.city = city;
    this.map = drawMap(city);
    this.mini = document.getElementById('minimap').getContext('2d');
    this.speedEl = document.getElementById('speed-n');
    this.streetEl = document.getElementById('street');
    this.lastStreet = null;
    // grid of road segments for the street-name lookup
    this.seg = segments;
    this.grid = new Map();
    for (let i = 0; i < segments.length; i += 5) {
      const minx = Math.min(segments[i], segments[i + 2]), maxx = Math.max(segments[i], segments[i + 2]);
      const minz = Math.min(segments[i + 1], segments[i + 3]), maxz = Math.max(segments[i + 1], segments[i + 3]);
      for (let gx = Math.floor(minx / 25); gx <= Math.floor(maxx / 25); gx++)
        for (let gz = Math.floor(minz / 25); gz <= Math.floor(maxz / 25); gz++) {
          const k = gx * 10000 + gz;
          if (!this.grid.has(k)) this.grid.set(k, []);
          this.grid.get(k).push(i);
        }
    }
    this.t = 0;
  }

  nearestRoad(x, z, maxD = 14) {
    let best = maxD * maxD, bi = -1, bp = null;
    const gx = Math.floor(x / 25), gz = Math.floor(z / 25), S = this.seg;
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const l = this.grid.get((gx + a) * 10000 + gz + b);
      if (!l) continue;
      for (const i of l) {
        const ax = S[i], az = S[i + 1], dx = S[i + 2] - ax, dz = S[i + 3] - az, L2 = dx * dx + dz * dz || 1;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / L2));
        const px = ax + dx * t, pz = az + dz * t, d = (px - x) ** 2 + (pz - z) ** 2;
        const r = this.city.roads[S[i + 4]];
        // prefer named streets a little
        const dd = d * (r.n ? 0.7 : 1);
        if (dd < best) { best = dd; bi = S[i + 4]; bp = [px, pz, Math.atan2(dz, dx)]; }
      }
    }
    return bi < 0 ? null : { road: this.city.roads[bi], p: bp };
  }

  update(dt, bike) {
    this.speedEl.textContent = Math.round(Math.abs(bike.speed) * 3.6);
    this.t += dt;
    if (this.t > 0.25) {
      this.t = 0;
      const n = this.nearestRoad(bike.pos.x, bike.pos.z);
      const name = n ? (n.road.n || TYPE_NAME[n.road.t] || '') : '';
      if (name !== this.lastStreet) { this.streetEl.textContent = name; this.lastStreet = name; }
    }
    this.drawMini(bike);
  }

  drawMini(bike) {
    const g = this.mini, W = g.canvas.width, [x0, z0] = this.city.bounds;
    g.save();
    g.clearRect(0, 0, W, W);
    g.beginPath(); g.arc(W / 2, W / 2, W / 2, 0, Math.PI * 2); g.clip();
    g.fillStyle = '#2b2925'; g.fillRect(0, 0, W, W);
    const k = 0.75 * MAP_RES; // canvas px per map px (shows ~270 m across)
    g.translate(W / 2, W / 2);
    g.rotate(bike.heading);
    g.scale(k, k);
    g.drawImage(this.map, -(bike.pos.x - x0) / MAP_RES, -(bike.pos.z - z0) / MAP_RES);
    g.restore();
    g.fillStyle = '#e0a458';
    g.beginPath(); g.moveTo(W / 2, W / 2 - 9); g.lineTo(W / 2 + 6, W / 2 + 6); g.lineTo(W / 2, W / 2 + 3); g.lineTo(W / 2 - 6, W / 2 + 6); g.closePath(); g.fill();
  }

  openBig(bike, onPick) {
    const wrap = document.getElementById('bigmap'), cv = document.getElementById('bigmap-c');
    cv.width = this.map.width; cv.height = this.map.height;
    const g = cv.getContext('2d');
    g.drawImage(this.map, 0, 0);
    const [x0, z0] = this.city.bounds;
    const px = (bike.pos.x - x0) / MAP_RES, pz = (bike.pos.z - z0) / MAP_RES;
    g.save(); g.translate(px, pz); g.rotate(-bike.heading);
    g.fillStyle = '#e0a458'; g.strokeStyle = '#1b1a18'; g.lineWidth = 3;
    g.beginPath(); g.moveTo(0, -22); g.lineTo(14, 14); g.lineTo(0, 6); g.lineTo(-14, 14); g.closePath(); g.stroke(); g.fill();
    g.restore();
    wrap.hidden = false;
    cv.onclick = (e) => {
      const r = cv.getBoundingClientRect();
      const x = x0 + (e.clientX - r.left) / r.width * cv.width * MAP_RES;
      const z = z0 + (e.clientY - r.top) / r.height * cv.height * MAP_RES;
      wrap.hidden = true;
      onPick(x, z);
    };
  }
}
