# Reads CMU BVH files and retargets them to the MakeHuman "cmu_mb" skeleton (same bone names), as looping clips.
import numpy as np, math
def rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a); o, z = np.ones_like(a), np.zeros_like(a)
    m = {'X': [[o, z, z], [z, c, -s], [z, s, c]], 'Y': [[c, z, s], [z, o, z], [-s, z, c]], 'Z': [[c, -s, z], [s, c, z], [z, z, o]]}[axis]
    return np.moveaxis(np.array(m), -1, 0)
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)   # BVH (y up, facing +z) -> Blender (z up, facing -y)
class Bvh:
    def __init__(self, path):
        L = open(path).read().split('\n'); self.names, self.parent, self.off, ch, st = [], [], [], [], []
        i = 0; end = False
        while not L[i].startswith('MOTION'):
            t = L[i].split(); i += 1
            if not t: continue
            if t[0] in ('ROOT', 'JOINT'): self.names.append(t[1]); self.parent.append(st[-1] if st else -1); self.off.append(None); ch.append(None)
            elif t[0] == 'End': end = True
            elif t[0] == '{': st.append(-9 if end else len(self.names) - 1)
            elif t[0] == '}': st.pop(); end = False
            elif t[0] == 'OFFSET' and not end: self.off[-1] = np.array(t[1:4], float)
            elif t[0] == 'CHANNELS': ch[len(self.names) - 1] = t[2:]
        n = int(L[i + 1].split()[1]); self.dt = float(L[i + 2].split()[2]); D = np.array([list(map(float, l.split())) for l in L[i + 3:i + 3 + n]]); self.n = n
        k = 0; self.R = np.zeros((n, len(self.names), 3, 3)); self.P = np.zeros((n, len(self.names), 3))
        for j, c in enumerate(ch):
            M = np.repeat(np.eye(3)[None], n, 0); pos = self.off[j][None].repeat(n, 0)
            for name in c:
                v = D[:, k]; k += 1
                if name.endswith('position'): pos = pos.copy(); pos[:, 'XYZ'.index(name[0])] = v
                else: M = M @ rot(name[0], v)
            p = self.parent[j]
            if p < 0: self.R[:, j] = M; self.P[:, j] = pos
            else: self.R[:, j] = self.R[:, p] @ M; self.P[:, j] = self.P[:, p] + np.einsum('nij,nj->ni', self.R[:, p], pos)
        self.R = C @ self.R @ C.T; self.P = self.P @ C.T; self.off = [o @ C.T for o in self.off]; self.ix = {n: i for i, n in enumerate(self.names)}
    def leg(self): return sum(np.linalg.norm(self.off[self.ix[n]]) for n in ('LeftLeg', 'LeftFoot'))

def slerp_mat(A, B, t):
    M = A * (1 - t) + B * t; U, _, V = np.linalg.svd(M); return U @ V     # fine for nearby rotations
