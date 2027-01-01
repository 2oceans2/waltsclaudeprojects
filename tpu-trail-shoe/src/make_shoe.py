"""Ventilated TPU trail clog, US men's 10 (EU 43, 280 mm insole), for a 256 mm bed.

The shoe is one signed-distance field, meshed once:
  foot cavity (last) -> shell + sole -> holes, pods, tread, eyelets, collar.

Axes of the RIGHT shoe, mm: +X toe, +Y medial (big toe side), +Z up, ground z=0,
x=0 is the back of the insole. The left shoe is its mirror.

  python make_shoe.py OUTDIR [--res 0.5]
"""
import argparse, os
import numpy as np
import skfmm
import trimesh
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import zoom, map_coordinates, gaussian_filter, label
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

INSOLE = 280.0          # size chart: US 10 = 28 cm
EYELET = 5.4            # bungee eyelets along the throat, diameter
CORD_TUNNEL = 4.6       # bungee tunnels through the side lugs, diameter
# ------------------------------------------------------------ foot outline
# insole edge, counter-clockwise from the heel: lateral (-y) forward, medial back
OUTLINE = np.array([
    (0, 0), (5, -18), (18, -30), (38, -34.5), (70, -35), (105, -37), (140, -43),
    (172, -49), (200, -50), (226, -45), (248, -34), (266, -18), (277, 0), (280, 12),
    (277, 24), (267, 35), (248, 43), (224, 47.5), (200, 48), (175, 43), (145, 34),
    (112, 29.5), (75, 31), (38, 33), (18, 29), (5, 18)], float)

def curve(*pts):
    a = np.array(pts, float)
    return PchipInterpolator(a[:, 0], a[:, 1], extrapolate=False), a

def ev(c, x):
    f, a = c
    return f(np.clip(x, a[0, 0], a[-1, 0]))

FOOTBED = curve((0, 27), (40, 25), (110, 23.5), (190, 19), (235, 18.5), (262, 21.5), (280, 27))
CEIL    = curve((0, 92), (60, 104), (110, 112), (140, 109), (165, 97), (190, 84),
                (215, 72), (240, 62.5), (262, 56), (285, 52))       # inside top of the foot
COLLAR  = curve((-15, 117), (8, 113), (26, 103), (48, 85), (72, 76.5), (92, 82),
                (112, 103), (130, 116), (146, 119), (165, 117), (300, 117))
# foxing line, waving over the pods (read off the side photo)
SOLE_TOP= curve((-12, 45), (4, 44), (16, 37), (31, 34), (66, 40.5), (106, 31), (138, 37), (176, 25.5),
                (206, 29.5), (238, 25.5), (262, 31), (278, 40), (292, 47))
SPRING  = curve((210, 0), (228, .8), (243, 3), (263, 8), (274, 12.5), (284, 18), (292, 25))  # toe spring
CENTER  = curve((0, 0), (60, -1), (140, -4), (200, -1), (250, 5), (285, 10))

def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def outline_pts(n=4000):
    p = np.vstack([OUTLINE, OUTLINE[:1]])
    t = np.r_[0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(p, axis=0), axis=1)))]
    cs = CubicSpline(t, p, bc_type='periodic')
    q = cs(np.linspace(0, t[-1], n, endpoint=False))
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    return q, s

def plan_distance(X, Y):
    """signed distance to the insole outline, negative inside; also arclength"""
    from matplotlib.path import Path
    q, s = outline_pts()
    P = np.c_[X.ravel(), Y.ravel()]
    d, i = cKDTree(q).query(P)
    ins = Path(q).contains_points(P)
    return np.where(ins, -d, d).reshape(X.shape), s[i].reshape(X.shape), s[-1]

