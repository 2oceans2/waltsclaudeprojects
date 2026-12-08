"""Write the 1:1 paper cut template (US Letter PDF) for the curved stem halves at 23 mm wide.

    cad run src/cut_template_pdf.py   ->  print/cut_template/MELLO-CURVED-STEM-CUT-TEMPLATE-23mm.pdf
"""
from pathlib import Path

import curved_stem_jig as J

HALF_W = 23.0
GROOVE_W = 6.35
PT = 72 / 25.4
OUT = Path(__file__).resolve().parent.parent / "print" / "cut_template" / "MELLO-CURVED-STEM-CUT-TEMPLATE-23mm.pdf"


def outline():
    n = len(J.centerline())
    pts = J.offset_outline(HALF_W / 2)         # inner bottom -> shoulder, then outer shoulder -> bottom
    t = [(J.SHOULDER_X, J.TENON_Y_C - J.TENON_W / 2), (J.TENON_END_X, J.TENON_Y_C - J.TENON_W / 2),
         (J.TENON_END_X, J.TENON_Y_C + J.TENON_W / 2), (J.SHOULDER_X, J.TENON_Y_C + J.TENON_W / 2)]
    return pts[:n] + t + pts[n:]


def groove():
    return J.centerline() + [(J.TENON_END_X, J.TENON_Y_C)]


def path(points, ox, oy, mirror, close):
    s = []
    for i, (x, y) in enumerate(points):
        X = ox + (-x if mirror else x) * PT
        Y = oy + y * PT
        s.append(f"{X:.2f} {Y:.2f} {'m' if i == 0 else 'l'}")
    return "\n".join(s) + ("\nh" if close else "")


def text(x, y, size, s, bold=False):
    s = s.replace("(", r"\(").replace(")", r"\)")
    return f"BT /{'F2' if bold else 'F1'} {size} Tf {x:.1f} {y:.1f} Td ({s}) Tj ET"


def page():
    ops = []
    left = -(J.centerline()[0][0] - HALF_W / 2)              # outer edge sits at x = -2.9 mm
    places = [("UPPER A / GLUE FACE UP", 36 + left * PT, False),
              ("UPPER B / GLUE FACE UP", 612 - 36 - left * PT, True)]
    oy = 150
    for title, ox, mirror in places:
        ops.append("0.886 0.929 0.945 RG %.2f w 0 J 1 j" % (GROOVE_W * PT))
        ops.append(path(groove(), ox, oy, mirror, False) + "\nS")
        ops.append("0.157 0.471 0.580 RG 0.6 w [3 2] 0 d")
        ops.append(path(groove(), ox, oy, mirror, False) + "\nS")
        ops.append("[] 0 d 0 0 0 RG 0.8 w 0 J 0 j")
        ops.append(path(outline(), ox, oy, mirror, True) + "\nS")
        tx = (ox if not mirror else ox - 92 * PT) + 4
        ops.append("0 0 0 rg " + text(tx, oy + 190 * PT, 10, title, bold=True))
    ops.append("0 0 0 rg " + text(36, 750, 18, "UPPER STEM / CURVED - CUT TEMPLATE, 23 mm WIDE", bold=True))
    ops.append(text(36, 732, 9, "Two mirrored GLUE-FACE-UP patterns. Each half 23 mm wide x 11.5 mm thick. "
                                "Turn B over onto A for assembly; the outlines must match."))
    ops.append(text(36, 720, 9, "Head tenon 16.5 mm long x 10.2 mm wide (as the original pattern). "
                                "Blue band: wire channel, 1/4 in wide x 1/8 in deep, cut before glue-up."))
    ops.append(text(36, 110, 9, "Cut just outside the line, then flush-trim to it, or sand to the line."))
    ops.append("0.141 0.224 0.259 RG 1 w 36 90 m 180 90 l S 0.65 w 36 85 m 36 95 l S 180 85 m 180 95 l S")
    ops.append(text(190, 87, 9, "Check bar must measure exactly 2 inches"))
    ops.append(text(36, 60, 8, "US Letter | Print Actual Size / 100% | Turn off Fit or Shrink"))
    return "\n".join(ops)


def write_pdf(content, out):
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>",
        f"<< /Length {len(content.encode())} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
    ]
    data = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    data += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print("wrote", out)


if __name__ == "__main__":
    write_pdf(page(), OUT)
