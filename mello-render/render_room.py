# /// script
# dependencies = ["cad[blender]"]
# ///
"""MELLO floor lamp in a mid-century Caribbean modern living room.

    cad run mello-render/render_room.py              # final stills
    cad run mello-render/render_room.py draft        # quick low-sample stills

The lamp is the 1:5 prototype (rev P-22.6) scaled up 5x to full size, about 2 m tall.
The base, head and mask come from the STLs in models/. The two stems are rebuilt at the
current uniform 22.6 mm (0.890 in) round section, because the stem STLs are an older
revision. The stems follow the stem centreline taken from the cut template.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DRAFT = "draft" in sys.argv[1:]
S = 5 / 1000  # prototype mm -> full-size metres

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection


# ----------------------------------------------------------------- helpers ----
def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def principled(name, color, rough=0.5, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    return m


def nodes(m):
    t = m.node_tree
    return t, t.nodes, t.links, t.nodes["Principled BSDF"]


def wood(name, light, dark, scale=6.0, rough=0.4, coat=0.3, axis="Z"):
    """Wood: fine streaky grain along the length over a broad figure, with the gloss
    of an oiled finish varying with the grain."""
    m = principled(name, light, rough, coat=coat)
    t, n, l, b = nodes(m)
    b.inputs["Coat Roughness"].default_value = 0.12
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    k = 0.04
    mp.inputs["Scale"].default_value = {"X": (k, 1, 1), "Y": (1, k, 1), "Z": (1, 1, k)}[axis]
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    streak = n.new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value = scale * 6
    streak.inputs["Detail"].default_value = 12
    streak.inputs["Roughness"].default_value = 0.65
    figure = n.new("ShaderNodeTexWave")
    figure.wave_type = "RINGS"
    figure.inputs["Scale"].default_value = scale * 0.6
    figure.inputs["Distortion"].default_value = 9
    figure.inputs["Detail"].default_value = 4
    for tex in (streak, figure):
        l.new(mp.outputs["Vector"], tex.inputs["Vector"])
    mix = n.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    mix.inputs[1].default_value = 0.55
    l.new(streak.outputs["Fac"], mix.inputs[0])
    fig = n.new("ShaderNodeMath")
    fig.operation = "MULTIPLY"
    fig.inputs[1].default_value = 0.45
    l.new(figure.outputs["Fac"], fig.inputs[0])
    l.new(fig.outputs[0], mix.inputs[2])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb(dark), 1)
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[1].color = (*srgb(light), 1)
    ramp.color_ramp.elements[1].position = 0.7
    l.new(mix.outputs[0], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    rr = n.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = rough + 0.12
    rr.inputs["To Max"].default_value = rough - 0.08
    l.new(mix.outputs[0], rr.inputs["Value"])
    l.new(rr.outputs["Result"], b.inputs["Roughness"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    l.new(streak.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def speckled(name, color, rough, bump_strength, scale, var=0.08):
    """Cast-concrete / plaster look: noisy value variation and a fine bump."""
    m = principled(name, color, rough)
    t, n, l, b = nodes(m)
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 8
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    c = srgb(color)
    mix.inputs[6].default_value = (*[x * (1 - var * 3) for x in c], 1)
    mix.inputs[7].default_value = (*[min(1, x * (1 + var)) for x in c], 1)
    l.new(nz.outputs["Fac"], mix.inputs[0])
    l.new(mix.outputs[2], b.inputs["Base Color"])
    pores = n.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = scale * 12
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    l.new(pores.outputs["Distance"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    rr = n.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = rough - 0.08
    rr.inputs["To Max"].default_value = min(1, rough + 0.08)
    l.new(nz.outputs["Fac"], rr.inputs["Value"])
    l.new(rr.outputs["Result"], b.inputs["Roughness"])
    return m


def fabric(name, color, scale=900):
    """Woven linen: sheen, full roughness and a fine weave bump."""
    m = principled(name, color, 1.0)
    t, n, l, b = nodes(m)
    b.inputs["Sheen Weight"].default_value = 0.6
    b.inputs["Sheen Tint"].default_value = (*srgb(color), 1)
    wv1 = n.new("ShaderNodeTexWave")
    wv1.bands_direction = "X"
    wv2 = n.new("ShaderNodeTexWave")
    wv2.bands_direction = "Y"
    add = n.new("ShaderNodeMath")
    for w in (wv1, wv2):
        w.inputs["Scale"].default_value = scale
        l.new(w.outputs["Fac"], add.inputs[0 if w is wv1 else 1])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 8
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    c = srgb(color)
    mix.inputs[6].default_value = (*[x * 0.85 for x in c], 1)
    mix.inputs[7].default_value = (*c, 1)
    l.new(nz.outputs["Fac"], mix.inputs[0])
    l.new(mix.outputs[2], b.inputs["Base Color"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    l.new(add.outputs[0], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def terrazzo():
    """Cream terrazzo with scattered chips of grey, terracotta, green and black."""
    m = principled("terrazzo", "#e9e1d3", 0.22, coat=0.4)
    t, n, l, b = nodes(m)
    tc = n.new("ShaderNodeTexCoord")
    out_col = None
    layers = [(38, "#8c8a86", 0.18), (55, "#b4583a", 0.12), (47, "#5d7a62", 0.12),
              (90, "#2b2a28", 0.10), (70, "#cfc6b6", 0.2)]
    prev = None
    for i, (sc, c, size) in enumerate(layers):
        v = n.new("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = sc
        v.inputs["Randomness"].default_value = 1
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (i * 3.1, i * 1.7, 0)
        l.new(tc.outputs["Object"], mp.inputs["Vector"])
        l.new(mp.outputs["Vector"], v.inputs["Vector"])
        # a chip where the distance to the cell point is small, for a random subset of cells
        lt = n.new("ShaderNodeMath")
        lt.operation = "LESS_THAN"
        lt.inputs[1].default_value = size
        l.new(v.outputs["Distance"], lt.inputs[0])
        keep = n.new("ShaderNodeMath")
        keep.operation = "LESS_THAN"
        keep.inputs[1].default_value = 0.45
        sep = n.new("ShaderNodeSeparateColor")
        l.new(v.outputs["Color"], sep.inputs["Color"])
        l.new(sep.outputs[0], keep.inputs[0])
        both = n.new("ShaderNodeMath")
        both.operation = "MULTIPLY"
        l.new(lt.outputs[0], both.inputs[0])
        l.new(keep.outputs[0], both.inputs[1])
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        l.new(both.outputs[0], mix.inputs[0])
        if prev is None:
            mix.inputs[6].default_value = (*srgb("#e9e1d3"), 1)
        else:
            l.new(prev, mix.inputs[6])
        mix.inputs[7].default_value = (*srgb(c), 1)
        prev = mix.outputs[2]
    l.new(prev, b.inputs["Base Color"])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3
    nz.inputs["Detail"].default_value = 6
    rr = n.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.12
    rr.inputs["To Max"].default_value = 0.32
    l.new(nz.outputs["Fac"], rr.inputs["Value"])
    l.new(rr.outputs["Result"], b.inputs["Roughness"])
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 400
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.02
    l.new(fine.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def obj(name, mesh_or_none, mat=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, mesh_or_none)
    col.objects.link(o)
    o.location = loc
    if mat is not None and o.data is not None:
        o.data.materials.append(mat)
    return o


def box(name, size, loc, mat, bevel=None, soft=False):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    o = obj(name, me, mat, loc)
    if bevel is None:
        bevel = min(0.003, min(size) / 4)
    for p in me.polygons:
        p.use_smooth = True
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 4 if soft else 2
    mod.harden_normals = not soft
    if soft:
        sub = o.modifiers.new("soft", "SUBSURF")
        sub.levels = sub.render_levels = 2
    return o


def cyl(name, r, h, loc, mat, verts=48, r2=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return obj(name, me, mat, loc)


def stl(path, name, mat):
    bpy.ops.wm.stl_import(filepath=str(path))
    o = bpy.context.selected_objects[0]
    o.name = name
    o.data.materials.clear()
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(35))
    return o


def tube(name, pts, r, mat):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 8
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    return obj(name, cu, mat)


# ------------------------------------------------------------------ the lamp --
# lamp parts are modelled in prototype mm, so their textures are scaled for mm
concrete = speckled("concrete", "#a39f96", 0.82, 0.25, 0.04)
concrete_head = speckled("concrete_head", "#aca89f", 0.78, 0.25, 0.04)
stem_wood = wood("stem_walnut", "#63432c", "#2f1d11", scale=0.018, rough=0.5, axis="Z", coat=0.15)

mask = bpy.data.materials.new("mask_frosted_pla")
mask.use_nodes = True
t, n, l, b = nodes(mask)
b.inputs["Base Color"].default_value = (*srgb("#fff3dc"), 1)
b.inputs["Roughness"].default_value = 0.45
b.inputs["Transmission Weight"].default_value = 0.85
b.inputs["Subsurface Weight"].default_value = 0.2
b.inputs["Emission Color"].default_value = (*srgb("#ffc98a"), 1)
b.inputs["Emission Strength"].default_value = 0.25

lamp = bpy.data.objects.new("MELLO", None)
col.objects.link(lamp)

M = Path(HERE / "models")
# Base: 140 x 104 x 29 mm, socket centre at (60, 52) -> stem axis at the origin.
base = stl(M / "01-concrete-base-surrogate.stl", "base", concrete)
base.location = (-60, -52, 0)
# Head: printed upside down; flip about its long axis so the dome is up. Socket on
# x = 0 at (y 44, z 21) -> after the flip the socket centre sits 10 mm above the rim.
head = stl(M / "04-cobrahead-shell.stl", "head", concrete_head)
SHOULDER = 64.0  # head socket face, mm from the stem axis
CL_Z = 382.0     # head tenon centreline height (15.039 in)
head.rotation_euler = (math.pi, 0, 0)
head.location = (SHOULDER, 44, CL_Z - 10 + 31)
# Mask: flange down in the STL; flip so it hangs from the head rim, centred on the bowl.
mk = stl(M / "08-tabless-mask-clear-pla.stl", "mask", mask)
mk.rotation_euler = (math.pi, 0, 0)
bowl_cx = SHOULDER + (15 + 136.5) / 2
mk.location = (bowl_cx - 108.93 / 2, 64.55 / 2, CL_Z - 10 + 1.5)

# Stems: uniform 22.6 mm round. Lower stem 29 -> 211 mm, curved stem on the template
# centreline from the 211 mm joint up and over to the head shoulder.
R = 22.6 / 2
tube("stem_lower", [(0, 0, 29), (0, 0, 211)], R, stem_wood)
cl = json.loads((ROOT / "router-radius-jig/data/stem_centerline.json").read_text())["points"]
pts = [(x - 8.6, 0, 211 + y) for x, y in cl]
pts = [p for i, p in enumerate(pts) if i == 0 or (Vector(p) - Vector(pts[i - 1])).length > 0.5]
tube("stem_upper", pts, R, stem_wood)
# thin dark reveal at the middle joint
cyl("joint_line", R + 0.05, 0.6, (0, 0, 211), principled("reveal", "#2a1a10", 0.6))

for o in list(col.objects):
    if o is not lamp and o.parent is None and o.name in (
            "base", "head", "mask", "stem_lower", "stem_upper", "joint_line"):
        o.parent = lamp
lamp.scale = (S, S, S)
LAMP_AT = Vector((1.05, 0.75, 0.0))
lamp.location = LAMP_AT
lamp.rotation_euler = (0, 0, math.radians(200))

# warm COB light under the head, aimed down through the mask
cob = bpy.data.lights.new("cob", "AREA")
cob.shape = "DISK"
cob.size = 0.25
cob.energy = 90
cob.color = srgb("#ffc184")
cob_o = obj("cob", cob)
cob_o.parent = lamp
cob_o.location = (bowl_cx, 0, CL_Z - 10 - 38)
cob_o.scale = (1 / S, 1 / S, 1 / S)
inner = bpy.data.lights.new("cob_inner", "POINT")
inner.shadow_soft_size = 0.03
inner.energy = 25
inner.color = srgb("#ffc184")
io = obj("cob_inner", inner)
io.parent = lamp
io.location = (bowl_cx, 0, CL_Z - 10 - 12)
io.scale = (1 / S, 1 / S, 1 / S)

# ------------------------------------------------------------------ the room --
floor_m = terrazzo()
plaster = speckled("lime_plaster", "#efe6d6", 0.9, 0.08, 1.2, var=0.03)
breeze = speckled("breeze_block", "#ece4d4", 0.85, 0.1, 6.0, var=0.05)
mahogany = wood("mahogany", "#7a3b22", "#3e1a0e", scale=4, axis="X", coat=0.5)
mahogany_v = wood("mahogany_v", "#7a3b22", "#3e1a0e", scale=4, axis="Z", coat=0.5)
teal = principled("louvre_teal", "#2f6f6a", 0.5, coat=0.2)

FL_X, FL_Y = 7.0, 6.0
box("floor", (FL_X, FL_Y, 0.04), (0.3, 0.2, -0.02), floor_m)
ROOM_H = 3.1
brass_strip = principled("brass_strip", "#b8955a", 0.35, metal=1.0)
for i in range(-3, 4):
    box("divider_x", (0.004, FL_Y, 0.002), (0.3 + i * 1.2, 0.2, 0.0005), brass_strip, bevel=0.0005)
for j in range(-2, 3):
    box("divider_y", (FL_X, 0.004, 0.002), (0.3, 0.2 + j * 1.2, 0.0005), brass_strip, bevel=0.0005)
WALL_Y = 2.1   # back wall face
SCREEN_X = -2.4  # breeze-block screen on the left

# back wall with a wide opening filled with jalousie louvres
wall_t = 0.2
OPEN_X0, OPEN_X1, OPEN_Z0, OPEN_Z1 = 0.65, 2.65, 0.55, 2.45
box("wall_back_l", (OPEN_X0 - SCREEN_X, wall_t, ROOM_H), ((SCREEN_X + OPEN_X0) / 2, WALL_Y + wall_t / 2, ROOM_H / 2), plaster)
box("wall_back_r", (1.4, wall_t, ROOM_H), (OPEN_X1 + 0.7, WALL_Y + wall_t / 2, ROOM_H / 2), plaster)
box("wall_back_low", (OPEN_X1 - OPEN_X0, wall_t, OPEN_Z0), ((OPEN_X0 + OPEN_X1) / 2, WALL_Y + wall_t / 2, OPEN_Z0 / 2), plaster)
box("wall_back_top", (OPEN_X1 - OPEN_X0, wall_t, ROOM_H - OPEN_Z1), ((OPEN_X0 + OPEN_X1) / 2, WALL_Y + wall_t / 2, (ROOM_H + OPEN_Z1) / 2), plaster)
box("wall_right", (wall_t, 5.0, ROOM_H), (3.3, WALL_Y - 2.5, ROOM_H / 2), plaster)
# mahogany frame and teal jalousie slats (open, tilted), three bays
fr = 0.06
for x in (OPEN_X0 + fr / 2, (2 * OPEN_X0 + OPEN_X1) / 3, (OPEN_X0 + 2 * OPEN_X1) / 3, OPEN_X1 - fr / 2):
    box("jal_mullion", (fr, 0.12, OPEN_Z1 - OPEN_Z0), (x, WALL_Y + 0.1, (OPEN_Z0 + OPEN_Z1) / 2), mahogany_v)
for z in (OPEN_Z0 + fr / 2, OPEN_Z1 - fr / 2):
    box("jal_rail", (OPEN_X1 - OPEN_X0, 0.12, fr), ((OPEN_X0 + OPEN_X1) / 2, WALL_Y + 0.1, z), mahogany)
n_sl = 17
for i in range(n_sl):
    z = OPEN_Z0 + 0.12 + i * (OPEN_Z1 - OPEN_Z0 - 0.2) / (n_sl - 1)
    s = box("jal_slat", (OPEN_X1 - OPEN_X0 - 0.1, 0.1, 0.012), ((OPEN_X0 + OPEN_X1) / 2, WALL_Y + 0.1, z), teal, bevel=0.003)
    s.rotation_euler = (math.radians(-55), 0, 0)

# breeze-block screen wall: 'circle in square' blocks, 30 x 30 x 12 cm
blk = 0.3
me = bpy.data.meshes.new("bb")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.12, blk, blk), verts=bm.verts)
bm.to_mesh(me)
bm.free()
block = obj("breeze_block", me, breeze)
hole = cyl("bb_hole", blk * 0.4, 0.3, (0, 0, 0), None, verts=40)
hole.rotation_euler = (0, math.radians(90), 0)
mod = block.modifiers.new("hole", "BOOLEAN")
mod.object = hole
mod.operation = "DIFFERENCE"
hub = cyl("bb_hub", blk * 0.13, 0.1, (0, 0, 0), breeze, verts=32)
hub.rotation_euler = (0, math.radians(90), 0)
bpy.context.view_layer.objects.active = block
bpy.ops.object.select_all(action="DESELECT")
block.select_set(True)
bpy.ops.object.modifier_apply(modifier="hole")
bpy.data.objects.remove(hole)
# join the hub with four spokes into the block
spokes = []
for a in (45, 135):
    sp = box("spoke", (0.06, blk * 1.3, 0.035), (0, 0, 0), breeze)
    sp.rotation_euler = (math.radians(a), 0, 0)
    spokes.append(sp)
bpy.ops.object.select_all(action="DESELECT")
for o in [block, hub, *spokes]:
    o.select_set(True)
bpy.context.view_layer.objects.active = block
bpy.ops.object.join()
nx, nz = int((WALL_Y + 1.4) / blk) + 1, int(ROOM_H / blk) + 1
block.location = (SCREEN_X - 0.06, -1.3 + blk / 2, blk / 2)
arr = block.modifiers.new("rows", "ARRAY")
arr.relative_offset_displace = (0, 1, 0)
arr.count = nx
arr2 = block.modifiers.new("cols", "ARRAY")
arr2.relative_offset_displace = (0, 0, 1)
arr2.count = nz

# ceiling with exposed mahogany beams
box("ceiling", (FL_X, FL_Y, 0.1), (0.3, 0.2, ROOM_H + 0.05), plaster)
for i in range(7):
    box("beam", (FL_X, 0.12, 0.2), (0.3, -2.2 + i * 0.72, ROOM_H - 0.1), mahogany)

# ------------------------------------------------------------- furniture -----
cane = principled("cane", "#d6b98a", 0.6)
t, n, l, b = nodes(cane)
ch = n.new("ShaderNodeTexChecker")
ch.inputs["Scale"].default_value = 220
ch.inputs["Color1"].default_value = (*srgb("#dcc293"), 1)
ch.inputs["Color2"].default_value = (*srgb("#a9844f"), 1)
l.new(ch.outputs["Color"], b.inputs["Base Color"])
holes = n.new("ShaderNodeTexVoronoi")
holes.inputs["Scale"].default_value = 160
holes.feature = "DISTANCE_TO_EDGE"
thr = n.new("ShaderNodeMath")
thr.operation = "GREATER_THAN"
thr.inputs[1].default_value = 0.22
l.new(holes.outputs["Distance"], thr.inputs[0])
inv = n.new("ShaderNodeMath")
inv.operation = "SUBTRACT"
inv.inputs[0].default_value = 1
l.new(thr.outputs[0], inv.inputs[1])
l.new(inv.outputs[0], b.inputs["Alpha"])

cushion = fabric("cushion_linen", "#c9a067", scale=1400)  # mustard linen


def lounge_chair(at, yaw):
    """A low mahogany-framed lounge chair with a cane back and a linen seat cushion."""
    root = bpy.data.objects.new("lounge_chair", None)
    col.objects.link(root)
    parts = []
    W, D = 0.74, 0.8
    for sx in (-1, 1):
        x = sx * W / 2
        # side frame: front leg, back leg (raked), arm
        parts.append(cyl("leg_f", 0.022, 0.62, (x, -D / 2 + 0.06, 0.31), mahogany_v, r2=0.016))
        lb = cyl("leg_b", 0.022, 0.86, (x, D / 2 - 0.12, 0.4), mahogany_v, r2=0.016)
        lb.rotation_euler = (math.radians(-18), 0, 0)
        parts.append(lb)
        parts.append(box("arm", (0.07, D * 0.95, 0.03), (x, -0.02, 0.62), mahogany, bevel=0.01))
        parts.append(box("rail", (0.04, D * 0.85, 0.05), (x, 0.0, 0.3), mahogany, bevel=0.01))
    parts.append(box("seat_cane", (W - 0.04, D * 0.78, 0.02), (0, -0.02, 0.33), cane))
    parts.append(box("seat_cushion", (W - 0.08, D * 0.72, 0.11), (0, -0.04, 0.405), cushion, bevel=0.04, soft=True))
    back = box("back_cane", (W - 0.04, 0.02, 0.55), (0, D / 2 - 0.02, 0.62), cane)
    back.rotation_euler = (math.radians(-18), 0, 0)
    parts.append(back)
    bf = box("back_frame", (W, 0.04, 0.05), (0, D / 2 + 0.07, 0.88), mahogany, bevel=0.01)
    bf.rotation_euler = (math.radians(-18), 0, 0)
    parts.append(bf)
    pillow = box("pillow", (W * 0.7, 0.12, 0.32), (0, D / 2 - 0.12, 0.62), cushion, bevel=0.055, soft=True)
    pillow.rotation_euler = (math.radians(-18), 0, 0)
    parts.append(pillow)
    for p in parts:
        p.parent = root
    root.location = at
    root.rotation_euler = (0, 0, yaw)
    return root


lounge_chair((0.15, 0.25, 0), math.radians(-20))

# credenza against the back wall, left of the louvres
cz = box("credenza", (1.7, 0.46, 0.52), (-1.25, WALL_Y - 0.25, 0.48), mahogany, bevel=0.008)
for i in range(4):
    box("credenza_door", (0.4, 0.01, 0.44), (-1.25 - 0.63 + i * 0.42, WALL_Y - 0.485, 0.48), mahogany_v, bevel=0.004)
    cyl("pull", 0.008, 0.06, (-1.25 - 0.63 + i * 0.42 + (0.15 if i % 2 else -0.15), WALL_Y - 0.495, 0.48),
        principled("brass", "#c9a45c", 0.3, metal=1.0))
for x in (-2.0, -0.5):
    for y in (WALL_Y - 0.43, WALL_Y - 0.07):
        lg = cyl("credenza_leg", 0.018, 0.24, (x, y, 0.11), mahogany_v, r2=0.012)
# ceramics on the credenza
glaze = principled("glaze_cobalt", "#1f4e8c", 0.15, coat=0.6)
glaze2 = principled("glaze_sand", "#d8c3a0", 0.3, coat=0.4)
cyl("vase_tall", 0.07, 0.42, (-1.75, WALL_Y - 0.25, 0.95), glaze, r2=0.035)
cyl("bowl", 0.14, 0.08, (-1.2, WALL_Y - 0.22, 0.78), glaze2, r2=0.17)
for i, c in enumerate(("#c24f2a", "#e8dcc4", "#2e5e4e")):
    box("book", (0.3, 0.22, 0.035), (-0.75, WALL_Y - 0.25, 0.757 + i * 0.036), principled("book%d" % i, c, 0.7))

# art above the credenza: a framed abstract in tropical colours
art = principled("art", "#d9a441", 0.7)
t, n, l, b = nodes(art)
wv = n.new("ShaderNodeTexWave")
wv.inputs["Scale"].default_value = 1.2
wv.inputs["Distortion"].default_value = 3
ramp = n.new("ShaderNodeValToRGB")
ramp.color_ramp.interpolation = "CONSTANT"
for pos, c in ((0.0, "#2e5e4e"), (0.35, "#d9a441"), (0.6, "#c24f2a"), (0.8, "#efe6d6")):
    e = ramp.color_ramp.elements.new(pos) if pos not in (0.0,) else ramp.color_ramp.elements[0]
    e.color = (*srgb(c), 1)
ramp.color_ramp.elements[-1].position = 0.95
l.new(wv.outputs["Fac"], ramp.inputs["Fac"])
l.new(ramp.outputs["Color"], b.inputs["Base Color"])
box("art_frame", (0.95, 0.03, 0.7), (-1.25, WALL_Y - 0.02, 1.75), mahogany)
box("art", (0.85, 0.01, 0.6), (-1.25, WALL_Y - 0.04, 1.75), art)

# round sisal rug and a low side table
sisal = fabric("sisal", "#c8ad84", scale=300)
t, n, l, b = nodes(sisal)
wv = n.new("ShaderNodeTexWave")
wv.wave_type = "RINGS"
wv.inputs["Scale"].default_value = 18
rmp = n.new("ShaderNodeValToRGB")
rmp.color_ramp.elements[0].color = (*srgb("#b39669"), 1)
rmp.color_ramp.elements[1].color = (*srgb("#d6be95"), 1)
l.new(wv.outputs["Fac"], rmp.inputs["Fac"])
l.new(rmp.outputs["Color"], b.inputs["Base Color"])
bp = n.new("ShaderNodeBump")
bp.inputs["Strength"].default_value = 0.3
l.new(wv.outputs["Fac"], bp.inputs["Height"])
l.new(bp.outputs["Normal"], b.inputs["Normal"])
cyl("rug", 1.25, 0.012, (0.3, -0.1, 0.006), sisal, verts=96)
cyl("side_table_top", 0.26, 0.035, (-0.75, -0.25, 0.48), mahogany, verts=64)
cyl("side_table_stem", 0.03, 0.44, (-0.75, -0.25, 0.24), mahogany_v)
cyl("side_table_foot", 0.18, 0.025, (-0.75, -0.25, 0.0125), mahogany, verts=64)
cyl("cup", 0.04, 0.09, (-0.83, -0.2, 0.54), glaze2, r2=0.035)
box("table_book", (0.22, 0.16, 0.03), (-0.67, -0.32, 0.512), principled("book_r", "#2e5e4e", 0.7))

# plants: a terracotta pot with broad leaves, in the corner by the screen
terracotta = principled("terracotta", "#b5603c", 0.85)
leaf = principled("leaf", "#2c5a2e", 0.4, coat=0.3)
t, n, l, b = nodes(leaf)
b.inputs["Subsurface Weight"].default_value = 0.15
b.inputs["Transmission Weight"].default_value = 0.08
tc = n.new("ShaderNodeTexCoord")
veins = n.new("ShaderNodeTexWave")
veins.bands_direction = "X"
veins.inputs["Scale"].default_value = 30
veins.inputs["Distortion"].default_value = 1.5
vr = n.new("ShaderNodeValToRGB")
vr.color_ramp.elements[0].color = (*srgb("#244a26"), 1)
vr.color_ramp.elements[1].color = (*srgb("#3d6e3a"), 1)
l.new(tc.outputs["UV"], veins.inputs["Vector"])
l.new(veins.outputs["Fac"], vr.inputs["Fac"])
l.new(vr.outputs["Color"], b.inputs["Base Color"])
vb = n.new("ShaderNodeBump")
vb.inputs["Strength"].default_value = 0.15
l.new(veins.outputs["Fac"], vb.inputs["Height"])
l.new(vb.outputs["Normal"], b.inputs["Normal"])


def leaf_mesh(L, W, droop=0.25, fold=0.18, nu=24, nv=6):
    """A lanceolate leaf along +X: width ~ sin(pi t)^0.7, midrib fold and a droop."""
    me = bpy.data.meshes.new("leaf")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    grid = []
    for i in range(nu + 1):
        t_ = i / nu
        w = W * math.sin(math.pi * min(t_, 0.999)) ** 0.7 * (1 - 0.25 * t_)
        row = []
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            x = L * t_
            y = v * w / 2
            z = abs(v) * w * fold - droop * L * t_ ** 2
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            for lp, (a, c) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (a / nu, c / nv)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def plant(at, n_leaves=9, h=1.3, seed=1):
    import random
    rnd = random.Random(seed)
    cyl("pot", 0.24, 0.42, (at[0], at[1], 0.21), terracotta, r2=0.3)
    cyl("soil", 0.28, 0.01, (at[0], at[1], 0.41), principled("soil", "#2d2118", 1.0))
    for i in range(n_leaves):
        a = 2 * math.pi * i / n_leaves + rnd.uniform(-0.3, 0.3)
        tilt = math.radians(rnd.uniform(15, 55))
        L = h * rnd.uniform(0.6, 1.0)
        tip = Vector((math.sin(tilt) * math.cos(a), math.sin(tilt) * math.sin(a), math.cos(tilt))) * L
        base_ = Vector((at[0], at[1], 0.42))
        tube("plant_stalk", [base_, base_ + tip * 0.62], 0.007, leaf)
        me = leaf_mesh(0.55 * L, 0.17 * L, droop=rnd.uniform(0.15, 0.4))
        lf = obj("leaf", me, leaf, base_ + tip * 0.6)
        d = Vector((tip.x, tip.y, tip.z * 0.55))
        lf.rotation_euler = d.to_track_quat("X", "Z").to_euler()
        lf.rotation_euler.rotate_axis("X", rnd.uniform(-0.5, 0.5))


plant((-1.95, 1.55), n_leaves=12, seed=3)
plant((2.35, 1.5), n_leaves=10, h=1.1, seed=8)

# outside: garden ground and a backdrop of foliage beyond the louvres and the screen
garden = principled("garden", "#4a6b3a", 0.9)
box("garden_ground", (20, 20, 0.02), (0, 0, -0.06), garden)
foliage = bpy.data.materials.new("foliage")
foliage.use_nodes = True
t, n, l, b = nodes(foliage)
vz = n.new("ShaderNodeTexVoronoi")
vz.inputs["Scale"].default_value = 14
fb = n.new("ShaderNodeBump")
fb.inputs["Strength"].default_value = 0.8
l.new(vz.outputs["Distance"], fb.inputs["Height"])
l.new(fb.outputs["Normal"], b.inputs["Normal"])
rm = n.new("ShaderNodeValToRGB")
rm.color_ramp.elements[0].color = (*srgb("#1f3d22"), 1)
rm.color_ramp.elements[1].color = (*srgb("#7ea35a"), 1)
l.new(vz.outputs["Distance"], rm.inputs["Fac"])
l.new(rm.outputs["Color"], b.inputs["Base Color"])
b.inputs["Roughness"].default_value = 0.7
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1)
bush_src = bpy.context.active_object
tex = bpy.data.textures.new("canopy", "CLOUDS")
tex.noise_scale = 0.18
tex.noise_depth = 4
dsp = bush_src.modifiers.new("lumps", "DISPLACE")
dsp.texture = tex
dsp.strength = 0.45
bpy.context.view_layer.objects.active = bush_src
bpy.ops.object.modifier_apply(modifier="lumps")
bush_mesh = bush_src.data
bpy.data.objects.remove(bush_src)
for p in bush_mesh.polygons:
    p.use_smooth = True
bush_mesh.materials.append(foliage)
import random
rr = random.Random(5)
for i in range(26):
    side = i % 2
    if side:   # behind the back wall
        p = (rr.uniform(-2, 4), rr.uniform(4.6, 7.5), rr.uniform(0.3, 2.5))
    else:      # beyond the screen, kept low so the sun still reaches the blocks
        p = (rr.uniform(-8, -4.4), rr.uniform(-3, 4), rr.uniform(-0.6, 0.0))
    b_ = obj("bush", bush_mesh, None, p)
    s = rr.uniform(0.7, 1.25)
    b_.scale = (s, s, s * rr.uniform(0.8, 1.4))

# ------------------------------------------------------------------ lighting --
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
sky = world.node_tree.nodes.new("ShaderNodeTexSky")
for kind in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
    try:
        sky.sky_type = kind
        break
    except TypeError:
        continue
if hasattr(sky, "sun_disc"):
    sky.sun_disc = False
if hasattr(sky, "sun_elevation"):
    sky.sun_elevation = math.radians(30)
    sky.sun_rotation = math.radians(170)
world.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.12

# late-afternoon sun, low from the garden side, raking through the breeze blocks
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 4.2
sun.angle = math.radians(0.8)
sun.color = srgb("#ffdcb0")
sun_o = obj("sun", sun)
sun_o.rotation_euler = (math.radians(60), 0, math.radians(-100))

# soft bounce from the louvres
fill = bpy.data.lights.new("fill", "AREA")
fill.size = 2.0
fill.energy = 45
fill.color = srgb("#ffe7c8")
fo = obj("fill", fill, None, ((OPEN_X0 + OPEN_X1) / 2, WALL_Y - 0.3, 1.5))
fo.rotation_euler = (math.radians(-90), 0, 0)

# ------------------------------------------------------------------- cameras --
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.compositor_device = "CPU"
scene.cycles.samples = 32 if DRAFT else 320
scene.cycles.adaptive_threshold = 0.02 if DRAFT else 0.008
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 12
scene.cycles.diffuse_bounces = 6
scene.cycles.glossy_bounces = 6
scene.cycles.transmission_bounces = 10
scene.cycles.transparent_max_bounces = 16
scene.cycles.sample_clamp_indirect = 8
scene.cycles.blur_glossy = 0.5
scene.view_settings.exposure = 0.1
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x = 960 if DRAFT else 1920
scene.render.resolution_y = 600 if DRAFT else 1200


def camera(name, loc, target, lens, fstop=4.0):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = fstop
    o = obj(name, cam, None, loc)
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.dof.focus_distance = d.length
    return o


shots = {
    "wide": (camera("cam_wide", (2.55, -3.35, 1.35), (-0.35, 0.6, 1.05), 26), (1920, 1200)),
    "lamp": (camera("cam_lamp", (-0.55, -1.75, 1.1), (0.75, 0.6, 1.08), 33, 2.8), (1200, 1500)),
}
OUT = HERE / "renders"
OUT.mkdir(exist_ok=True)
for key, (cam, (w, h)) in shots.items():
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = (w // 2, h // 2) if DRAFT else (w, h)
    scene.render.filepath = str(OUT / (f"draft_{key}.png" if DRAFT else f"mello_caribbean_modern_{key}.png"))
    bpy.ops.render.render(write_still=True)
    print("wrote", scene.render.filepath)