def align(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)
KEY = ['LeftFoot', 'RightFoot', 'LeftLeg', 'RightLeg', 'LeftHand', 'RightHand', 'LeftForeArm', 'RightForeArm', 'Head', 'Spine1']
def loop(b, frames, kind, lo, hi, min_t=0):
    """Finds the best loop of lo..hi seconds and resamples it. Returns rotations (frames, joints, 3, 3), hip offsets, speed, seconds."""
    hips = b.P[:, 0]; rel = np.stack([b.P[:, b.ix[k]] - hips for k in KEY], 1)
    if kind == 'walk':   # turn everything so that the walking direction is -y
        d = hips[-1] - hips[0]; a = math.atan2(d[0], -d[1]); Z = np.array([[math.cos(-a), -math.sin(-a), 0], [math.sin(-a), math.cos(-a), 0], [0, 0, 1]])
    else: Z = np.eye(3)
    best = None; blend = .12 if kind == 'walk' else .5; bl = int(blend / b.dt); a0 = int(max(.25, min_t) / b.dt)
    for s in range(a0, b.n - int(lo / b.dt) - bl, 6):
        for e in range(s + int(lo / b.dt), min(b.n - bl, s + int(hi / b.dt)), 4 if kind == 'walk' else 24):
            c = np.abs(rel[s] - rel[e]).mean() + np.abs(rel[s + bl // 2] - rel[e + bl // 2]).mean()
            if kind == 'idle': c += .25 * np.linalg.norm(hips[s:e] - hips[s], axis=1).max() + .3 * abs(math.atan2(*(b.R[s, 0] @ [0, -1, 0])[:2]) - math.atan2(*(b.R[e, 0] @ [0, -1, 0])[:2]))
            if best is None or c < best[0]: best = (c, s, e)
    c, s, e = best; T = (e - s) * b.dt; vel = (hips[e] - hips[s]) / T; R, H = [], []
    if kind == 'idle': f = b.R[s:e, 0] @ np.array([0, -1, 0]); f = f.mean(0); a = math.atan2(f[0], -f[1]); Z = np.array([[math.cos(-a), -math.sin(-a), 0], [math.sin(-a), math.cos(-a), 0], [0, 0, 1]])
    for i in range(frames):
        t = i / frames * (e - s); k = int(s + t); r = b.R[k].copy(); h = hips[k] - hips[s] - vel * t * b.dt; w = t / bl
        if w < 1:    # crossfade the start with what follows the end of the loop
            k2 = int(e + t); w = w * w * (3 - 2 * w); h2 = hips[k2] - hips[e] - vel * t * b.dt; r = np.stack([slerp_mat(b.R[k2, j], r[j], w) for j in range(len(r))]); h = h2 * (1 - w) + h * w
        R.append(Z @ r); H.append(Z @ (h + np.array([0, 0, hips[s:e, 2].mean() if False else hips[s][2]])))
    H = np.array(H); H[:, :2] -= H[:, :2].mean(0); return np.array(R), H, np.linalg.norm(vel[:2]), T, c
ALIGN = {'LeftUpLeg', 'LeftLeg', 'RightUpLeg', 'RightLeg', 'LeftArm', 'LeftForeArm', 'RightArm', 'RightForeArm', 'LeftFoot', 'RightFoot'}
CHILD = {'LeftUpLeg': 'LeftLeg', 'LeftLeg': 'LeftFoot', 'LeftFoot': 'LeftToeBase', 'LeftArm': 'LeftForeArm', 'LeftForeArm': 'LeftHand'}
CHILD.update({k.replace('Left', 'Right'): v.replace('Left', 'Right') for k, v in list(CHILD.items())})
def retarget(rig, b, R, H):
    """-> skinning matrices (frames, bones, 4, 4) in Blender space for the rig's bones, in rig.data.bones order."""
    bones = list(rig.data.bones); ix = {x.name: i for i, x in enumerate(bones)}; F = len(R)
    head = np.array([x.head_local for x in bones]); rest = np.array([np.array(x.matrix_local)[:3, :3] for x in bones])
    leg = lambda: sum(np.linalg.norm(head[ix[n]] - head[ix[m]]) for n, m in (('LeftLeg', 'LeftUpLeg'), ('LeftFoot', 'LeftLeg')))
    sc = leg() / b.leg(); W = np.zeros((F, len(bones), 3, 3)); P = np.zeros((F, len(bones), 3)); A = {}
    for n in ALIGN: A[n] = align(head[ix[CHILD[n]]] - head[ix[n]], b.off[b.ix[CHILD[n]]])
    lim = {'LeftHand': 'LeftForeArm', 'RightHand': 'RightForeArm', 'LeftToeBase': 'LeftFoot', 'RightToeBase': 'RightFoot'}
    alias = {'LeftHandFinger1': 'LeftHandIndex1', 'RightHandFinger1': 'RightHandIndex1'}
    for i, x in enumerate(bones):
        n = x.name; p = ix[x.parent.name] if x.parent else -1; src = lim.get(n, alias.get(n, n))
        if any(k in n for k in ('Finger', 'Thumb')): W[:, i] = W[:, p]                     # hands move as one piece
        elif n in lim: W[:, i] = R[:, b.ix[n]] @ (A[lim[n]] if 'Hand' in n else A[lim[n]])
        else: W[:, i] = R[:, b.ix[src]] @ A.get(n, np.eye(3))
        P[:, i] = P[:, p] + np.einsum('nij,j->ni', W[:, p], head[i] - head[p]) if p >= 0 else H * sc + 0
    M = np.zeros((F, len(bones), 4, 4)); M[:, :, 3, 3] = 1; M[:, :, :3, :3] = W; M[:, :, :3, 3] = P - np.einsum('nbij,bj->nbi', W, head)
    # keep the feet on the ground
    lows = np.minimum(P[:, ix['LeftToeBase'], 2], P[:, ix['RightToeBase'], 2]); M[:, :, 2, 3] -= (np.sort(lows)[: max(1, F // 2)].mean() - head[ix['LeftToeBase'], 2]); return M, sc
