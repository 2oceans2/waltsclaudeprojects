"""Router-table roundover jig for the MELLO upper (curved) lamp stem.

How it is used
--------------
The glued-up curved stem lies flat on the router table. The jig sits on top of it:
a strip shaped like the stem presses it down, a tall fin is the handle, and two end
blocks reach down beside the stem's ends. The blocks' side faces are flush with the
stem's edges, so the roundover bit's bearing rides onto a block before the cut starts
and off onto the other block after it ends. The top block also wraps the square head
tenon, so the bearing can't drop into the tenon shoulder, and the tenon locates the
stem in the jig. The lower edges of both blocks are chamfered back so the cutter
never touches them.

Jig 1 rounds the two edges of the stem's face that is down on the table. Flip the
stem over and use jig 2 (the mirror image) for the other two edges.

Geometry comes from the stem's centreline in MELLO-CURVED-STEM-CUT-TEMPLATE.pdf, with
the stem width changed to 22.6 mm. Coordinates: XY is the table, the stem's outer
bottom corner is near the origin, Z is height above the table.

Check: cad model dfm "$ID" --process printing --technology fdm --material petg
"""

import json
import math
from pathlib import Path

import build123d as bd
from cad import model
from cad.build123d import memo

DATA = Path(__file__).resolve().parent.parent / "data" / "stem_centerline.json"

# --- the stem -----------------------------------------------------------------
STEM_W = 23.0          # in-plane width of the curved stem (measured)
STEM_T = 23.0          # glued-up thickness: two 11.5 mm halves (measured)
SHOULDER_X = 72.6      # tenon shoulder, along the stem's top run
TENON_END_X = 89.6     # end of the head tenon
TENON_Y_C = 171.0      # tenon centre (the stem's centreline on the top run)
TENON_W = 10.2         # tenon width in plane (from the pattern)
TENON_T = 11.18        # tenon thickness: two 0.220 in cheeks, centred

# --- the bit ------------------------------------------------------------------
BIT_R = 6.35           # roundover radius the blocks are relieved for (1/4 in)

# --- the jig ------------------------------------------------------------------
STRIP_T = 8.0          # clamp strip on top of the stem
STRIP_INSET = 0.0      # strip is flush with the stem's edge
TAPER = 3.0            # 45 degree flare from strip to fin (prints without supports)
TOP_Z = 62.0           # top of the handle fin above the table
BLOCK_GAP = 1.0        # end blocks stop this far above the table: the strip clamps
TOP_BLOCK_GAP = 2.5    # the top block stops higher, so the walls beside the tenon keep 1.5 mm under the relief
LEAD_IN = 35.0         # bottom block length past the stem's end
LEAD_OUT_X = 105.0     # top block reaches this far
FIT = 0.3              # clearance around the tenon


def centerline():
    pts = json.loads(DATA.read_text())["points"]
    pts = [p for p in pts if p[0] < SHOULDER_X - 0.5]
    return pts + [[SHOULDER_X, TENON_Y_C]]


def offset_outline(half):
    """Closed outline of the stem body (bottom end to shoulder), half-width `half`."""
    c = centerline()
    n = len(c)
    left, right = [], []
    for i in range(n):
        a = c[max(i - 1, 0)]
        b = c[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L      # left of travel = outside of the curve
        left.append((c[i][0] + nx * half, c[i][1] + ny * half))
        right.append((c[i][0] - nx * half, c[i][1] - ny * half))
    return (left + right[::-1])[::-1]   # counter-clockwise, so extrudes go up +Z


def stem_face(half):
    return bd.Polygon(*offset_outline(half), align=None)


def footprint_parts(overlap):
    """Plan shapes of the jig: the strip over the stem and the two flush end blocks,
    each block reaching `overlap` mm back over the stem so the pieces fuse."""
    c0 = centerline()[0]
    strip = stem_face(STEM_W / 2 - STRIP_INSET)
    bottom = bd.Pos(c0[0], (overlap - LEAD_IN) / 2) * bd.Rectangle(STEM_W, LEAD_IN + overlap)
    top = bd.Pos((SHOULDER_X - overlap + LEAD_OUT_X) / 2, TENON_Y_C) * bd.Rectangle(
        LEAD_OUT_X - SHOULDER_X + overlap, STEM_W)
    return [strip, bottom, top]


def footprint():
    faces = sum(footprint_parts(2), start=bd.Sketch()).faces()
    assert len(faces) == 1, f"footprint split into {len(faces)} faces"
    return faces[0]


def relief(p0, p1):
    """45 degree wedge along a bearing face from p0 to p1 at table level: clears the cutter."""
    a = BIT_R + 0.5
    side = a * math.sqrt(2)
    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0)
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    bar = bd.Box(length, side, side)
    bar = bd.Rot(45, 0, 0) * bar
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, 0) * bd.Rot(0, 0, ang) * bar


