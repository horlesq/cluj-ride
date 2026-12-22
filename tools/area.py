# The playable area: all main neighbourhoods of Cluj-Napoca, from Manastur and Grigorescu to Someseni and Borhanci.
# Local metres: x east, z south, (0, 0) = ORIGIN = Piata Unirii by St. Michael's. The map is cut into square tiles of TILE metres;
# tile (i, j) covers x i*TILE..(i+1)*TILE, z j*TILE..(j+1)*TILE.
import math
ORIGIN = (46.76985, 23.58950)  # lat, lon
TILE = 560
I0, I1, J0, J1 = -9, 12, -6, 7   # first tile, one past the last
_kz = 6378137.0 * math.pi / 180; _kx = _kz * math.cos(math.radians(ORIGIN[0]))
BBOX = (ORIGIN[0] - J1 * TILE / _kz, ORIGIN[1] + I0 * TILE / _kx, ORIGIN[0] - J0 * TILE / _kz, ORIGIN[1] + I1 * TILE / _kx)  # south, west, north, east