# ------------------------------------------------------------ build
def build(res):
    lo, hi = np.array([-20., -66., -3.]), np.array([300., 64., 128.])
    # ---- coarse exact distance to the last
    cr = 1.0
    gx, gy, gz = [np.arange(lo[i], hi[i] + cr, cr) for i in range(3)]
    X, Y, Z = np.meshgrid(gx, gy, gz, indexing='ij')
    D2, _, _ = plan_distance(X[:, :, 0], Y[:, :, 0]); D2 = D2[:, :, None]
    zf = ev(FOOTBED, gx)[:, None, None]
    ce = ev(CEIL, gx)[:, None, None]
    h = Z - zf
    # walls: tuck in at the footbed edge, belly out 2.5 mm at 15 mm height
    belly = 2.5 * np.exp(-((h - 16) / 14) ** 2)
    hw = np.maximum(-D2.min(axis=1, keepdims=True), 8)
    q = np.clip(1 + D2 / np.minimum(hw, 46), 0, 1.3)
    low = 22 - 9 * sstep(225, 275, X)
    roof = zf + low + (ce - zf - low) * np.sqrt(np.clip(1 - q ** (2.1 - .35 * sstep(215, 265, X)), 0, 1))
    foot = np.maximum(D2 - belly, (Z - roof) * .75)
    # leg: ellipse around the ankle, leaning in at the achilles
    cxa = 65 + .03 * (Z - 60)
    ax = 60 - 7 * sstep(50, 100, Z); ay = 36.0
    r = np.sqrt(((X - cxa) / ax) ** 2 + ((Y + 1) / ay) ** 2)
    leg = (r - 1) * ay
    leg = np.maximum(leg, 45 - Z)
    last = smin(foot, leg, 12)
    # rounded footbed edge + medial arch support
    arch = 7 * np.exp(-((X - 112) / 34) ** 2) * sstep(4, 30, Y)
    cup = 5 * np.clip(1 + D2 / 13, 0, 1.5) ** 2
    last = smax(last, (zf + cup + arch) - Z, 3)
    last = gaussian_filter(last, 1.5)
    dist = skfmm.distance(last, dx=cr)
    del X, Y, Z, last, foot, leg, r, roof, q, belly, h

    # ---- fine grid
    base = lo + res * np.array([.37, .41, .43])     # keep flat faces off the sample planes
    fx, fy, fz = [np.arange(base[i], hi[i] - res, res) for i in range(3)]
    shp = (len(fx), len(fy), len(fz))
    d = np.empty(shp, np.float32)
    cy = ((fy - lo[1]) / cr)[:, None] * np.ones(len(fz)); cz = np.ones(len(fy))[:, None] * ((fz - lo[2]) / cr)
    from scipy.ndimage import spline_filter
    spl = spline_filter(dist, order=3, output=np.float32)
    for i, x in enumerate(fx):
        d[i] = map_coordinates(spl, [np.full_like(cy, (x - lo[0]) / cr), cy, cz], order=3,
                               prefilter=False, mode='nearest')
    PX, PY = np.meshgrid(fx, fy, indexing='ij')
    P2, S2, Stot = plan_distance(PX, PY)

    def sample(p):           # distance to the last at points
        return map_coordinates(dist, ((np.asarray(p) - lo) / cr).T, order=1, mode='nearest')
    def grad(p, e=1.5):
        g = np.array([(sample(p + e * np.eye(3)[k]) - sample(p - e * np.eye(3)[k])) for k in range(3)]).T
        return g / np.linalg.norm(g, axis=1, keepdims=True)
    def surf(x, ang, off=3.5):
        """point on the shell at station x, angle from vertical (+ = medial)"""
        c = np.array([x, float(ev(CENTER, x)), 48. if x < 215 else 48 - (x - 215) * .16])
        u = np.array([0, np.sin(ang), np.cos(ang)])
        t = np.linspace(0, 95, 400); v = sample(c + t[:, None] * u) - off
        k = np.argmax(v > 0)
        return c + t[k] * u if k else None

    # ---- upper holes: staggered rows that follow the foot lengthwise
    holes = []              # centre, long axis, cross axis, normal, a, b
    def add(p, a, b, store=holes, lengthwise=np.array([1., 0, 0])):
        n = grad(p[None])[0]
        l = lengthwise - n * (lengthwise @ n); l /= np.linalg.norm(l)
        store.append((p, l, np.cross(n, l), n, a, b))
    N_ROWS = 7
    for side in (1, -1):
        for row in range(N_ROWS):
            for k in range(8):
                x = 114 + 26 * (k + .5 * (row % 2))
                if x > 251: continue
                # arclength from the sole line up to the centre line, split into rows
                angs = np.radians(np.linspace(125, 0, 260)) * side
                pts = [surf(x, a) for a in angs]
                pts = np.array([p for p in pts if p is not None and p[2] > float(ev(SOLE_TOP, x)) + 2])
                s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
                pitch = s[-1] / N_ROWS
                p = pts[np.argmin(np.abs(s - pitch * (row + .78 - .28 * row / (N_ROWS - 1))))]
                b = np.clip(pitch * .335, 2.5, 5.2)
                half = throat_half(x)
                if half and abs(p[1] - float(ev(CENTER, x))) < half + 11 + b: continue
                if x > T_END - 1 and x < T_END + 12 and abs(p[1] - float(ev(CENTER, x))) < 11: continue
                if p[2] > float(ev(COLLAR, x)) - 9 - b: continue
                if x < 124 and p[2] > 50: continue
                if (x - 78) ** 2 / 46 ** 2 + (p[2] - 48) ** 2 / 20 ** 2 < 1: continue
                add(p, np.clip(10.6 - .026 * (x - 112), 6.5, 10.6), b)
    # drop any hole that crowds another, or the lace lugs / eyelets
    lugs, eyes = [], []
    for side in (1, -1):
        for x, a in ((128, 99), (178, 109)):
            add(surf(x, np.radians(a) * side), 15, 8.5, lugs)
        for x in (143, 166, 189, 210):
            yy = float(ev(CENTER, x)) + side * (throat_half(x) + 8.5)
            angs = np.radians(np.linspace(0, 80, 300)) * side
            pts = np.array([surf(x, a) for a in angs])
            add(pts[np.argmin(np.abs(pts[:, 1] - yy))], EYELET / 2, EYELET / 2, eyes)
    keep = []; cords = [(e[0], e[3], 9) for e in eyes] + [(e[0] + 4.9 * e[3], e[1], 21) for e in lugs]
    build.cords = [[list(map(float, p)), list(map(float, a)), l] for p, a, l in cords]
    for h_ in holes:
        ok = all(np.linalg.norm(h_[0] - e[0]) > 10.5 for e in eyes) and \
             all(np.hypot(((h_[0]-e[0])@e[1])/(h_[4]+14.5), ((h_[0]-e[0])@e[2])/(h_[5]+8.5)) > 1 or np.linalg.norm(h_[0]-e[0]) > 34 for e in lugs)
        for o in keep:
            v = h_[0] - o[0]
            if np.linalg.norm(v) > 30 or h_[3] @ o[3] < .3: continue
            if np.hypot((v @ o[1]) / (h_[4] + o[4] + .5), (v @ o[2]) / (h_[5] + o[5] + .8)) < 1: ok = False
        if ok: keep.append(h_)
    holes = keep
    if os.environ.get('DEBUG'):
        for h_ in holes: print(h_[0].round(0), round(h_[5], 1))
    if os.environ.get('DEBUG') == '2': raise SystemExit
    print('holes', len(holes), 'lugs', len(lugs), 'eyelets', len(eyes))

    # nearest-ellipse distance field near the shell (mm, negative in the hole)
    E = np.full(shp, 30, np.float32); EY = E.copy(); LUG = E.copy(); TUN = E.copy()
    def stamp(field, h_, R=17, mode='hole'):
        p, l, c, n, a, b = h_
        ix = [slice(max(0, int((p[k] - R - base[k]) / res)), min(shp[k], int((p[k] + R - base[k]) / res) + 1)) for k in range(3)]
        gx_, gy_, gz_ = np.meshgrid(fx[ix[0]], fy[ix[1]], fz[ix[2]], indexing='ij')
        v = [gx_ - p[0], gy_ - p[1], gz_ - p[2]]
        L = sum(v[k] * l[k] for k in range(3)); C = sum(v[k] * c[k] for k in range(3)); N = sum(v[k] * n[k] for k in range(3))
        ix = tuple(ix)
        if mode == 'hole':
            k0 = np.sqrt((L / a) ** 2 + (C / b) ** 2); k1 = np.sqrt((L / a**2) ** 2 + (C / b**2) ** 2) + 1e-6
            e = np.where(k0 < .05, -b, k0 * (k0 - 1) / k1)
            e = np.where(np.abs(N) > 13, 30, e)
            field[ix] = np.minimum(field[ix], e)
        elif mode == 'lug':
            k0 = np.sqrt((L / a) ** 2 + (C / b) ** 2 + ((N + 1) / 10.8) ** 2)
            k1 = np.sqrt((L / a**2) ** 2 + (C / b**2) ** 2 + ((N + 1) / 10.8**2) ** 2) + 1e-6
            field[ix] = np.minimum(field[ix], k0 * (k0 - 1) / k1)
            # cord tunnel, dipping under the crown, along the shoe
            TUN[ix] = np.minimum(TUN[ix], np.maximum(np.hypot(C, N - 4.9) - CORD_TUNNEL / 2, np.abs(L) - a - 8))
    for h_ in holes: stamp(E, h_)
    for h_ in eyes: stamp(EY, h_)
    for h_ in lugs: stamp(LUG, h_, 27, 'lug')

    # ---- assemble slice by slice along x
    F = np.empty(shp, np.float32)
    Zs, Ys = fz[None, :], fy[:, None]
    for i, x in enumerate(fx):
        D = d[i]; p2 = P2[i][:, None]; s2 = S2[i][:, None]
        yc = float(ev(CENTER, x)); st = float(ev(SOLE_TOP, x)); zt = float(ev(COLLAR, x))
        side = np.sign(Ys - yc)
        e = E[i]
        # shell thickness: thin lips at the holes swelling to ribs between them
        t = 2.9 + 1.9 * sstep(.3, 4.0, e)
        # throat and collar cut
        slot = np.where(Zs > 48, throat_sdf(x, Ys - yc), 30)
        rim = smax((Zs - zt) * .8, -slot, 16)      # negative = material stays
        edge = np.abs(rim)
        # padded rim
        t = t + 1.3 * np.exp(-(edge / 3.2) ** 2)
        # eyelet reinforcement
        t = t + 1.1 * (1 - sstep(2, 5, EY[i]))
        # heel strap: a raised band that runs round the heel under the collar dip
        zb = np.interp(x, [-15, 20, 70, 118], [80, 77, 65.5, 60])
        band = sstep(0, 2.0, 8.4 - np.abs(Zs - zb)) * (1 - sstep(108, 116, x))
        rib = .45 * np.cos(2 * np.pi * round(Stot / 3.8) * s2 / Stot) * sstep(0, 1.5, 5.9 - np.abs(Zs - zb))
        t = t + band * (1.3 + rib)
        # toe bumper, with a soft step and vertical flutes
        tb = 258 + .012 * (Ys - 8) ** 2 * .6
        bump = sstep(0, 3, x - tb)
        t = np.where(bump > 0, t * (1 - bump) + bump * (5.0 + .8 * np.cos(2 * np.pi * (Ys - 8) / 8.5)), t)
        shell = D - t
        # sole: bevelled ground edge, belly, tucked in under the foxing line
        g = float(ev(SPRING, x)); z_ = Zs; zz = Zs - g
        tw = sstep(252, 280, x)                  # toe: rounder, with ridges wrapping up it
        off = np.minimum(5.2 - 3.4 * tw + zz * (1.1 - .3 * tw), 9.8 - 1.2 * tw) \
              - 1.3 * tw * (.5 + .5 * np.cos(2 * np.pi * s2 / 9.0)) - 4.2 * sstep(st - 6, st, z_)
        # heel: 45 deg undercut to a kick at z=23, concave plate above it, flutes below
        hb = 1 - sstep(-3, 24, x)
        if hb > 0:
            kick = np.interp(z_, [0, 2, 21, 24, 29, 34, 40, 46], [-4.5, -3.5, 9.6, 10, 7.2, 6.0, 6.2, 6.8])
            for y0, wid, top in ((0, 5.4, 26), (20, 5.0, 20), (-20, 5.0, 20), (37, 4.5, 17), (-37, 4.5, 17)):
                kick = kick - 7.5 * np.exp(-np.abs((Ys - y0) / wid) ** 5) * (1 - sstep(top - 2.5, top, z_))
            k0 = np.hypot(Ys / 24., (z_ - 30.5) / 2.8)
            kick = kick - .6 * np.exp(-(((k0 - 1) * 2.8) / .45) ** 2)
            off = off * (1 - hb) + kick * hb
        # midsole pods: a dish with a deeper inner oval
        window = 0.
        flank = sstep(14, 22, np.abs(Ys - yc))
        for xc, zc, a, b in PODS:
            if abs(x - xc) > a + 16: continue
            k = np.hypot((x - xc) / a, (z_ - zc) / b); e1 = (k - 1) * b
            e2 = (np.hypot((x - xc) / (.52 * a), (z_ - zc) / (.40 * b)) - 1) * .40 * b
            low = .45 if zc < 8 else 1.          # keep the lowest row clear of the tread
            off = off - low * flank * (4.4 * (1 - sstep(-3.2, .2, e1)) + 3.6 * (1 - sstep(-.9, .5, e2))
                                 - .9 * np.exp(-((e1 - .9) / 1.0) ** 2))
            window = np.maximum(window, (zc > 8) * flank * sstep(-9, -6, p2) * (1 - sstep(-.9, .5, e2)))
        sole = np.maximum(p2 - off, smax(Zs - st, -30 * np.ones_like(Zs * 1.), 1))
        sole = np.maximum(sole, -zz)
        sole = np.maximum(sole, -tread(x, Ys, zz))
        body = smin(shell, sole, 1.6)
        body = body + 1.7 * window         # pod windows also press into the shell wall
        # crisp parting groove along the foxing line
        body = body + .9 * np.exp(-((Zs - st) / .9) ** 2)
        body = smin(body, LUG[i], 2.0)
        body = np.maximum(body, -Zs)
        # cavity
        f = smax(body, -D, .8)
        # holes, rounded lips
        # holes only act above the sole line
        f = smax(f, -np.where(Zs > st + 1.5, e, 30), 1.6)
        # side windows under the heel strap
        wx, wz = (x - 78) / 25., (Zs - 47.5) / 7.0
        k0 = np.sqrt(wx ** 2 + wz ** 2)
        win = np.where(np.abs(Ys) > 15, (k0 - 1) * 7.0, 30)
        f = smax(f, -win, 2.0)
        f = smax(f, -EY[i], .8)
        f = smax(f, -TUN[i], 1.4)
        # pull-tab slot at the heel
        if x < 14:
            tab = np.hypot(np.maximum(np.abs(Ys) - 6.5, 0), Zs - 101) - 3.4
            f = smax(f, -tab, 1.2)
        # collar + throat, rounded
        f = smax(f, rim, 2.2)
        F[i] = f
    return F, base, res

