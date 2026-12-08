"""Cut template for one half of the MELLO curved stem, 23 mm wide.

A flat 8 mm plate the exact outline of a half (body and head tenon). Use it to trace the
part onto the board for the bandsaw, then tape it to the rough-cut part and flush-trim on
the router table with a bearing-guided flush-trim bit.

It is flat and the same both ways up: "A" side up for half A, flip it to "B" for half B
(the halves are mirror images). Three small holes on the centreline let you mark the
channel's line with an awl; the channel later cuts those marks away.

Inside corners at the tenon shoulders come out with the bit's radius: square them with a
chisel or saw.

Check: cad model dfm "$ID" --process printing --technology fdm --material petg
"""

import build123d as bd
from cad import model

import curved_stem_jig as J

HALF_W = 23.0
THICK = 8.0
HOLE_D = 2.0


def outline_face():
    body = bd.Polygon(*J.offset_outline(HALF_W / 2), align=None)
    tenon = bd.Pos((J.SHOULDER_X - 1 + J.TENON_END_X) / 2, J.TENON_Y_C) * bd.Rectangle(
        J.TENON_END_X - J.SHOULDER_X + 1, J.TENON_W)
    faces = (body + tenon).faces()
    assert len(faces) == 1, f"outline split into {len(faces)} faces"
    return faces[0]


@model
def cut_template():
    plate = bd.extrude(outline_face(), THICK, dir=(0, 0, 1))
    c = J.centerline()
    for p in (c[0], c[len(c) // 2], (J.SHOULDER_X - 8, J.TENON_Y_C)):
        q = (p[0], max(p[1], 12.0))
        plate -= bd.Pos(q[0], q[1], THICK / 2) * bd.Cylinder(HOLE_D / 2, THICK + 2)
    x = c[0][0]
    a = bd.Pos(x, 45, THICK) * bd.Rot(0, 0, 90) * bd.Text("A  UP", font_size=9, font_style=bd.FontStyle.BOLD)
    plate -= bd.extrude(a, -0.8)
    b = bd.Pos(x, 45, 0) * bd.Rot(0, 180, 90) * bd.Text("B  UP", font_size=9, font_style=bd.FontStyle.BOLD)
    plate -= bd.extrude(b, -0.8)
    plate.label, plate.color = "cut_template", "#f28c28"
    return plate


if __name__ == "__main__":
    cut_template()
