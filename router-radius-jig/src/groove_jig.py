"""Palm-router jig for the wire channel in the MELLO curved stem halves.

The channel is the template's blue groove: 1/4 in wide, 1/8 in deep, on the glue face
of each half, along the stem's centreline, from the bottom end out through the tenon end.

Parts (all printed):

- nest:     a tray with a pocket shaped like one half, glue face up. Four pegs on top.
- template: a plate on the nest's pegs, with a slot along the groove's centreline.
- carrier:  takes the router's clear D-shaped sub-base (Ryobi PCL424B). A boss on top
            fits the sub-base's 43 mm bit hole, which centres it on the bit; a lip
            around it keeps it square. A collar under it rides in the template's slot,
            so the bit follows the centreline.
- gauge:    a U-block for setting the bit depth: carrier on the gauge, bit just
            touching the bench.

Halves A and B are mirror images: nest_a/template_a and nest_b/template_b.
The carrier and gauge serve both.

Coordinates: the half's outline from the cut template (origin at the outer bottom
corner of the 17.2 mm-wide pattern; centreline at x = 8.6 on the leg). Z up, the
nest's floor on the bench at z = 0.

Check: cad model dfm "$ID" --process printing --technology fdm --material petg
"""

import math

import build123d as bd
from cad import model
from cad.build123d import memo

import curved_stem_jig as J

# --- the work ---------------------------------------------------------------------------
HALF_W = 23.0             # width of one half (measured)
HALF_T = 11.5             # thickness of one half (measured)
GROOVE_W = 6.35           # 1/4 in straight bit
GROOVE_D = 3.175          # 1/8 in deep: one pass at the router's limit

# --- the router (Ryobi PCL424B, clear D-shaped sub-base) ---------------------------------
SUB_HOLE = 43.0           # bit hole in the sub-base (measured)
SUB_W = 95.25             # sub-base width, 3.75 in
SUB_L = 108.0             # sub-base length, 4.25 in; the bit is at the centre of the round end
SUB_CORNER = 8.0          # corner radius at the flat end

# --- the jig ------------------------------------------------------------------------------
FLOOR = 4.0               # nest floor
FIT = 0.3                 # pocket clearance around the half, each side
PLATE_T = 6.0             # template thickness
BAND = 35.0               # template reaches this far either side of the groove line
COLLAR_OD = 14.0          # guide collar under the carrier
COLLAR_ID = 9.0           # clears the 1/4 in bit
SLOT_FIT = 0.3            # slot = collar + this
RUN_OUT = 10.0            # slot runs this far past each end of the half
PEG_D, PEG_FIT = 8.0, 0.4
CARRIER_T = 5.0           # carrier plate
LIP_H = 3.0               # lip around the sub-base
LIP_WALL = 4.0
SUB_FIT = 2.0             # lip clearance around the sub-base (the boss does the centring)
BOSS_H = 2.5
BOSS_FIT = 0.4            # boss diameter = hole - this

TOP = FLOOR + HALF_T      # nest top = the half's glue face