T_END = 222.0                      # front of the lacing throat
def throat_half(x):
    if x < 112 or x > T_END: return 0.
    return float(np.interp(x, [112, 146, 205, T_END], [25, 20, 12.5, 12]))
def throat_sdf(x, y):
    """plan-view U slot: negative inside"""
    w = float(np.interp(x, [112, 146, 210], [25, 20, 12.0]))
    if x <= T_END - 12: return np.abs(y) - w + 60 * (1 - sstep(72, 96, x))
    return np.hypot(x - (T_END - 12), y) - 12.0

# ------------------------------------------------------------ sole pattern
# midsole pods, from the side photo: x, z, half length, half height
PODS = [(66, 29.5, 25, 9.2), (138, 26, 26, 9.2), (203, 19, 21, 8),
        (37, 20, 22, 6.8), (105, 18.5, 23, 7.6), (171, 13, 20, 6), (230, 15, 18, 5.6),
        (72, 7, 23, 5.4), (140, 5.5, 23, 5.2), (202, 3.5, 19, 4.6)]
# tread ovals, in pixels of the sole photo: cx, cy, half length, half width, kind
#   kind 2 = dish with a deeper inner oval, 1 = plain dish,
#   3 = deep dish that bites through the edge and scallops it
OVALS = [(235,190,100,38,3),(138,265,70,33,1),(150,365,75,35,2),(150,457,75,33,1),(270,300,103,40,2),
 (277,405,104,40,2),(262,508,100,34,3),(395,150,105,18,3),(405,228,108,38,2),(400,340,82,37,1),(420,447,110,40,2),
 (410,528,110,27,3),(555,165,115,35,2),(584,262,104,44,1),(589,372,102,44,1),(575,475,112,30,2),(722,178,112,40,2),
 (765,290,80,36,1),(740,420,112,40,2),(745,508,108,26,3),(710,105,100,18,3),(865,100,100,38,2),(875,222,102,40,2),
 (890,350,100,40,2),(890,470,97,36,2),(885,562,100,25,3),(990,50,95,32,3),(1005,148,102,40,2),(1015,275,100,42,2),
 (1022,398,95,38,2),(1033,523,95,37,2),(1130,95,95,36,2),(1140,205,95,36,2),(1148,322,90,36,2),(1155,445,85,37,2),
 (1160,560,90,30,3),(1238,155,65,33,2),(1265,260,80,35,2),(1273,370,82,34,2),(1278,487,75,36,1),(1352,215,62,28,2),
 (1378,310,68,28,2),(1375,415,70,32,1),(1340,530,55,24,3),(1235,78,60,20,3),(1325,122,55,26,3),(1405,190,34,22,3),(1412,505,40,24,3),(1438,262,36,27,3),(1446,358,30,32,3),(1432,455,34,27,3)]
