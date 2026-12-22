# Cluj Ride

Ride a bike through the centre of Cluj-Napoca in the browser. The city is generated from open data:
OpenStreetMap for streets, buildings, parks and trees, Copernicus GLO-30 for the terrain.

## Run it

```sh
npm install
npm run dev        # http://localhost:5173
npm run build      # static site in dist/
```

Controls: `W`/`S` pedal and brake, `A`/`D` steer, `C` camera, `M` map (click to ride from anywhere), `R` back on the road.
URL options: `?x=..&z=..&h=..` start position (metres from Piața Unirii, heading in radians), `?auto` skip the start button.

## Rebuild the map

The map files in `public/data/` are generated. To rebuild them (Python 3.12):

```sh
python3 -m venv .venv && .venv/bin/pip install numpy shapely tifffile imagecodecs mapbox-earcut scipy
.venv/bin/python tools/fetch.py   # downloads raw/osm.json (Overpass) and raw/dem.tif (Copernicus)
.venv/bin/python tools/build.py   # writes public/data/city.json and terrain.bin
```

The playable area and origin are in `tools/area.py`; hand-checked landmarks (St. Michael's tower) are in
`LANDMARKS` in `tools/build.py` and drawn by `src/landmarks.js`.

## Layout

| File | What it does |
|---|---|
| `tools/build.py` | OSM + elevation to game data: building heights and roofs (estimated where the map has none), roads, areas, trees, street furniture |
| `src/terrain.js` | ground mesh; a "splat" canvas painted from the map picks lawn, paving or asphalt |
| `src/buildings.js` | merged wall and roof meshes; windows, shop fronts and cornices are drawn in the shader |
| `src/roads.js` | road surfaces, markings, zebra crossings, bike lanes, tram rails |
| `src/trees.js` | ez-tree species, instanced, with a cheap version far away |
| `src/world.js` | sky, sun and shadows, water, street furniture |
| `src/physics.js` | Rapier colliders and the character controller that moves the bike |
| `src/bike.js` | bike and rider model, riding model (pedalling, steering geometry, lean) |
| `src/hud.js` | speed, street name, minimap, full map |

Screenshots without a GPU: `tools/spot.sh name:x,z,heading,cam ...` (runs `tools/exp.py` in the Playwright container on the server).

Credits and licences: `public/credits.html`.
