"""Animated demo of the curved-stem roundover jig on a router table.

Story (20 s): the stem lies on the table, jig 1 drops onto it, the outer edge is fed past
the bearing-guided roundover bit (lead-in block -> stem -> top block), the work is lifted
and turned, the inner edge is fed the other way, then the jig lifts and the stem flips
over to show the two rounded edges.

The rounding appears as it happens: the stem is cut into slices along its length, each in
three states (square, outer edge rounded, both edges rounded), and a slice swaps state as
the bearing passes it.

Feed directions follow router-table practice (bit turning counter-clockwise seen from
above, work fed against the rotation): outer edge bottom -> top, inner edge top -> bottom.

Export: cad model export "$ID" renders/jig_demo.glb --tolerance 0.05 --angle 8
"""

import math

import build123d as bd
from cad import model
from cad.build123d import animation, memo

import curved_stem_jig as J

# --- the bit and table ----------------------------------------------------------
R = J.BIT_R               # roundover radius
RB = 6.35                 # bearing radius (1/2 in bearing)
TABLE_TOP = 0.0

# --- timing (s) -------------------------------------------------------------------
DURATION = 20.0
DROP = (0.0, 2.0)         # jig comes down onto the stem
PASS1 = (2.5, 8.5)        # outer edge
MOVE = (8.5, 10.0)        # lift, turn, lower
PASS2 = (10.0, 16.0)      # inner edge
LIFT = (16.0, 17.0)       # work up, jig off
FLIP = (17.0, 18.6)       # stem turns over

N_SLICES = 12
STEP_MM = 2.0             # centreline resampling
LEAD = 45.0               # path before / after the stem


# --- geometry helpers ---------------------------------------------------------------
def resampled_center():
    """Centreline from the stem's bottom to its shoulder, every STEP_MM, with unit normals
    (pointing to the outside of the curve)."""
    c = J.centerline()
    pts = [c[0]]
    for a, b in zip(c, c[1:]):
        L = math.dist(a, b)
        n = max(1, round(L / STEP_MM))
        for k in range(1, n + 1):
            t = k / n
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    out = []
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        out.append((p, (-dy / L, dx / L), (dx / L, dy / L)))
    return out


def smooth_outline_face():
    """Stem body (bottom end to shoulder) with spline edges, so its edges fillet cleanly."""
    c = J.centerline()
    h = J.STEM_W / 2
    raw = J.offset_outline(h)[::-1]          # back to: outer bottom->top, inner top->bottom
    n = len(c)
    outer, inner = raw[:n], raw[n:][::-1]     # both bottom -> shoulder
    # c[0] (y=0) and c[1] (y=75) bound the straight leg; c[-2] -> c[-1] is the run to the shoulder
    def side(pts):
        return [bd.Line(pts[0], pts[1]),
                bd.Spline(*pts[1:-1], tangents=((0, 1), (1, 0))),
                bd.Line(pts[-2], pts[-1])]
    o, i = side(outer), side(inner)
    edges = o + [bd.Line(outer[-1], inner[-1])] + [e.reversed() for e in reversed(i)] + [
        bd.Line(inner[0], outer[0])]
    return bd.Face(bd.Wire(edges))


@memo
def stem_states():
    """Three solids: square, outer-bottom edge rounded, both bottom edges rounded."""
    body = bd.extrude(smooth_outline_face(), J.STEM_T, dir=(0, 0, 1))
    tenon = bd.Pos((J.SHOULDER_X + J.TENON_END_X) / 2, J.TENON_Y_C, J.STEM_T / 2) * bd.Box(
        J.TENON_END_X - J.SHOULDER_X, J.TENON_W, J.TENON_T)

    def bottom_side_edges(solid, which):
        # long bottom edges: z == 0, not the end edge (y == 0) nor the shoulder edge (x == shoulder)
        es = [e for e in solid.edges()
              if abs(e.center().Z) < 1e-6 and e.length > 5
              and not (abs(e.start_point().Y) < 1e-6 and abs(e.end_point().Y) < 1e-6)
              and not (abs(e.start_point().X - J.SHOULDER_X) < 1e-6 and abs(e.end_point().X - J.SHOULDER_X) < 1e-6)]
        outer = [e for e in es if _is_outer(e)]
        inner = [e for e in es if not _is_outer(e)]
        return outer if which == "outer" else inner

    s0 = body
    s1 = body.fillet(R, bottom_side_edges(body, "outer"))
    s2 = s1.fillet(R, bottom_side_edges(s1, "inner"))
    return [s + tenon for s in (s0, s1, s2)]


def _is_outer(edge):
    """True for an edge on the outside of the curve: it lies along the centreline's normal."""
    q = edge.position_at(0.5)
    p, (nx, ny), _ = min(resampled_center(), key=lambda c: math.dist(c[0], (q.X, q.Y)))
    return (q.X - p[0]) * nx + (q.Y - p[1]) * ny > 0


