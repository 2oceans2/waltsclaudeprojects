"""Cord hardware for the trail clog, printed in the same TPU, no springs, no support.

lock: an oval bead with two cord holes joined by a slit. Squeeze its long ends and the
      slit bows open so the cord slides; let go and it grips.
end : a bell that hides the knot tying the two cord ends together.

  python make_toggles.py OUTDIR [--cord 3.0]
"""
import argparse, os
import numpy as np, trimesh, manifold3d as M
from skimage.measure import marching_cubes

def smax(a, b, k):
    h = np.clip(.5 - .5 * (b - a) / k, 0, 1); return b + (a - b) * h + k * h * (1 - h)

def mesh(fn, half, h, res=.15):
    ax = [np.arange(-s - .553, s + .6 + res, res) for s in half] + [np.arange(-.56, h + .6 + res, res)]
    F = fn(*np.meshgrid(*ax, indexing='ij'))
    F = np.where(np.abs(F) < .03 * res, np.where(F < 0, -.03, .03) * res, F)
    v, f, _, _ = marching_cubes(F.astype(np.float32), 0, spacing=(res,) * 3)
    m = trimesh.Trimesh(v + [a[0] for a in ax], f[:, ::-1])
    if m.volume < 0: m.invert()
    q = M.Manifold(M.Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32))).simplify(.008).to_mesh()
    return trimesh.Trimesh(q.vert_properties[:, :3], q.tri_verts)

def lock(hole, dots, L=25., W=15., H=9.):
    def fn(x, y, z):
        e = np.hypot(x / (L / 2), y / (W / 2)); body = (e - 1) * W / 2
        body = smax(body, np.abs(z - H / 2) - H / 2, 2.2)
        body = np.maximum(body, -z)
        body = np.minimum(body, 9)
        # finger dimples on the long ends, so you know where to squeeze
        body = smax(body, 9.5 - np.hypot(np.abs(x) - L / 2 - 8.3, z - H / 2), .8)
        cords = np.hypot(np.abs(x) - 3.0, y) - hole / 2
        slit = np.maximum(np.abs(y) - .45, np.abs(x) - 7.2)
        relief = np.hypot(np.abs(x) - 7.2, y) - .9          # stops the slit from tearing
        cut = np.minimum(np.minimum(cords, slit), relief)
        # bell-mouthed entries
        cut = np.minimum(cut, np.hypot(np.abs(x) - 3.0, y) - hole / 2 - np.maximum(z - H + .9, .9 - z))
        for i in range(dots):
            body = np.maximum(body, .8 - np.sqrt((x - (i - (dots - 1) / 2) * 2.4) ** 2 + (y + 4.6) ** 2 + (z - H) ** 2))
        return np.maximum(body, -cut)
    return mesh(fn, (L / 2, W / 2), H)

def end(cord, H=25.):
    bore = cord + .7; gap = bore / 2 + .6
    def fn(x, y, z):
        r = np.hypot(x, y)
        R = np.interp(z, [0, 2, 13, H], [6.9, 7.5, 7.2, 5.6])
        R = R + .35 * np.cos(2 * np.pi * z / 2.6) * ((z > 3) & (z < 15))   # grip rings
        body = smax(r - R, z - H, 2.5); body = np.maximum(body, -z)
        knot = np.maximum(r - np.clip(5.3 - np.maximum(z - 13, 0), 0, 9), z - 18.3)   # 45 deg roof
        bores = np.hypot(np.abs(x) - gap, y) - bore / 2
        lip = bores - np.maximum(z - H + .8, 0)
        return np.maximum(body, -np.minimum(knot, np.maximum(lip, 12 - z)))
    return mesh(fn, (8.2, 8.2), H)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--cord', type=float, default=3.0)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); c = a.cord
    plate = []
    # three grips, two of each: 1 dot loose, 2 dots normal, 3 dots tight
    for i, d in enumerate((-.1, -.5, -.9)):
        for j in range(2):
            m = lock(c + d, i + 1); m.apply_translation([i * 31, j * 21, 0]); plate.append(m)
    for j in range(2):
        m = end(c); m.apply_translation([j * 22 + 20, -20, 0]); plate.append(m)
    m = trimesh.util.concatenate(plate)
    f = f'{a.out}/cord_toggles_plate.stl'; m.export(f); b = trimesh.load(f)
    print('toggles: bodies', b.body_count, 'watertight', b.is_watertight, 'size', b.extents.round(1))
