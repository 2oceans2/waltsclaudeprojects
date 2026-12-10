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


def wood(name, light, dark, scale=6.0, rough=0.45, coat=0.3, axis="Z"):
    """Wood grain: stretched noise driving a two-tone ramp, with a little bump."""
    m = principled(name, light, rough, coat=coat)
    t, n, l, b = nodes(m)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    sx = {"X": (0.08, 1, 1), "Y": (1, 0.08, 1), "Z": (1, 1, 0.08)}[axis]
    mp.inputs["Scale"].default_value = sx
    wv = n.new("ShaderNodeTexWave")
    wv.wave_type = "RINGS"
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = 6
    wv.inputs["Detail"].default_value = 3
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb(dark), 1)
    ramp.color_ramp.elements[1].color = (*srgb(light), 1)
    ramp.color_ramp.elements[0].position = 0.25
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], wv.inputs["Vector"])
    l.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    l.new(wv.outputs["Fac"], bump.inputs["Height"])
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
    return m


def obj(name, mesh_or_none, mat=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, mesh_or_none)
    col.objects.link(o)
    o.location = loc
    if mat is not None and o.data is not None:
        o.data.materials.append(mat)
    return o


def box(name, size, loc, mat, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    o = obj(name, me, mat, loc)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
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
stem_wood = wood("stem_walnut", "#70472b", "#4e301b", scale=0.05, axis="Z", coat=0.35)

mask = bpy.data.materials.new("mask_frosted_pla")
mask.use_nodes = True
t, n, l, b = nodes(mask)
b.inputs["Base Color"].default_value = (*srgb("#fff3dc"), 1)
b.inputs["Roughness"].default_value = 0.45
b.inputs["Transmission Weight"].default_value = 0.6
b.inputs["Subsurface Weight"].default_value = 0.4
b.inputs["Emission Color"].default_value = (*srgb("#ffc98a"), 1)
b.inputs["Emission Strength"].default_value = 0.7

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

cushion = principled("cushion_linen", "#e0b15b", 0.85)  # mustard linen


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
    parts.append(box("seat_cushion", (W - 0.08, D * 0.72, 0.1), (0, -0.04, 0.4), cushion, bevel=0.035))
    back = box("back_cane", (W - 0.04, 0.02, 0.55), (0, D / 2 - 0.02, 0.62), cane)
    back.rotation_euler = (math.radians(-18), 0, 0)
    parts.append(back)
    bf = box("back_frame", (W, 0.04, 0.05), (0, D / 2 + 0.07, 0.88), mahogany, bevel=0.01)
    bf.rotation_euler = (math.radians(-18), 0, 0)
    parts.append(bf)
    pillow = box("pillow", (W * 0.7, 0.12, 0.32), (0, D / 2 - 0.12, 0.62), cushion, bevel=0.05)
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
sisal = principled("sisal", "#c8ad84", 0.95)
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
leaf = principled("leaf", "#2f5d34", 0.45, coat=0.2)
t, n, l, b = nodes(leaf)
b.inputs["Subsurface Weight"].default_value = 0.2
b.inputs["Transmission Weight"].default_value = 0.1


def plant(at, n_leaves=9, h=1.3, seed=1):
    import random
    rnd = random.Random(seed)
    cyl("pot", 0.24, 0.42, (at[0], at[1], 0.21), terracotta, r2=0.3)
    cyl("soil", 0.28, 0.01, (at[0], at[1], 0.41), principled("soil", "#2d2118", 1.0))
    for i in range(n_leaves):
        a = 2 * math.pi * i / n_leaves + rnd.uniform(-0.3, 0.3)
        tilt = math.radians(rnd.uniform(35, 65))
        L = h * rnd.uniform(0.6, 1.0)
        tip = Vector((math.sin(tilt) * math.cos(a), math.sin(tilt) * math.sin(a), math.cos(tilt))) * L
        base_ = Vector((at[0], at[1], 0.42))
        tube("plant_stalk", [base_, base_ + tip * 0.7], 0.008, leaf)
        me = bpy.data.meshes.new("leaf")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=1)
        bmesh.ops.scale(bm, vec=(0.36 * L, 0.1 * L, 0.006), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        lf = obj("leaf", me, leaf, base_ + tip * 0.95)
        droop = Vector((tip.x, tip.y, tip.z * 0.4))
        lf.rotation_euler = droop.to_track_quat("X", "Z").to_euler()


plant((-1.95, 1.55), seed=3)
plant((2.35, 1.5), n_leaves=7, h=1.0, seed=8)

# outside: garden ground and a backdrop of foliage beyond the louvres and the screen
garden = principled("garden", "#4a6b3a", 0.9)
box("garden_ground", (20, 20, 0.02), (0, 0, -0.06), garden)
foliage = bpy.data.materials.new("foliage")
foliage.use_nodes = True
t, n, l, b = nodes(foliage)
vz = n.new("ShaderNodeTexVoronoi")
vz.inputs["Scale"].default_value = 3.5
rm = n.new("ShaderNodeValToRGB")
rm.color_ramp.elements[0].color = (*srgb("#1f3d22"), 1)
rm.color_ramp.elements[1].color = (*srgb("#7ea35a"), 1)
l.new(vz.outputs["Distance"], rm.inputs["Fac"])
l.new(rm.outputs["Color"], b.inputs["Base Color"])
b.inputs["Roughness"].default_value = 0.7
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
bush_mesh = bpy.context.active_object.data
bpy.data.objects.remove(bpy.context.active_object)
bush_mesh.materials.append(foliage)
import random
rr = random.Random(5)
for i in range(26):
    side = i % 2
    if side:   # behind the back wall
        p = (rr.uniform(-2, 4), rr.uniform(3.2, 6), rr.uniform(0.3, 2.5))
    else:      # beyond the screen, kept low so the sun still reaches the blocks
        p = (rr.uniform(-7, -3.6), rr.uniform(-3, 4), rr.uniform(-0.6, 0.0))
    b_ = obj("bush", bush_mesh, None, p)
    s = rr.uniform(0.7, 1.6)
    b_.scale = (s, s, s * rr.uniform(0.8, 1.4))

# ------------------------------------------------------------------ lighting --
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*srgb("#bcd2e6"), 1)
bg.inputs["Strength"].default_value = 0.45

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
scene.cycles.samples = 24 if DRAFT else 128
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x = 960 if DRAFT else 1920
scene.render.resolution_y = 600 if DRAFT else 1200


def camera(name, loc, target, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = 4.0
    o = obj(name, cam, None, loc)
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.dof.focus_distance = d.length
    return o


shots = {
    "wide": (camera("cam_wide", (2.55, -3.35, 1.35), (-0.35, 0.6, 1.05), 26), (1920, 1200)),
    "lamp": (camera("cam_lamp", (-0.55, -1.75, 1.1), (0.75, 0.6, 1.08), 33), (1200, 1500)),
}
OUT = HERE / "renders"
OUT.mkdir(exist_ok=True)
for key, (cam, (w, h)) in shots.items():
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = (w // 2, h // 2) if DRAFT else (w, h)
    scene.render.filepath = str(OUT / (f"draft_{key}.png" if DRAFT else f"mello_caribbean_modern_{key}.png"))
    bpy.ops.render.render(write_still=True)
    print("wrote", scene.render.filepath)
