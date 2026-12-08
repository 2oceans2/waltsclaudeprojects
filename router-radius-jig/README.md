# Curved stem roundover jig (router table)

A holder for rounding over the four long edges of the MELLO **upper (curved) stem** on a router
table with a bearing-guided roundover bit, the way the straight stems were done against the fence.

![jig](jig_side1.png)

## Files (`print/`)

| File | What |
| --- | --- |
| `curved_stem_jig_side1.3mf` / `.stl` | Jig 1, already turned upside down for printing |
| `curved_stem_jig_side2.3mf` / `.stl` | Jig 2, the mirror image, for the stem's other face |
| `*.step` | Both jigs in their working orientation, for editing |

Source: `src/curved_stem_jig.py` (build123d / text-to-cad). Every size is a constant at the top.

## Sized for

- The curve of **Upper A** from `MELLO-CURVED-STEM-CUT-TEMPLATE.pdf` (its centreline)
- Stem **22.6 mm wide**, centred on that centreline; **17.2 mm thick** glued up (2 × 0.339 in)
- Head tenon from the pattern: 16.5 mm long, 10.2 mm wide, 11.2 mm thick, centred
- **1/4 in roundover** bit with a bearing (cutter relief is cut for up to 1/4 in, 6.35 mm)

## How it works

The stem lies flat on the router table. The jig sits on top of it: the strip presses it down,
and the tall fin is your handle, 30 mm above the bit. Two end blocks reach down beside the stem's
ends, flush with its edges:

- the **bottom block** (35 mm long) is the lead-in: start the bearing on it, then feed onto the stem.
- the **top block** wraps the head tenon. It stops the bearing from dropping into the tenon shoulder,
  runs on as a lead-out, and locates the stem in the jig.

Both blocks are chamfered back along their bottom edges so the cutter never touches them.

## Using it

1. Stick double-sided carpet tape (or PSA sandpaper) on the strip's underside.
2. Lay the stem flat on the router table and press jig 1 down on top of it, with the tenon in the
   pocket and the bottom block against the stem's lower end.
3. Feed against the bit's rotation (right to left in front of the bit), keeping the bearing on the
   stem the whole way:
   - **outer edge:** start on the bottom block, finish on the top block.
   - **inner edge:** start on the top block, finish on the bottom block.
4. Take the stem off, turn it over, and do the other two edges with **jig 2**.

## Printing

PETG or PLA, 4 walls, 25 % infill or more. Print it as the 3MF is oriented, fin down on the
plate: the clamping face then prints as a clean top surface, and nothing needs supports. Each jig
is 108 × 217 × 54 mm, so it fits a 220 mm bed lengthwise or on the diagonal.