NUBS = [(385,178),(558,208),(122,315),(275,355),(418,283),(428,398),(265,462),(728,238),(738,362),(738,472),(878,290),
 (888,415),(893,522),(710,135),(995,92),(1010,210),(1022,340),(1023,462),(870,162),(1128,50),(1140,150),(1150,265),
 (1157,385),(1165,512),(1260,210),(1268,315),(1275,432),(1355,172),(1370,262),(1375,362),(1390,465),(413,495),(560,515),
 (112,410),(220,240)]
# photo silhouette: x, medial edge, lateral edge
EDGE = np.array([(30,300,440),(100,195,490),(150,165,530),(250,140,565),(350,130,575),(450,125,570),(550,118,565),
 (650,98,562),(750,70,562),(850,42,575),(950,30,585),(1050,25,597),(1150,38,600),(1250,70,590),(1350,140,555),
 (1420,215,480),(1455,290,370)], float)
_T = {}
def _tread_mm():
    """photo pixels -> shoe millimetres, scaled between the two edges of our own sole"""
    if _T: return _T
    q, _ = outline_pts(); K = 300 / 1440
    def edges(x):
        x = np.clip(x, 3, 276)
        m = q[np.abs(q[:, 0] - x) < 1.0][:, 1]
        return m.max() + 8.5, m.min() - 8.5
    def tf(px, py):
        x = (px - 15) * K - 8; t, b = [np.interp(px, EDGE[:, 0], EDGE[:, k]) for k in (1, 2)]
        hi, lo_ = edges(x); return x, hi - (py - t) / (b - t) * (hi - lo_), (hi - lo_) / (b - t)
    _T['o'] = [(x, y, a * K, b * sy, kd) for px, py, a, b, kd in OVALS for x, y, sy in [tf(px, py)]]
    _T['n'] = [tf(*n)[:2] for n in NUBS]
    return _T

