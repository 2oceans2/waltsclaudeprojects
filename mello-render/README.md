# MELLO in a mid-century Caribbean modern room

Photoreal Blender renders of the MELLO lamp (rev P-22.6) at full size, 5x the 1:5 prototype
(about 2 m tall), in a gallery-like Caribbean modern living room after the Design Miami
references:

- a deep-green limewash feature wall with a salon hang of naive Caribbean-style paintings
  (generated stand-ins by `make_textures.py`, not real artworks);
- white walls, a white quarter-arc breeze-block panel and a black gallery track with spots;
- a salt-and-pepper terrazzo platform over an oak plank floor;
- a white boucle club chair with bent mahogany arms, a honey-teak sideboard, a mahogany
  pedestal table, a colonial planter's chair with cane, a fluted mahogany cabinet and a white
  wire chair and plant stand;
- a palm, snake plants and trailing pothos.

The lamp materials follow the workshop prototype: pinkish-red cedar stems and warm off-white
white-cement concrete with small bug holes.

```bash
cad run mello-render/render_room.py          # finals -> renders/mello_caribbean_modern_*.png
cad run mello-render/render_room.py draft    # quick low-sample drafts
cad run mello-render/render_room.py lamp     # one shot only (wide | lamp)
python3 mello-render/make_textures.py        # regenerate paintings and cane textures
```

## How the lamp is assembled

| Part | Source | Placement |
|---|---|---|
| Concrete base | `models/01-concrete-base-surrogate.stl` | stem socket (60, 52 mm) on the stem axis |
| Lower stem | rebuilt, 23 mm rounded square, 6.35 mm roundovers | 29 to 211 mm |
| Curved stem | rebuilt, same section, on `router-radius-jig/data/stem_centerline.json` | 211 mm joint up to the head shoulder, 64 mm from the axis |
| Cobrahead | `models/04-cobrahead-shell.stl`, flipped dome-up | socket centre on the 382 mm tenon line; crown at 403 mm |
| Mask diffuser | `models/08-tabless-mask-clear-pla.stl`, flipped | hangs from the head rim, centred on the bowl |

The stem STLs (`02`, `03`) are an older 22 / 17.2 mm revision, so the stems are rebuilt at the
current 23 mm rounded-square section (two 23 x 11.5 mm halves). The assembled height (15.87 in) and reach
(10.28 in) then match the assembled drawing.