@memo
def jig_solid():
    fp = footprint()
    z_strip = STEM_T
    z_flare = STEM_T + STRIP_T

    strip = bd.Pos(0, 0, z_strip) * bd.extrude(fp, STRIP_T)
    # 45 degree flare from strip to fin; tapered piece by piece (the kernel refuses
    # the merged outline), with the blocks overlapping far enough to leave no notch
    flare = None
    for f in footprint_parts(4 * TAPER):
        piece = bd.extrude(f, TAPER, taper=45)
        flare = piece if flare is None else flare + piece
    flare = bd.Pos(0, 0, z_flare) * flare
    fin_face = bd.offset(fp, -TAPER)
    fin = bd.Pos(0, 0, z_flare + TAPER) * bd.extrude(fin_face, TOP_Z - z_flare - TAPER)

    c0 = centerline()[0]
    h = STEM_W / 2
    bottom_block = bd.Pos(c0[0], -LEAD_IN / 2, (BLOCK_GAP + z_strip) / 2) * bd.Box(
        STEM_W, LEAD_IN, z_strip - BLOCK_GAP)
    top_block = bd.Pos((SHOULDER_X + LEAD_OUT_X) / 2, TENON_Y_C, (TOP_BLOCK_GAP + z_strip) / 2) * bd.Box(
        LEAD_OUT_X - SHOULDER_X, STEM_W, z_strip - TOP_BLOCK_GAP)

    body = strip + flare + fin + bottom_block + top_block

    # head tenon pocket, open to the table so the jig drops straight down over it
    tenon_top = STEM_T - (STEM_T - TENON_T) / 2 + FIT
    slot_len = TENON_END_X - SHOULDER_X + 2 * FIT
    body -= bd.Pos(SHOULDER_X + slot_len / 2, TENON_Y_C, (tenon_top - 1) / 2) * bd.Box(
        slot_len, TENON_W + 2 * FIT, tenon_top + 1)

    # cutter relief along every face the bearing rides
    xo, xi = c0[0] - h, c0[0] + h
    yo, yi = TENON_Y_C + h, TENON_Y_C - h
    for p0, p1 in [((xo, -LEAD_IN - 1), (xo, 0)), ((xi, -LEAD_IN - 1), (xi, 0)),
                   ((SHOULDER_X, yo), (LEAD_OUT_X + 1, yo)),
                   ((SHOULDER_X, yi), (LEAD_OUT_X + 1, yi))]:
        body -= relief(p0, p1)
    return body


def label(body, text, mirrored):
    """Deboss a label on the fin's outer side, over the straight leg."""
    c0 = centerline()[0]
    x = c0[0] - STEM_W / 2 + STRIP_INSET + TAPER   # fin's outer side face
    z = (STEM_T + STRIP_T + TAPER + TOP_Z) / 2
    if mirrored:
        plane = bd.Plane(origin=(-x, 38, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    else:
        plane = bd.Plane(origin=(x, 38, z), x_dir=(0, -1, 0), z_dir=(-1, 0, 0))
    txt = plane * bd.Text(text, font_size=16, font_style=bd.FontStyle.BOLD)
    return body - bd.extrude(txt, -1.0)


def stem_reference():
    """The stem itself, for looking at the fit (not printed)."""
    s = bd.extrude(stem_face(STEM_W / 2), STEM_T)
    s += bd.Pos((SHOULDER_X + TENON_END_X) / 2, TENON_Y_C, STEM_T / 2) * bd.Box(
        TENON_END_X - SHOULDER_X, TENON_W, TENON_T)
    s.label = "stem"
    s.color = "#8a5a3b"
    return s


def finished(mirrored):
    body = jig_solid()
    if mirrored:
        body = body.mirror(bd.Plane.YZ)
    body = label(body, "2" if mirrored else "1", mirrored)
    body.label = "jig_side2" if mirrored else "jig_side1"
    body.color = "#f28c28"
    return body


def for_printing(body):
    """Upside down, fin on the bed: the clamp face prints as a clean top surface."""
    flipped = bd.Rot(0, 180, 0) * body
    bb = flipped.bounding_box()
    return bd.Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * flipped


@model
def jig_side1():
    return finished(False)


@model
def jig_side2():
    return finished(True)


@model
def jig_with_stem():
    j = finished(False)
    return bd.Compound(children=[j, stem_reference()])


@model
def jig_side1_print():
    b = for_printing(finished(False))
    b.label, b.color = "jig_side1", "#f28c28"
    return b


@model
def jig_side2_print():
    b = for_printing(finished(True))
    b.label, b.color = "jig_side2", "#f28c28"
    return b


if __name__ == "__main__":
    jig_side1()
    jig_side2()
    jig_with_stem()
    jig_side1_print()
    jig_side2_print()
