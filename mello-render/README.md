# MELLO in a mid-century Caribbean modern room

Photoreal Blender renders of the MELLO lamp (rev P-22.6) at full size, 5x the 1:5 prototype
(about 2 m tall), standing in a living room built from mid-century Caribbean modern cues:

- a breeze-block (claustra) screen wall throwing patterned sunlight across the floor;
- teal jalousie louvres in a mahogany frame;
- exposed mahogany ceiling beams, lime-plaster walls and a terrazzo floor;
- a cane-and-mahogany lounge chair, a credenza, glazed ceramics and potted tropical plants.

```bash
cad run mello-render/render_room.py          # finals -> renders/mello_caribbean_modern_*.png
cad run mello-render/render_room.py draft    # quick low-sample drafts
```

## How the lamp is assembled

| Part | Source | Placement |
|---|---|---|
| Concrete base | `models/01-concrete-base-surrogate.stl` | stem socket (60, 52 mm) on the stem axis |
| Lower stem | rebuilt, 22.6 mm round | 29 to 211 mm |
| Curved stem | rebuilt, 22.6 mm round, on `router-radius-jig/data/stem_centerline.json` | 211 mm joint up to the head shoulder, 64 mm from the axis |
| Cobrahead | `models/04-cobrahead-shell.stl`, flipped dome-up | socket centre on the 382 mm tenon line; crown at 403 mm |
| Mask diffuser | `models/08-tabless-mask-clear-pla.stl`, flipped | hangs from the head rim, centred on the bowl |

The stem STLs (`02`, `03`) are an older 22 / 17.2 mm revision, so the stems are rebuilt at the
current uniform 0.890 in (22.6 mm) section. The assembled height (15.87 in) and reach
(10.28 in) then match the assembled drawing.
