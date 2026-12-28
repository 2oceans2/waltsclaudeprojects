"""Vacuum-forming molds (tray + lid) for the assembled bodega ship. Units: mm.
Run: uv run --no-project --with numpy --with scipy --with trimesh --with manifold3d --with networkx python3 make_molds.py"""
import numpy as np, trimesh, manifold3d as m3
from pathlib import Path
from scipy import ndimage as nd
HERE = Path(__file__).resolve().parent
T, CLEAR = 0.25, 0.35          # tray sheet thickness, gap round the ship
TRAY_X, TRAY_Y, TRAY_H = 181.4, 150.0, 18.0
DRAFT, CORNER, FLANGE, BASE = 5.0, 10.0, 12.0, 3.0
FIT, HEADROOM, LID_ROUND = 0.30, 1.5, 5.0
FLOOR = 1.0                    # deepest pocket point above the flange
VENT = 1.0
G = 0.4                        # pocket grid
tan = lambda a: np.tan(np.radians(a))
M = m3.Manifold

def solid(t): return M(m3.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
def rrect(hx, hy, r, z):
    a = np.linspace(0, 2*np.pi, 65)[:-1]
    r = max(r, .5); sx, sy = np.sign(np.cos(a+1e-6)), np.sign(np.sin(a+1e-6))
    return np.c_[sx*(hx-r)+r*np.cos(a), sy*(hy-r)+r*np.sin(a), np.full(64, z)]
def hull(*rings): return M.hull_points(np.vstack(rings).astype(np.float32))
def box(x0, x1, y0, y1, z0, z1): return M.cube([x1-x0, y1-y0, z1-z0]).translate([x0, y0, z0])
def hole(x, y, z0, z1): return M.cylinder(z1-z0, VENT/2, VENT/2, 16).translate([x, y, z0])

def packed_ship():
    """Ship on its side: spire toward +Y of the card, sign facing up at the viewer."""
    s = trimesh.load(HERE.parent/'bodega-ship-assembled-on-stand.stl')
    v = s.vertices.copy()
    s.vertices = np.c_[-v[:, 0], v[:, 2]-(v[:, 2].max()+v[:, 2].min())/2, v[:, 1]-v[:, 1].min()+FLOOR+T]
    return s

def underside(s, xs, ys):
    """Lowest point of the ship above each grid cell."""
    f = np.full((len(ys), len(xs)), 1e3)
    for a, b, c in s.triangles:
        lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
        if lo[2] > TRAY_H+1: continue
        i0, i1 = np.searchsorted(xs, [lo[0]-1e-6, hi[0]+1e-6]); j0, j1 = np.searchsorted(ys, [lo[1]-1e-6, hi[1]+1e-6])
        d = (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if i0 == i1 or j0 == j1 or abs(d) < 1e-9: continue
        X, Y = np.meshgrid(xs[i0:i1], ys[j0:j1])
        u = ((X-a[0])*(c[1]-a[1])-(c[0]-a[0])*(Y-a[1]))/d; w = ((b[0]-a[0])*(Y-a[1])-(X-a[0])*(b[1]-a[1]))/d
        ok = (u > -1e-6) & (w > -1e-6) & (u+w < 1+1e-6)
        z = np.where(ok, a[2]+u*(b[2]-a[2])+w*(c[2]-a[2]), 1e3)
        f[j0:j1, i0:i1] = np.minimum(f[j0:j1, i0:i1], z)
    return f

def widen(f, deg):
    """Clearance all round, then walls leaning out by deg."""
    c = CLEAR+T+G/2; R = c+TRAY_H*tan(deg); n = int(np.ceil(R/G)); k = np.arange(-n, n+1)*G
    d = np.hypot(*np.meshgrid(k, k)); s = np.maximum(d-c, 0)/tan(deg)
    return np.min([np.roll(np.pad(f, n, constant_values=1e3), (j-n, i-n), (0, 1))[n:-n, n:-n]+s[j, i]
                for j in range(2*n+1) for i in range(2*n+1) if d[j, i] <= R+G], axis=0)

def pocket(s):
    xs = np.arange(-88, 88+G/2, G); ys = np.arange(-72.4, 72.4+G/2, G)
    f = nd.minimum_filter(underside(s, xs, ys), 3)-T-.05   # 3x3: allow for the grid between samples
    stand = ys < s.bounds[0][1]+7          # the stand's edge makes a narrow slot, so it gets wider walls
    a, b = f.copy(), f.copy(); a[~stand] = 1e3; b[stand] = 1e3
    p = np.minimum(np.minimum(widen(a, 20), widen(b, 8)), TRAY_H+2)
    r = int(round(2.4/G)); k = np.arange(-r, r+1); disk = np.hypot(*np.meshgrid(k, k)) <= r
    w = 2*r; p = np.minimum(p, nd.grey_opening(np.pad(p, w, constant_values=TRAY_H+2), footprint=disk)[w:-w, w:-w])   # drop ridges too thin to form over
    p[[0, -1]] = TRAY_H+2; p[:, [0, -1]] = TRAY_H+2
    return xs, ys, p

def plug(xs, ys, p):
    ny, nx = p.shape; X, Y = np.meshgrid(xs, ys); top = TRAY_H+3
    V = np.vstack([np.c_[X.ravel(), Y.ravel(), p.ravel()], np.c_[X.ravel(), Y.ravel(), np.full(p.size, top)]])
    I = np.arange(p.size).reshape(ny, nx); a, b, c, d = I[:-1, :-1].ravel(), I[:-1, 1:].ravel(), I[1:, 1:].ravel(), I[1:, :-1].ravel()
    N = p.size; F = [np.c_[a, c, b], np.c_[a, d, c], np.c_[a, b, c]+N, np.c_[a, c, d]+N]
    e = np.r_[I[0, :-1], I[:-1, -1], I[-1, :0:-1], I[:0:-1, 0]]; g = np.roll(e, -1)
    F += [np.c_[e, g, g+N], np.c_[e, g+N, e+N]]
    return solid(trimesh.Trimesh(V, np.vstack(F), process=False)).simplify(0.01)

def foot_vents(hx, hy):
    """Vents along the foot of the walls, where the sheet seals last."""
    o = VENT/2+.3; P = []
    for x in np.linspace(-hx+CORNER+3, hx-CORNER-3, 8): P += [(x, hy+o), (x, -hy-o)]
    for y in np.linspace(-hy+CORNER+3, hy-CORNER-3, 7): P += [(hx+o, y), (-hx-o, y)]
    q = (CORNER+o)*np.sqrt(.5)
    return P+[(i*(hx-CORNER+q), j*(hy-CORNER+q)) for i in (1, -1) for j in (1, -1)]

def main():
    s = packed_ship(); ship = solid(s)
    hx, hy = TRAY_X/2+TRAY_H*tan(DRAFT), TRAY_Y/2+TRAY_H*tan(DRAFT)      # slab at the flange
    fx, fy = hx+FLANGE, hy+FLANGE
    plate = hull(rrect(fx, fy, CORNER+FLANGE, -BASE), rrect(fx, fy, CORNER+FLANGE, 0))
    slab = hull(rrect(hx, hy, CORNER, -.5), rrect(hx, hy, CORNER, 0), rrect(TRAY_X/2, TRAY_Y/2, CORNER, TRAY_H))
    xs, ys, p = pocket(s); tray = plate+slab-plug(xs, ys, p)
    # pocket vents: spread along the inner corners of the pocket floor
    q = np.minimum(p, TRAY_H); near = nd.maximum_filter(q, 7)-q; flat = nd.maximum_filter(q, 3)-nd.minimum_filter(q, 3)
    J, I = np.where((near > 1.5) & (flat < .3) & (q < TRAY_H-2.5)); C = np.c_[xs[I], ys[J]]
    vents = []
    if len(C):
        d = np.full(len(C), 1e9); k = int(np.argmin(q[J, I]))
        while len(vents) < 28:
            vents.append(tuple(C[k])); d = np.minimum(d, np.hypot(*(C-C[k]).T)); k = int(np.argmax(d))
            if d[k] < 16: break
    cut = []; o = VENT/2+.3; z0, z1 = -BASE-1, -BASE+1.5
    for x, y in foot_vents(hx, hy): cut.append(hole(x, y, -BASE-1, .5))
    for x0, x1, y0, y1 in ((-hx-2, hx+2, hy-.2, hy+1.8), (-hx-2, hx+2, -hy-1.8, -hy+.2), (hx-.2, hx+1.8, -hy-2, hy+2), (-hx-1.8, -hx+.2, -hy-2, hy+2)):
        cut.append(box(x0, x1, y0, y1, z0, z1))
    for x, y in vents: cut += [hole(x, y, -BASE-1, TRAY_H), box(x-1, x+1, -hy-1, max(y+1, -hy), z0, z1)]
    tray = tray-M.batch_boolean(cut, m3.OpType.Add)

    # lid: nests over the formed tray, then carries on up past the ship
    g = T+FIT; top = s.bounds[1][2]+HEADROOM-T; lx, ly = hx+g, hy+g
    rings = [rrect(lx, ly, CORNER+g, -.5), rrect(lx, ly, CORNER+g, 0)]
    for a in np.radians(np.linspace(0, 90, 10)):
        z = top-LID_ROUND+LID_ROUND*np.sin(a); i = z*tan(DRAFT)+LID_ROUND*(1-np.cos(a))
        rings.append(rrect(lx-i, ly-i, CORNER+g-LID_ROUND*(1-np.cos(a)), z))
    body = hull(*rings); wall = 9.0; r0 = 20.0; up = ly-wall-4
    cavity = hull(rrect(lx-wall, ly-wall, 6, -BASE-1), rrect(lx-wall-r0*tan(DRAFT), ly-wall-r0*tan(DRAFT), 6, r0),
                  rrect(lx-wall-up, 4, 4, r0+up-r0*tan(DRAFT)))
    lcut = []
    for x, y in foot_vents(lx, ly):
        lcut.append(hole(x, y, -BASE-1, .5))
        n = np.array([np.clip(x, -lx+wall+8, lx-wall-8), np.clip(y, -ly+wall+8, ly-wall-8)]); d = n-[x, y]; L = np.hypot(*d)
        lcut.append(box(-.5, L, -1, 1, z0, z1).rotate([0, 0, np.degrees(np.arctan2(d[1], d[0]))]).translate([x, y, 0]))
    lid = plate+body-cavity-M.batch_boolean(lcut, m3.OpType.Add)

    out = {}
    for name, m in (('tray-mold', tray), ('lid-mold', lid)):
        me = m.translate([0, 0, BASE]).to_mesh(); t = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], me.tri_verts); t.export(HERE/f'{name}.stl')
        t = trimesh.load(HERE/f'{name}.stl'); out[name] = t
        print(name, 'watertight', t.is_watertight, 'pieces', len(m.decompose()), 'tris', len(t.faces), 'size', t.extents.round(1), 'cm3', round(t.volume/1000))
    print('pocket vents', len(vents), '| lid height', round(top, 1))
    # checks: formed plastic against ship, and tray against lid
    print('ship hits tray mold, mm3:', round((ship ^ tray).volume(), 3))
    lidin = body.translate([0, 0, T])
    print('ship outside lid, mm3:', round((ship-lidin).volume(), 3), '| least ship-to-lid gap', round((ship.min_gap(M.cube([600, 600, 600], True)-lidin, 20)), 2))
    print('least ship-to-tray-mold gap', round(ship.min_gap(tray, 5), 3), '(sheet is', T, ')')
    print('tray slab to lid gap', round(slab.trim_by_plane([0, 0, 1], .3).min_gap(M.cube([600, 600, 600], True)-lidin, 5), 3))
    # how far the sheet stretches over the lid, on average
    a = body.trim_by_plane([0, 0, 1], .01).surface_area()-(4*lx*ly); fl = 4*fx*fy
    print('lid sheet stretch x', round((a+fl-4*lx*ly)/fl, 2))
    return s, q, xs, ys, np.array(vents), out, lidin

if __name__ == '__main__': main()