def tread(x, y, z):
    """negative inside the tread; z is height above the (sprung) ground line"""
    T = _tread_mm(); best = np.full(np.broadcast(y, z).shape, 30.)
    for xc, yc, a, b, kind in T['o']:
        if abs(x - xc) > a + 3: continue
        k = np.hypot((x - xc) / a, (y - yc) / b); e = (k - 1) * b
        dish = np.maximum(e + z * 1.0, z - 3.0)          # 45 deg wall, no support needed
        if kind == 3: dish = np.maximum(e + z * .6, z - 5.5)
        if kind == 2:
            k2 = (np.hypot((x - xc) / (a * .66), (y - yc) / (b * .56)) - 1) * b * .56
            dish = np.minimum(dish, np.maximum(k2, z - 4.8))
        best = np.minimum(best, dish)
    for xc, yc in T['n']:                                # nubs: flush pips in a shallow ring
        if abs(x - xc) > 4: continue
        rr = np.hypot(x - xc, y - yc)
        best = np.minimum(best, np.maximum(np.abs(rr - 2.1) - .9, z - .8))
    return best

def mesh(F, lo, res):
    F = np.pad(F, 1, constant_values=5)
    F = np.where(np.abs(F) < .03 * res, np.where(F < 0, -.03, .03) * res, F)  # no sliver triangles
    v, f, _, _ = marching_cubes(F, 0, spacing=(res,) * 3, allow_degenerate=False)
    v = v + lo - res
    m = trimesh.Trimesh(v, f[:, ::-1], process=True)
    if m.volume < 0: m.invert()
    parts = m.split(only_watertight=False)
    parts = sorted(parts, key=lambda p: -len(p.faces))
    print('bodies', [(len(p.faces), round(abs(p.volume), 1)) for p in parts[:6]])
    m = parts[0]
    print('raw tris', len(m.faces))
    # simplify, and keep only a result that is still a solid after the 32-bit STL round trip
    import io, manifold3d as M
    q = M.Manifold(M.Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32)))
    for tol in (TOL, TOL * .7, TOL * 1.4, TOL * .5):
        o = q.simplify(tol).to_mesh()
        c = trimesh.Trimesh(o.vert_properties[:, :3], o.tri_verts)
        c = trimesh.load(io.BytesIO(c.export(file_type='stl')), file_type='stl')
        print('tolerance', tol, 'faces', len(c.faces), 'solid', c.is_volume)
        if c.is_volume: return c
    raise SystemExit('no clean simplification')

TOL = .02      # mm the saved surface may stray from the sampled one
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--res', type=float, default=.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    m = mesh(*build(a.res))
    print('watertight', m.is_watertight, 'winding', m.is_winding_consistent, 'size', m.extents.round(1),
          'volume cm3', round(m.volume / 1000, 1))
    import json; json.dump(build.cords, open(f'{a.out}/cord_axes_right.json', 'w'))
    m.export(f'{a.out}/model_frame_right.stl')      # un-rotated, for the checks
    # print pose: on the bed diagonal running front-right to back-left
    for name, mir, deg in (('right', 1, 133), ('left', -1, 137)):
        c = m.copy()
        if mir < 0: c.vertices[:, 1] *= -1; c.invert()
        c.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1]))
        c.apply_translation([128 - c.bounds[:, 0].mean(), 128 - c.bounds[:, 1].mean(), -c.bounds[0, 2]])
        c.export(f'{a.out}/shoe_{name}_US10M.stl')
        back = trimesh.load(f'{a.out}/shoe_{name}_US10M.stl')
        print(name, 'saved file watertight', back.is_watertight, 'valid solid', back.is_volume,
              'bounds', back.bounds.round(1).tolist())