def slice_bounds():
    """Centreline indices bounding each slice, by arc length."""
    pts = resampled_center()
    n = len(pts)
    return [round(k * (n - 1) / N_SLICES) for k in range(N_SLICES + 1)]


def slice_region(a, b, first, last):
    pts = resampled_center()
    w = 20.0
    seg = pts[a:b + 1]
    left = [(p[0] + nx * w, p[1] + ny * w) for p, (nx, ny), _ in seg]
    right = [(p[0] - nx * w, p[1] - ny * w) for p, (nx, ny), _ in seg]
    if first:
        p, (nx, ny), (tx, ty) = seg[0]
        q = (p[0] - tx * 10, p[1] - ty * 10)
        left.insert(0, (q[0] + nx * w, q[1] + ny * w))
        right.insert(0, (q[0] - nx * w, q[1] - ny * w))
    if last:
        p, (nx, ny), (tx, ty) = seg[-1]
        q = (p[0] + tx * 30, p[1] + ty * 30)
        left.append((q[0] + nx * w, q[1] + ny * w))
        right.append((q[0] - nx * w, q[1] - ny * w))
    face = bd.Polygon(*(left + right[::-1]), align=None)
    return bd.extrude(face, J.STEM_T + 10, both=True)


@memo
def stem_slices():
    states = stem_states()
    b = slice_bounds()
    out = []
    for k in range(N_SLICES):
        region = slice_region(b[k], b[k + 1], k == 0, k == N_SLICES - 1)
        out.append([s & region for s in states])
    return out


def router_bit():
    """Two-wing roundover cutter, bearing and screw; the bit's axis is the world Z axis."""
    pts = [(0, -12)]
    pts += [(RB + R, -12), (RB + R, 0)]
    for k in range(1, 13):
        a = math.radians(90 * k / 12)
        z = R - R * math.cos(a)            # 0 .. R
        rho = RB + R - R * math.sin(a)     # RB+R .. RB
        pts.append((rho, z))
    pts += [(0, R)]
    prof = bd.Plane.XZ * bd.Polygon(*[(x, z) for x, z in pts], align=None)
    swept = bd.revolve(prof, bd.Axis.Z)
    wings = swept & bd.Box(4 * (RB + R), 4.0, 40)
    core = bd.Pos(0, 0, (R - 12) / 2) * bd.Cylinder(RB - 0.5, R + 12)
    shank = bd.Pos(0, 0, -30) * bd.Cylinder(6.35, 36)
    cutter = wings + core + shank
    cutter.label, cutter.color = "cutter", "#b8bcc2"
    bearing = bd.Pos(0, 0, R + 0.3 + 2.4) * bd.Cylinder(RB, 4.8)
    bearing += bd.Pos(0, 0, R + 5.1 + 0.8) * bd.Cylinder(3.0, 1.6)
    bearing.label, bearing.color = "bearing", "#d9dce0"
    return cutter, bearing


def table():
    top = bd.Pos(-20, -120, -9.5) * bd.Box(640, 520, 19)
    top -= bd.Cylinder(24, 60)
    top.label, top.color = "table", "#3b302c"
    return top


# --- the motion -------------------------------------------------------------------------
def pass_path(which):
    """(contact point, outward normal, centreline index) along an edge, with lead-in/out."""
    pts = resampled_center()
    h = J.STEM_W / 2
    sgn = 1 if which == "outer" else -1
    edge = []
    for i, (p, (nx, ny), _) in enumerate(pts):
        edge.append(((p[0] + sgn * nx * h, p[1] + sgn * ny * h), (sgn * nx, sgn * ny), i))
    (p0, n0, _), (pe, ne, _) = edge[0], edge[-1]
    pre = [((p0[0], p0[1] - LEAD + d), n0, -1) for d in range(0, int(LEAD), 3)]
    post_len = J.LEAD_OUT_X - J.SHOULDER_X + 10
    post = [((pe[0] + d, pe[1]), ne, len(pts)) for d in range(3, int(post_len) + 1, 3)]
    path = pre + edge + post
    return path if which == "outer" else path[::-1]


def pose_for(p, n):
    """Work transform (theta, tx, ty) putting edge point p, normal n, against the bearing at
    the origin, with the normal facing +Y."""
    th = math.atan2(1, 0) - math.atan2(n[1], n[0])
    c, s = math.cos(th), math.sin(th)
    bx, by = p[0] + n[0] * RB, p[1] + n[1] * RB
    return th, -(c * bx - s * by), -(s * bx + c * by)


def timed(path, t0, t1):
    """Constant feed speed along the path."""
    lens = [0.0]
    for a, b in zip(path, path[1:]):
        lens.append(lens[-1] + math.dist(a[0], b[0]))
    return [(t0 + (t1 - t0) * L / lens[-1], *pose_for(p, n), ci) for (p, n, ci), L in zip(path, lens)]