# --- paths --------------------------------------------------------------------------------
def groove_path():
    """Groove centreline, resampled every 2 mm, from RUN_OUT below the bottom end to
    RUN_OUT past the tenon end, as (point, unit normal toward the outside of the curve)."""
    c = J.centerline()
    end_x = J.TENON_END_X + RUN_OUT
    pts = [(c[0][0], -RUN_OUT)] + c + [(end_x, c[-1][1])]
    dense = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, round(math.dist(a, b) / 2.0))
        dense += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    clean = [dense[0]]
    for q in dense[1:]:
        if math.dist(q, clean[-1]) > 0.2:      # drop repeated points: they make zero-length edges
            clean.append(q)
    dense = clean
    out = []
    for i, p in enumerate(dense):
        a, b = dense[max(i - 1, 0)], dense[min(i + 1, len(dense) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L > 1e-9:
            out.append((p, (-dy / L, dx / L)))
    return out


def band(path, half, caps=True):
    """Region within `half` of the path, with round end caps."""
    left = [(p[0] + n[0] * half, p[1] + n[1] * half) for p, n in path]
    right = [(p[0] - n[0] * half, p[1] - n[1] * half) for p, n in path]
    face = bd.Polygon(*(left + right[::-1]), align=None)
    if caps:
        for p, _ in (path[0], path[-1]):
            face = face + bd.Pos(p[0], p[1]) * bd.Circle(half)
    return face


def path_between(path, keep):
    return [q for q in path if keep(q[0])]


def peg_points():
    path = groove_path()
    pts = []
    for frac in (0.22, 0.78):
        p, n = path[int(frac * (len(path) - 1))]
        for s in (1, -1):
            pts.append((p[0] + s * n[0] * 24.0, p[1] + s * n[1] * 24.0))
    return pts


# --- parts --------------------------------------------------------------------------------
def outline():
    return band(groove_path(), BAND)


def half_pocket_face():
    """Pocket in plan: the half's body, plus the tenon end kept full width so a half fits
    whether or not its tenon is cut yet."""
    h = HALF_W / 2 + FIT
    body = bd.Polygon(*J.offset_outline(h), align=None)
    tenon_end = bd.Pos((J.SHOULDER_X - 2 + J.TENON_END_X + FIT) / 2, J.TENON_Y_C) * bd.Rectangle(
        J.TENON_END_X + FIT - J.SHOULDER_X + 2, 2 * h)
    bottom = bd.Pos(J.centerline()[0][0], 0) * bd.Rectangle(2 * h, 2 * FIT)
    return body + tenon_end + bottom


def up(face, amount, z0=0.0):
    """Extrude upward; overlapping faces of a sketch are extruded one by one and fused."""
    faces = face.faces() if hasattr(face, "faces") else [face]
    solid = None
    for f in faces:
        s = bd.extrude(f, amount, dir=(0, 0, 1))
        solid = s if solid is None else solid + s
    return bd.Pos(0, 0, z0) * solid


@memo
def nest_solid():
    nest = up(outline(), TOP)
    nest -= up(half_pocket_face(), HALF_T + 1, FLOOR)
    # the bit spins free past the ends of the half
    path = groove_path()
    ends = [path_between(path, lambda p: p[1] < 2.0),
            path_between(path, lambda p: p[0] > J.TENON_END_X - 2.0)]
    for seg in ends:
        nest -= up(band(seg, 6.0), 7.0, TOP - 6.0)
    # finger notches to lift the half out
    for p, n in (path[len(path) // 3], path[2 * len(path) // 3]):
        q = (p[0] + n[0] * (HALF_W / 2), p[1] + n[1] * (HALF_W / 2))
        nest -= up(bd.Pos(*q) * bd.Circle(9.0), HALF_T + 1, FLOOR + 2.0)
    for x, y in peg_points():
        nest += bd.Pos(x, y, TOP + (PLATE_T - 0.5) / 2) * bd.Cylinder(PEG_D / 2, PLATE_T - 0.5)
    return nest


@memo
def template_solid():
    plate = up(outline(), PLATE_T)
    plate -= up(band(groove_path(), (COLLAR_OD + SLOT_FIT) / 2), PLATE_T + 2, -1)
    for x, y in peg_points():
        plate -= bd.Pos(x, y, PLATE_T / 2) * bd.Cylinder((PEG_D + PEG_FIT) / 2, PLATE_T + 2)
    return plate


def sub_base_face(grow=0.0):
    """The D-shaped sub-base in plan, bit at the origin, round end toward +Y."""
    r = SUB_W / 2 + grow
    flat = SUB_L - SUB_W / 2 + grow
    rect = bd.Pos(0, -flat / 2) * bd.RectangleRounded(2 * r, flat, SUB_CORNER + grow)
    top = bd.Pos(0, -SUB_CORNER - grow) * bd.Rectangle(2 * r, 2 * (SUB_CORNER + grow))
    return (bd.Circle(r) + rect + top).faces()[0]


@memo
def carrier_solid():
    """Bottom face (on the template) at z = 0; collar below it."""
    outer = sub_base_face(SUB_FIT + LIP_WALL)
    body = up(outer, CARRIER_T + LIP_H)
    body -= up(sub_base_face(SUB_FIT), LIP_H + 1, CARRIER_T)
    body += bd.Pos(0, 0, CARRIER_T + BOSS_H / 2) * bd.Cylinder((SUB_HOLE - BOSS_FIT) / 2, BOSS_H)
    collar_h = PLATE_T - 0.5
    body += bd.Pos(0, 0, -collar_h / 2) * bd.Cylinder(COLLAR_OD / 2, collar_h)
    body -= bd.Pos(0, 0, (CARRIER_T + BOSS_H - collar_h) / 2) * bd.Cylinder(
        COLLAR_ID / 2, CARRIER_T + BOSS_H + collar_h + 2)
    return body


@memo
def gauge_solid():
    """U-block PLATE_T + GROOVE_D tall: the carrier rests on it, the collar in the notch."""
    h = PLATE_T + GROOVE_D
    g = bd.Pos(0, 0, h / 2) * bd.Box(80, 50, h)
    g -= bd.Pos(0, 10, h / 2) * bd.Box(32, 40, h + 2)
    return g


def label(solid, text, at, size=8):
    """Deboss text 0.8 mm into the top face at height at[2]."""
    txt = bd.Pos(*at) * bd.Text(text, font_size=size, font_style=bd.FontStyle.BOLD)
    return solid - bd.extrude(txt, -0.8)


def finish(solid, name, color, mirror=False, text=None, text_at=None):
    if mirror:
        solid = solid.mirror(bd.Plane.YZ)
    if text:
        x, y, z = text_at
        if mirror:
            x = -x
        solid = label(solid, text, (x, y, z), size=14)
    solid.label, solid.color = name, color
    return solid


def half_piece():
    p = up(bd.Polygon(*J.offset_outline(HALF_W / 2), align=None), HALF_T, FLOOR)
    p += bd.Pos((J.SHOULDER_X + J.TENON_END_X) / 2, J.TENON_Y_C, FLOOR + HALF_T / 2) * bd.Box(
        J.TENON_END_X - J.SHOULDER_X, J.TENON_W, HALF_T)
    p.label, p.color = "half_a", "#7a4f37"
    return p


ORANGE, BLUE, GREY = "#f28c28", "#3d7cc9", "#5f6b75"


def _nest(mirror):
    return finish(nest_solid(), "nest_b" if mirror else "nest_a", GREY, mirror,
                  "B" if mirror else "A", (-16.0, 50.0, TOP))


def _template(mirror):
    return finish(template_solid(), "template_b" if mirror else "template_a", ORANGE, mirror,
                  "B" if mirror else "A", (-16.0, 50.0, PLATE_T))


@model
def nest_a():
    return _nest(False)


@model
def nest_b():
    return _nest(True)


@model
def template_a():
    return _template(False)


@model
def template_b():
    return _template(True)


@model
def carrier():
    c = carrier_solid()
    c.label, c.color = "carrier", BLUE
    return c


@model
def carrier_print():
    """Upside down: the face that slides on the template prints as a clean top surface;
    short supports under the pocket floor."""
    c = bd.Rot(180, 0, 0) * carrier_solid()
    c = bd.Pos(0, 0, -c.bounding_box().min.Z) * c
    c.label, c.color = "carrier", BLUE
    return c


@model
def depth_gauge():
    g = gauge_solid()
    g.label, g.color = "depth_gauge", GREY
    return g


@model
def groove_jig_assembly():
    """Half A in its nest, template on top, carrier in the slot partway along."""
    nest = _nest(False)
    piece = half_piece()
    plate = bd.Pos(0, 0, TOP) * _template(False)
    path = groove_path()
    p, n = path[int(0.55 * len(path))]
    ang = math.degrees(math.atan2(n[1], n[0])) - 90
    car = bd.Pos(p[0], p[1], TOP + PLATE_T) * bd.Rot(0, 0, ang + 180) * carrier_solid()
    car.label, car.color = "carrier", BLUE
    bit = bd.Pos(p[0], p[1], TOP - GROOVE_D + 15) * bd.Cylinder(GROOVE_W / 2, 30)
    bit.label, bit.color = "bit", "#c9ccd1"
    return bd.Compound(children=[nest, piece, plate, car, bit], label="groove_jig")


if __name__ == "__main__":
    nest_a()
    nest_b()
    template_a()
    template_b()
    carrier()
    carrier_print()
    depth_gauge()
    groove_jig_assembly()
