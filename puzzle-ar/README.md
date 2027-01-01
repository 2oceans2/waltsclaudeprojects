# Roaring Twenties alive

AR companion for a 1000 piece New York detective jigsaw. Each of the 21 cases you
close wakes one piece of the city: 9 buildings rise like a pop-up book and 12
vehicles drive, sail or fly.

- `site/` is the page: flat map, live camera and still photo modes (three.js + MindAR).
- `tools/build_assets.py` straightens the puzzle picture and cuts out the pieces.
- `tools/compile_targets.mjs` builds the image tracking data.

The artwork belongs to Quokka, so the picture, cut-outs and tracking data are
git-ignored and must not be committed to this public repo. To rebuild them:

```bash
python3 tools/build_assets.py path/to/source.jpg site/assets
```

```bash
node tools/compile_targets.mjs site path/to/node_modules
```

The coordinates in `build_assets.py` fit the store listing image, which lacks the
top and right of the puzzle. Replace them when straight-down photos are available.