def ease(u):
    return u * u * (3 - 2 * u)


def unwrap(keys):
    out, prev = [], None
    for t, th, *rest in keys:
        if prev is not None:
            while th - prev > math.pi:
                th -= 2 * math.pi
            while th - prev < -math.pi:
                th += 2 * math.pi
        out.append((t, th, *rest))
        prev = th
    return out


def quat(th):
    return (0.0, 0.0, math.sin(th / 2), math.cos(th / 2))


@model
def jig_demo():
    slices = stem_slices()
    parts = []
    for k, states in enumerate(slices):
        for st, solid in zip(("sq", "ro", "rr"), states):
            solid.label = f"{st}_{k}"
            solid.color = "#6b4430" if st == "sq" else "#7a4f37"
            parts.append(solid)
    stem = bd.Compound(children=parts, label="stem")
    jig = J.finished(False)
    jig.label = "jig"
    work = bd.Compound(children=[stem, jig], label="work")
    cutter, bearing = router_bit()
    bit = bd.Compound(children=[cutter, bearing], label="bit")
    scene = bd.Compound(children=[table(), bit, work], label="jig_demo")

    p1 = timed(pass_path("outer"), *PASS1)
    p2 = timed(pass_path("inner"), *PASS2)
    keys = unwrap(p1 + p2)
    p1, p2 = keys[:len(p1)], keys[len(p1):]
    # the move between passes: lift, turn and shift in the air, lower
    (t_a, th_a, x_a, y_a, _), (t_b, th_b, x_b, y_b, _) = p1[-1], p2[0]
    lift_z = 40.0
    m0, m1 = MOVE
    move = []
    for k in range(1, 30):
        u = k / 30
        t = m0 + (m1 - m0) * u
        z = lift_z * ease(min(1, u / 0.3)) * ease(min(1, (1 - u) / 0.3))
        v = ease(min(1, max(0, (u - 0.25) / 0.5)))
        move.append((t, th_a + (th_b - th_a) * v, x_a + (x_b - x_a) * v, y_a + (y_b - y_a) * v, z))

    rot_keys = [(0.0, quat(p1[0][1]))]
    tr_keys = [(0.0, (p1[0][2], p1[0][3], 0.0))]
    for t, th, x, y, _ in p1:
        rot_keys.append((t, quat(th)))
        tr_keys.append((t, (x, y, 0.0)))
    for t, th, x, y, z in move:
        rot_keys.append((t, quat(th)))
        tr_keys.append((t, (x, y, z)))
    for t, th, x, y, _ in p2:
        rot_keys.append((t, quat(th)))
        tr_keys.append((t, (x, y, 0.0)))
    # lift the work at the end
    t_end, th_e, x_e, y_e, _ = p2[-1]
    for k in range(1, 11):
        u = k / 10
        tr_keys.append((LIFT[0] + (LIFT[1] - LIFT[0]) * u, (x_e, y_e, 45.0 * ease(u))))

    show = animation(scene, "demo", duration=DURATION)
    show.channel("work", path="rotation", keys=rot_keys, about=(0, 0, 0), interpolation="LINEAR")
    show.channel("work", path="translation", keys=tr_keys, interpolation="LINEAR")
    show.channel("work/jig", path="translation",
                 keys=[(0.0, (0, 0, 90)), (DROP[1], (0, 0, 0)), (LIFT[0], (0, 0, 0)), (LIFT[1], (0, 0, 260))])
    show.rotation("work/stem", axis=(0, 1, 0), by=180, start=FLIP[0], end=FLIP[1], interpolation="CUBICSPLINE")
    show.rotation("bit/cutter", axis=(0, 0, 1), turns=-66, start=0, end=DURATION, about=(0, 0, 0),
                  interpolation="LINEAR")

    # each slice swaps state as the bearing passes its far end
    b = slice_bounds()

    def passed(path_keys, index, forward):
        for t, *_, ci in path_keys:
            if (ci >= index) if forward else (ci <= index):
                return t
        return path_keys[-1][0]

    for k in range(N_SLICES):
        t1 = passed(p1, b[k + 1], True)
        t2 = passed(p2, b[k], False)
        show.channel(f"work/stem/sq_{k}", path="scale", keys=[(0.0, 1.0), (t1, 0.0)], interpolation="STEP")
        show.channel(f"work/stem/ro_{k}", path="scale", keys=[(0.0, 0.0), (t1, 1.0), (t2, 0.0)],
                     interpolation="STEP")
        show.channel(f"work/stem/rr_{k}", path="scale", keys=[(0.0, 0.0), (t2, 1.0)], interpolation="STEP")
    return scene


if __name__ == "__main__":
    jig_demo()
