# MELLO curved stem jigs

Templates and 3D-printed jigs for the **upper (curved) stem** of the MELLO lamp, from the curve in
`MELLO-CURVED-STEM-CUT-TEMPLATE.pdf` (Upper A's centreline):

1. **Channel jig**, for a palm router: cuts the wire channel in each half before glue-up.
2. **Roundover jig**, for the router table: rounds the four long edges after glue-up.

0. **Cut template**: the half's outline, as a printed plate and as a 1:1 paper PDF.

Each half is **23 mm wide × 11.5 mm thick**, so the glued stem is **23 × 23 mm**.

---

## 0. Cut template

![cut template](cut_template.png)

### Files (`print/cut_template/`)

| File | What |
| --- | --- |
| `cut_template.3mf` / `.stl` / `.step` | 8 mm plate, the exact outline of one half (body and head tenon). Print flat, no supports. 93 × 183 mm. |
| `MELLO-CURVED-STEM-CUT-TEMPLATE-23mm.pdf` | 1:1 paper version, halves A and B side by side, with the channel line. US Letter, print at 100 %, then check the 2 in bar. |

### Using the printed template

1. **Half A:** "A UP" side up. **Half B:** flip it over to "B UP". The halves are mirror images, so
   one template does both.
2. Trace around it onto the board. Mark the channel's line through the three small holes with an
   awl; the channel cuts those marks away later.
3. Bandsaw just outside the line.
4. Stick the template to the rough part with double-sided tape and flush-trim on the router table
   with a bearing-guided flush-trim bit, bearing on the template. Or sand to the line.
5. The inside corners at the tenon shoulders come out with the bit's radius: square them with a
   chisel or saw.

Source: `src/cut_template.py` (plate), `src/cut_template_pdf.py` (PDF).

Source: `src/groove_jig.py` and `src/curved_stem_jig.py` (build123d / text-to-cad). Every size is
a named constant at the top of each file.

---

## 1. Channel jig (Ryobi PCL424B palm router)

![channel jig](channel_jig.png)

Cuts the template's blue groove, **1/4 in wide × 1/8 in deep**, on the glue face of each half, along
the centreline from the bottom end out through the tenon end. That's one pass, at the router's
1/8 in per-pass limit.

### Files (`print/channel_jig/`)

| File | What | Print |
| --- | --- | --- |
| `nest_a` / `nest_b` | Tray with a pocket for half A / half B, glue face up | As is, no supports |
| `template_a` / `template_b` | Plate with the guide slot; sits on the nest's 4 pegs | As is, no supports |
| `carrier` | Holds the router's clear D-shaped sub-base; collar rides in the slot | As oriented (upside down); supports on the build plate only, under the pocket floor |
| `depth_gauge` | U-block for setting the bit depth | As is |
| `channel_jig_assembly.step` | Everything together, for reference | — |

Nest and template are 161 × 251 mm, which needs a 256 mm bed (Bambu X1/P1/A1 and similar), or the
diagonal of a smaller one. A and B are mirror images, because the halves are.

### How it works

- The **nest** holds the half in a pocket exactly its shape, with the glue face flush with the
  nest's top. The tenon end of the pocket is kept full width, so a half fits whether or not its
  tenon is cut yet. Channels past both ends let the bit spin free off the wood, and finger notches
  lift the half out.
- The **template** drops onto the nest's pegs. Its slot follows the groove's centreline and runs
  10 mm past each end of the half.
- The **carrier** takes the router: a boss on top fits the sub-base's 43 mm bit hole, which centres
  the carrier on the bit, and a lip around the D-shape keeps it square. The **14 mm collar**
  underneath rides in the slot, so the bit follows the centreline.

### Using it

1. Put the carrier on the router's sub-base, boss in the bit hole. A few strips of double-sided
   tape between them keep it there.
2. **Set the depth:** stand the carrier on the depth gauge, with the collar in the notch, and lower
   the bit until it just touches the bench. That's the plate's 6 mm plus 3.2 mm (1/8 in).
3. Lay half A in nest A, glue face up. Put template A on the pegs.
4. Set the router down with the collar in the slot at the **bottom end** (over the run-out channel),
   start it, and slide it along the slot to the tenon end. Keep the carrier flat on the template.
   Switch off at the end of the slot before lifting.
5. Half B: nest B and template B.

---

## 2. Roundover jig (router table)

![roundover jig](jig_side1.png)

### Files (`print/roundover_jig/`)

| File | What |
| --- | --- |
| `curved_stem_jig_side1.3mf` / `.stl` | Jig 1, already turned upside down for printing |
| `curved_stem_jig_side2.3mf` / `.stl` | Jig 2, the mirror image, for the stem's other face |
| `*.step` | Both jigs in their working orientation, for editing |

### Sized for

- Glued stem **23 × 23 mm**, centred on the template's centreline
- Head tenon from the pattern: 16.5 mm long, 10.2 mm wide, 11.2 mm thick, centred. If your tenon
  is bigger now that the stem is thicker, change `TENON_W` / `TENON_T` in `src/curved_stem_jig.py`.
- **1/4 in roundover** bit with a 1/2 in bearing (cutter relief is cut for up to 1/4 in, 6.35 mm)

### How it works

The stem lies flat on the router table. The jig sits on top of it: the strip presses it down,
and the tall fin is your handle, well above the bit. Two end blocks reach down beside the stem's
ends, flush with its edges:

- the **bottom block** (35 mm long) is the lead-in and lead-out at the stem's lower end.
- the **top block** wraps the head tenon. It stops the bearing from dropping into the tenon
  shoulder, gives a lead-in and lead-out there, and locates the stem in the jig.

Both blocks are chamfered back along their bottom edges so the cutter never touches them.

### Using it

1. Stick double-sided carpet tape (or PSA sandpaper) on the strip's underside.
2. Lay the stem flat on the router table and press jig 1 down on top of it, with the tenon in the
   pocket and the bottom block against the stem's lower end.
3. Feed against the bit's rotation (right to left in front of the bit), keeping the bearing on the
   stem the whole way:
   - **outer edge:** start on the bottom block, finish on the top block.
   - **inner edge:** start on the top block, finish on the bottom block.
4. Take the stem off, turn it over, and do the other two edges with **jig 2**.

### Printing

PETG or PLA, 4 walls, 25 % infill or more. Print it as the 3MF is oriented, fin down on the
plate: the clamping face then prints as a clean top surface, and nothing needs supports. Each jig
is 108 × 218 × 61 mm.

---

## Animation

`renders/jig_demo.glb` is the roundover jig at work (it plays in any glTF viewer);
`renders/render_demo.py` renders it to `renders/jig_demo.mp4` with Blender.
