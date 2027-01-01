# TPU trail clog, US men's 10

Vented outer shell with a sole traced from reference photos. Right and left shoe plus bungee toggles.
Unworn prototype: nothing here has been printed or walked in yet.

| File | What |
| --- | --- |
| `print/shoe_right_US10M.stl`, `print/shoe_left_US10M.stl` | One shoe each, already turned to fit a 256 mm bed |
| `print/cord_toggles_plate.stl` | 6 cord locks (3 grips, 2 of each) and 2 cord-end bells |

## Size
Insole 280 mm (US 10 / EU 43 / 28 cm on the size chart), 103 mm wide inside at the ball, about 298 mm long outside.

## Printing
- **Keep the STL's rotation.** At about 45 degrees it is 238 x 235 mm. Laid straight it is too long for the bed.
- Put it on the plate as it loads, sole down. One shoe per plate. Brim 4 mm or less.
- TPU 95A, dried, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 12 % gyroid. Use the slicer's own TPU preset for temperature and speed.
- Supports on (35 degree threshold): they hold the roof of the toe box and the raised toe and heel.
  Test slices in PrusaSlicer: grid supports were clean (487 g, 50 h a shoe); tree supports were lighter
  (385 g, 40 h) but it reported a few lost branches. With tree, check the preview for gaps under the toe roof.
  Pull the inner ones out through the throat.
- Toggles: same TPU, no supports, 100 % infill.
- Print the toggles first: small, and they show whether the TPU settings are right.

## Cord
Eyelets are 5.4 mm, side-lug tunnels 4.6 mm. Both were checked clear for a 4.4 mm straight rod. The toggles suit 3 mm cord.
Lock grip is marked with dots: 1 loose, 2 normal, 3 tight. Squeeze the long ends to slide it.
Thread both cord ends through the lock, then the bell, knot them together and pull the knot into the bell.

## Rebuild
`pip install numpy scipy scikit-image scikit-fmm trimesh manifold3d matplotlib networkx`

    python src/make_shoe.py OUT          # INSOLE outline, EYELET, CORD_TUNNEL are at the top of the file
    python src/make_toggles.py OUT --cord 3.0
