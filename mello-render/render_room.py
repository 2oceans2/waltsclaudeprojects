# /// script
# dependencies = ["cad[blender]"]
# ///
"""MELLO floor lamp in a mid-century Caribbean modern interior.

    python3 mello-render/make_textures.py            # paintings + cane (once)
    cad run mello-render/render_room.py              # final stills
    cad run mello-render/render_room.py draft        # quick low-sample stills
    cad run mello-render/render_room.py draft lamp   # one shot only (wide | lamp)

The room follows the Design Miami "Caribbean Modern" interiors:
- a mottled deep-green limewash wall with a salon hang of naive paintings;
- white walls with a quarter-arc breeze-block panel;
- a salt-and-pepper terrazzo platform on an oak floor;
- dark mahogany colonial and deco pieces (a planter's chair, a pedestal table and a
  fluted cabinet), a honey-teak sideboard and a deco club chair;
- a white wire chair and plant stand, palms, pothos and snake plants;
- bright gallery daylight with track spots.

The lamp is the 1:5 prototype (rev P-22.6) scaled 5x to full size, about 2 m tall. The
base, head and mask come from the STLs in models/. The stems are rebuilt as the real
ones are made: a 23 mm square with a 1/4 in roundover, in a red cedar-like wood. They
follow the stem centreline from the cut template.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEX = HERE / "textures"
DRAFT = "draft" in sys.argv[1:]
S = 5 / 1000  # prototype mm -> full-size metres
FZ = 0.08     # top of the terrazzo platform

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection


# ===================================================================== helpers ==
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


def ramp_node(n, stops):
    r = n.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    for i, (pos, c) in enumerate(stops):
        e = els[i] if i < len(els) else els.new(pos)
        e.position = pos
        e.color = (*srgb(c), 1)
    return r


def wood(name, light, dark, scale=6.0, rough=0.4, coat=0.3, axis="Z", mid=None, stretch=0.04):
    """Wood: fine streaky grain along the length over a broad figure; gloss varies
    with the grain like an oiled finish."""
    m = principled(name, light, rough, coat=coat)
    t, n, l, b = nodes(m)
    b.inputs["Coat Roughness"].default_value = 0.15
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    k = stretch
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
    stops = [(0.3, dark), (0.7, light)] if mid is None else [(0.28, dark), (0.5, mid), (0.72, light)]
    ramp = ramp_node(n, stops)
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
    """Paint / plaster: noisy value variation and a fine bump."""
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


def cast_concrete(name, scale):
    """White-cement casting as in the workshop photo: warm off-white, matte, gentle
    cloudiness and scattered small bug holes."""
    m = principled(name, "#e4ddd0", 0.88)
    t, n, l, b = nodes(m)
    cloud = n.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value = scale
    cloud.inputs["Detail"].default_value = 6
    base = ramp_node(n, [(0.35, "#d6cebf"), (0.65, "#ece6da")])
    l.new(cloud.outputs["Fac"], base.inputs["Fac"])
    holes = n.new("ShaderNodeTexVoronoi")
    holes.inputs["Scale"].default_value = scale * 9
    hole = n.new("ShaderNodeMapRange")       # 1 inside a bug hole, 0 elsewhere
    hole.inputs["From Min"].default_value = 0.09
    hole.inputs["From Max"].default_value = 0.05
    l.new(holes.outputs["Distance"], hole.inputs["Value"])
    keep = n.new("ShaderNodeMath")            # only a few cells get a hole
    keep.operation = "LESS_THAN"
    keep.inputs[1].default_value = 0.22
    sep = n.new("ShaderNodeSeparateColor")
    l.new(holes.outputs["Color"], sep.inputs["Color"])
    l.new(sep.outputs[0], keep.inputs[0])
    hm = n.new("ShaderNodeMath")
    hm.operation = "MULTIPLY"
    l.new(hole.outputs["Result"], hm.inputs[0])
    l.new(keep.outputs[0], hm.inputs[1])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    l.new(hm.outputs[0], mix.inputs[0])
    l.new(base.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*srgb("#8f877a"), 1)
    l.new(mix.outputs[2], b.inputs["Base Color"])
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = scale * 40
    add = n.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = -1.0
    l.new(hm.outputs[0], add.inputs[0])
    l.new(fine.outputs["Fac"], add.inputs[2])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    l.new(add.outputs[0], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def fabric(name, color, scale=900, sheen=0.6):
    """Woven cloth: sheen, full roughness and a fine weave bump."""
    m = principled(name, color, 1.0)
    t, n, l, b = nodes(m)
    b.inputs["Sheen Weight"].default_value = sheen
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
    mix.inputs[6].default_value = (*[x * 0.88 for x in c], 1)
    mix.inputs[7].default_value = (*c, 1)
    l.new(nz.outputs["Fac"], mix.inputs[0])
    l.new(mix.outputs[2], b.inputs["Base Color"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    l.new(add.outputs[0], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def terrazzo():
    """Salt-and-pepper terrazzo: pale grey matrix with dense small black, grey, white
    and beige chips, honed to a soft sheen."""
    m = principled("terrazzo", "#d8d5cf", 0.25, coat=0.25)
    t, n, l, b = nodes(m)
    tc = n.new("ShaderNodeTexCoord")
    layers = [(120, "#262524", 0.16, 0.5), (95, "#6d6a66", 0.15, 0.45), (140, "#f6f4f0", 0.18, 0.5),
              (75, "#b8a68e", 0.12, 0.3), (180, "#3c3a38", 0.15, 0.55), (60, "#8e8a84", 0.1, 0.25)]
    prev = None
    for i, (sc, c, size, frac) in enumerate(layers):
        v = n.new("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = sc
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (i * 3.1, i * 1.7, 0)
        l.new(tc.outputs["Object"], mp.inputs["Vector"])
        l.new(mp.outputs["Vector"], v.inputs["Vector"])
        lt = n.new("ShaderNodeMath")
        lt.operation = "LESS_THAN"
        lt.inputs[1].default_value = size
        l.new(v.outputs["Distance"], lt.inputs[0])
        keep = n.new("ShaderNodeMath")
        keep.operation = "LESS_THAN"
        keep.inputs[1].default_value = frac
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
            mix.inputs[6].default_value = (*srgb("#d8d5cf"), 1)
        else:
            l.new(prev, mix.inputs[6])
        mix.inputs[7].default_value = (*srgb(c), 1)
        prev = mix.outputs[2]
    l.new(prev, b.inputs["Base Color"])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.5
    nz.inputs["Detail"].default_value = 6
    rr = n.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.16
    rr.inputs["To Max"].default_value = 0.36
    l.new(nz.outputs["Fac"], rr.inputs["Value"])
    l.new(rr.outputs["Result"], b.inputs["Roughness"])
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 400
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.02
    l.new(fine.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def oak_planks():
    """Light oak strip floor: brick texture for the boards, grain inside each board."""
    m = wood("oak", "#c99a63", "#9a6a3a", scale=5, rough=0.35, coat=0.35, axis="Y", mid="#b4844f",
             stretch=0.03)
    t, n, l, b = nodes(m)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.pi / 2)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    br = n.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 1.4
    br.inputs["Row Height"].default_value = 0.13
    br.inputs["Mortar Size"].default_value = 0.0015
    br.inputs["Color1"].default_value = (1, 1, 1, 1)
    br.inputs["Color2"].default_value = (0.86, 0.86, 0.86, 1)
    br.inputs["Mortar"].default_value = (0.25, 0.2, 0.15, 1)
    br.offset = 0.37
    l.new(mp.outputs["Vector"], br.inputs["Vector"])
    src = [lk for lk in m.node_tree.links if lk.to_socket == b.inputs["Base Color"]][0].from_socket
    mul = n.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    l.new(src, mul.inputs[6])
    l.new(br.outputs["Color"], mul.inputs[7])
    l.new(mul.outputs[2], b.inputs["Base Color"])
    return m


def obj(name, data, mat=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    col.objects.link(o)
    o.location = loc
    if mat is not None and o.data is not None:
        o.data.materials.append(mat)
    return o


def box(name, size, loc, mat, bevel=None, soft=False, parent=None):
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
    if parent is not None:
        o.parent = parent
    return o


def cyl(name, r, h, loc, mat, verts=48, r2=None, parent=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = obj(name, me, mat, loc)
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width = min(0.002, h / 4, r / 4)
    mod.segments = 2
    mod.harden_normals = True
    if parent is not None:
        o.parent = parent
    return o


def lathe(name, profile, loc, mat, segs=40, parent=None):
    """Solid of revolution from (r, z) pairs, bottom to top (turned legs, pots)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z))
                      for i in range(segs)])
    for a, b_ in zip(rings[:-1], rings[1:]):
        for i in range(segs):
            bm.faces.new((a[i], a[(i + 1) % segs], b_[(i + 1) % segs], b_[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = obj(name, me, mat, loc)
    if parent is not None:
        o.parent = parent
    return o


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


def tube(name, pts, r, mat, profile=None, parent=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    if profile is None:
        cu.bevel_depth = r
        cu.bevel_resolution = 4
    else:
        cu.bevel_mode = "OBJECT"
        cu.bevel_object = profile
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    o = obj(name, cu, mat)
    if parent is not None:
        o.parent = parent
    return o


def profile_curve(name, pts2d):
    prof = bpy.data.curves.new(name, "CURVE")
    sp = prof.splines.new("POLY")
    sp.points.add(len(pts2d) - 1)
    for p, q in zip(sp.points, pts2d):
        p.co = (*q, 0, 1)
    sp.use_cyclic_u = True
    o = obj(name, prof)
    o.hide_render = True
    return o


def rounded_rect(hw, hh, r, n=6):
    pts = []
    for cx, cy, a0 in ((hw - r, hh - r, 0), (-(hw - r), hh - r, 90), (-(hw - r), -(hh - r), 180),
                       (hw - r, -(hh - r), 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def img_mat(name, file, rough=0.6, alpha=False, scale=(1, 1), bump=0.0):
    m = principled(name, "#ffffff", rough)
    t, n, l, b = nodes(m)
    tex = n.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(file))
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (*scale, 1)
    l.new(tc.outputs["UV"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], tex.inputs["Vector"])
    l.new(tex.outputs["Color"], b.inputs["Base Color"])
    if alpha:
        l.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    if bump:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        l.new(tex.outputs["Color"], bp.inputs["Height"])
        l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def plane(name, w, h, loc, mat, rot=(math.pi / 2, 0, 0), parent=None):
    """A w x h rectangle with 0..1 UVs; by default stands upright facing -Y."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [],
                   [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = c
    o = obj(name, me, mat, loc)
    o.rotation_euler = rot
    if parent is not None:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), yaw=0.0):
    e = bpy.data.objects.new(name, None)
    col.objects.link(e)
    e.location = loc
    e.rotation_euler = (0, 0, yaw)
    return e


def torus(r, minor, loc, mat, parent):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=minor, location=loc,
                                     major_segments=64, minor_segments=8)
    o = bpy.context.active_object
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    o.parent = parent
    return o


# ==================================================================== the lamp ==
concrete = cast_concrete("concrete_white", 0.035)         # lamp parts are in prototype mm
cedar = wood("stem_cedar", "#c88a6c", "#7c3b2b", scale=0.03, rough=0.45, coat=0.12, axis="Z",
             mid="#a85f48", stretch=0.015)

mask = bpy.data.materials.new("mask_frosted_pla")
mask.use_nodes = True
t, n, l, b = nodes(mask)
b.inputs["Base Color"].default_value = (*srgb("#fff6e8"), 1)
b.inputs["Roughness"].default_value = 0.45
b.inputs["Transmission Weight"].default_value = 0.85
b.inputs["Subsurface Weight"].default_value = 0.2
b.inputs["Emission Color"].default_value = (*srgb("#ffd29a"), 1)
b.inputs["Emission Strength"].default_value = 0.35

lamp = empty("MELLO")
M = HERE / "models"
base = stl(M / "01-concrete-base-surrogate.stl", "base", concrete)
base.location = (-60, -52, 0)                 # socket centre (60, 52) on the stem axis
head = stl(M / "04-cobrahead-shell.stl", "head", concrete)
SHOULDER = 64.0  # head socket face, mm from the stem axis
CL_Z = 382.0     # head tenon centreline height (15.039 in)
head.rotation_euler = (math.pi, 0, 0)         # printed dome-down; flip dome-up
head.location = (SHOULDER, 44, CL_Z - 10 + 31)
mk = stl(M / "08-tabless-mask-clear-pla.stl", "mask", mask)
mk.rotation_euler = (math.pi, 0, 0)
bowl_cx = SHOULDER + (15 + 136.5) / 2
mk.location = (bowl_cx - 108.93 / 2, 64.55 / 2, CL_Z - 10 + 1.5)

# stem section: 23 mm square with 6.35 mm (1/4 in) roundovers, as made in the workshop
section = profile_curve("stem_section", rounded_rect(11.5, 11.5, 6.35, 8))
tube("stem_lower", [(0, 0, 29), (0, 0, 211)], 0, cedar, profile=section, parent=lamp)
cl = json.loads((ROOT / "router-radius-jig/data/stem_centerline.json").read_text())["points"]
pts = [(x - 8.6, 0, 211 + y) for x, y in cl]
pts = [p for i, p in enumerate(pts) if i == 0 or (Vector(p) - Vector(pts[i - 1])).length > 0.5]
pts.append((SHOULDER + 1.0, 0, pts[-1][2]))
tube("stem_upper", pts, 0, cedar, profile=section, parent=lamp)
for o in (base, head, mk):
    o.parent = lamp

cob = bpy.data.lights.new("cob", "AREA")
cob.shape = "DISK"
cob.size = 0.25
cob.energy = 70
cob.color = srgb("#ffc78e")
cob_o = obj("cob", cob)
cob_o.parent = lamp
cob_o.location = (bowl_cx, 0, CL_Z - 10 - 38)
cob_o.scale = (1 / S, 1 / S, 1 / S)
inner = bpy.data.lights.new("cob_inner", "POINT")
inner.shadow_soft_size = 0.03
inner.energy = 25
inner.color = srgb("#ffc78e")
io = obj("cob_inner", inner)
io.parent = lamp
io.location = (bowl_cx, 0, CL_Z - 10 - 12)
io.scale = (1 / S, 1 / S, 1 / S)

lamp.scale = (S, S, S)
lamp.location = (-1.12, 1.2, FZ)
lamp.rotation_euler = (0, 0, math.radians(-4))

# ==================================================================== the room ==
white_paint = speckled("white_paint", "#f2f0eb", 0.85, 0.05, 1.5, var=0.02)
ceiling_m = speckled("ceiling", "#f6f5f2", 0.9, 0.03, 1.0, var=0.01)

green = principled("green_limewash", "#1e5a37", 0.95)
t, n, l, b = nodes(green)
tc = n.new("ShaderNodeTexCoord")
mp = n.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (1.0, 1.0, 3.5)   # brushing runs mostly horizontal
mp.inputs["Rotation"].default_value = (0, math.radians(20), 0)
l.new(tc.outputs["Object"], mp.inputs["Vector"])
clouds = n.new("ShaderNodeTexNoise")
clouds.inputs["Scale"].default_value = 2.2
clouds.inputs["Detail"].default_value = 10
clouds.inputs["Roughness"].default_value = 0.62
clouds.inputs["Distortion"].default_value = 0.6
l.new(mp.outputs["Vector"], clouds.inputs["Vector"])
gr = ramp_node(n, [(0.3, "#0d3a22"), (0.5, "#1b5a35"), (0.66, "#2e7a4b"), (0.8, "#4f9a68")])
l.new(clouds.outputs["Fac"], gr.inputs["Fac"])
l.new(gr.outputs["Color"], b.inputs["Base Color"])
gb = n.new("ShaderNodeBump")
gb.inputs["Strength"].default_value = 0.08
l.new(clouds.outputs["Fac"], gb.inputs["Height"])
l.new(gb.outputs["Normal"], b.inputs["Normal"])

ROOM_H = 2.95
WALL_Y = 2.0
LEFT_X, RIGHT_X = -3.3, 3.3
GREEN_X0, GREEN_X1 = -1.45, 1.9
BB_X0, BB_X1, BB_Z0 = -3.0, -1.8, 0.35   # breeze-block opening in the back wall
BLK = 0.3
BB_Z1 = BB_Z0 + 6 * BLK

# floors: oak planks with a raised terrazzo platform (exposed terrazzo edge)
box("oak_floor", (8, 9, 0.04), (0, -1.5, -0.02), oak_planks(), bevel=0.001)
terr = terrazzo()
PLAT_Y0 = -1.55
box("terrazzo_platform", (RIGHT_X - LEFT_X, WALL_Y - PLAT_Y0 + 0.2, FZ),
    (0, (WALL_Y + PLAT_Y0) / 2 + 0.1, FZ / 2), terr, bevel=0.004)

wt = 0.18


def wall(name, x0, x1, z0, z1, mat, y=WALL_Y):
    return box(name, (x1 - x0, wt, z1 - z0), ((x0 + x1) / 2, y + wt / 2, (z0 + z1) / 2), mat, bevel=0.002)


wall("wall_l", LEFT_X, BB_X0, 0, ROOM_H, white_paint)
wall("wall_bb_low", BB_X0, BB_X1, 0, BB_Z0, white_paint)
wall("wall_bb_top", BB_X0, BB_X1, BB_Z1, ROOM_H, white_paint)
wall("wall_mid", BB_X1, GREEN_X0, 0, ROOM_H, white_paint)
wall("wall_green", GREEN_X0, GREEN_X1, 0, ROOM_H, green, y=WALL_Y - 0.002)
wall("wall_r", GREEN_X1, RIGHT_X, 0, ROOM_H, white_paint)
box("wall_left_side", (wt, 6, ROOM_H), (LEFT_X - wt / 2, -1.0, ROOM_H / 2), white_paint)
box("wall_right_side", (wt, 6, ROOM_H), (RIGHT_X + wt / 2, -1.0, ROOM_H / 2), white_paint)
box("ceiling", (RIGHT_X - LEFT_X + 0.4, 7, 0.1), (0, -1.0, ROOM_H + 0.05), ceiling_m)
box("soffit", (RIGHT_X - LEFT_X, 0.55, 0.22), (0, WALL_Y - 0.27, ROOM_H - 0.11), ceiling_m, bevel=0.004)

# gallery track with spots aimed at the paintings
black_metal = principled("black_metal", "#141414", 0.35, metal=0.6)
box("track", (5.2, 0.035, 0.03), (0.2, 0.75, ROOM_H - 0.015), black_metal)
for x in (-2.4, -1.2, -0.1, 0.8, 1.6):
    can = cyl("track_spot", 0.035, 0.12, (x, 0.75, ROOM_H - 0.11), black_metal, verts=24)
    can.rotation_euler = (math.radians(-35), 0, 0)
    sl = bpy.data.lights.new("track_light", "SPOT")
    sl.energy = 55
    sl.spot_size = math.radians(42)
    sl.spot_blend = 0.6
    sl.shadow_soft_size = 0.03
    sl.color = srgb("#fff0dc")
    so = obj("track_light", sl, None, (x, 0.8, ROOM_H - 0.16))
    tgt = Vector((x + 0.1, WALL_Y, 1.55))
    so.rotation_euler = (tgt - so.location).to_track_quat("-Z", "Y").to_euler()

# breeze-block panel: quarter-arc blocks, rotated in 2x2 groups so the arcs make circles
bb_mat = speckled("breeze_block", "#f1efea", 0.9, 0.15, 6.0, var=0.03)


def block_mesh():
    me = bpy.data.meshes.new("arc_block")
    bm = bmesh.new()
    d, fr = 0.1, 0.025

    def prism(poly):
        lo = [bm.verts.new((x, -d / 2, z)) for x, z in poly]
        hi = [bm.verts.new((x, d / 2, z)) for x, z in poly]
        bm.faces.new(lo)
        bm.faces.new(list(reversed(hi)))
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))

    h = BLK / 2
    for poly in ([(-h, -h), (h, -h), (h, -h + fr), (-h, -h + fr)], [(-h, h - fr), (h, h - fr), (h, h), (-h, h)],
                 [(-h, -h + fr), (-h + fr, -h + fr), (-h + fr, h - fr), (-h, h - fr)],
                 [(h - fr, -h + fr), (h, -h + fr), (h, h - fr), (h - fr, h - fr)]):
        prism(poly)
    r0, r1, seg = 0.19, 0.215, 16
    arc = [math.pi / 2 * k / seg for k in range(seg + 1)]
    outer = [(-h + r1 * math.cos(a), -h + r1 * math.sin(a)) for a in arc]
    inner = [(-h + r0 * math.cos(a), -h + r0 * math.sin(a)) for a in arc]
    for i in range(seg):
        prism([inner[i], outer[i], outer[i + 1], inner[i + 1]])
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bb_mat)
    return me


block = block_mesh()
for i in range(4):
    for j in range(6):
        o = obj("breeze_block", block, None, (BB_X0 + BLK / 2 + i * BLK, WALL_Y + wt / 2, BB_Z0 + BLK / 2 + j * BLK))
        o.rotation_euler = (0, [0, -math.pi / 2, math.pi / 2, math.pi][(i % 2) + 2 * (j % 2)], 0)

# outside the breeze blocks: bright garden glow and daylight coming through
glow = bpy.data.materials.new("outside_glow")
glow.use_nodes = True
t, n, l, b = nodes(glow)
b.inputs["Base Color"].default_value = (*srgb("#cfe3c8"), 1)
b.inputs["Emission Color"].default_value = (*srgb("#eef4e8"), 1)
b.inputs["Emission Strength"].default_value = 2.5
plane("outside", 2.4, 2.6, ((BB_X0 + BB_X1) / 2, WALL_Y + 1.2, 1.2), glow)
outside = bpy.data.lights.new("outside_light", "AREA")
outside.size = 1.6
outside.energy = 500
outside.color = srgb("#fff4e4")
ol = obj("outside_light", outside, None, ((BB_X0 + BB_X1) / 2 + 0.6, WALL_Y + 1.0, 2.4))
ol.rotation_euler = (Vector((-2.2, 0.6, FZ)) - ol.location).to_track_quat("-Z", "Y").to_euler()

# ================================================================== materials ==
mahogany = wood("mahogany_dark", "#5a2c1a", "#2b120a", scale=4, axis="Z", coat=0.5, rough=0.35)
mahogany_x = wood("mahogany_dark_x", "#5a2c1a", "#2b120a", scale=4, axis="X", coat=0.5, rough=0.35)
mahogany_y = wood("mahogany_dark_y", "#5a2c1a", "#2b120a", scale=4, axis="Y", coat=0.5, rough=0.35)
teak = wood("teak_honey", "#c48945", "#86531f", scale=3.5, axis="X", coat=0.35, mid="#a86f33")
teak_v = wood("teak_honey_v", "#c48945", "#86531f", scale=3.5, axis="Z", coat=0.35, mid="#a86f33")
cane = img_mat("cane", TEX / "cane.png", rough=0.55, alpha=True, scale=(6, 6), bump=0.3)
white_uph = fabric("white_boucle", "#efebe2", scale=1500, sheen=0.4)
yellow = fabric("yellow_cushion", "#f2b705", scale=1200, sheen=0.5)
enamel = principled("white_enamel", "#f4f3ef", 0.3, coat=0.3)
white_pot = principled("white_glazed_pot", "#f3f1ec", 0.2, coat=0.5)
soil = principled("soil", "#2d2118", 1.0)
pull_m = principled("pull", "#4a2e18", 0.4)

leaf = principled("leaf", "#2c5a2e", 0.4, coat=0.3)
t, n, l, b = nodes(leaf)
b.inputs["Subsurface Weight"].default_value = 0.15
b.inputs["Transmission Weight"].default_value = 0.08
tc = n.new("ShaderNodeTexCoord")
veins = n.new("ShaderNodeTexWave")
veins.bands_direction = "X"
veins.inputs["Scale"].default_value = 30
veins.inputs["Distortion"].default_value = 1.5
vr = ramp_node(n, [(0.0, "#244a26"), (1.0, "#3f7240")])
l.new(tc.outputs["UV"], veins.inputs["Vector"])
l.new(veins.outputs["Fac"], vr.inputs["Fac"])
l.new(vr.outputs["Color"], b.inputs["Base Color"])
vb = n.new("ShaderNodeBump")
vb.inputs["Strength"].default_value = 0.15
l.new(veins.outputs["Fac"], vb.inputs["Height"])
l.new(vb.outputs["Normal"], b.inputs["Normal"])

pothos_leaf = principled("pothos_leaf", "#3d7a2f", 0.35, coat=0.4)
t, n, l, b = nodes(pothos_leaf)
b.inputs["Subsurface Weight"].default_value = 0.1
tc = n.new("ShaderNodeTexCoord")
nz = n.new("ShaderNodeTexNoise")
nz.inputs["Scale"].default_value = 6
nz.inputs["Distortion"].default_value = 2
l.new(tc.outputs["UV"], nz.inputs["Vector"])
pr = ramp_node(n, [(0.45, "#2f6a27"), (0.62, "#5a9a3c"), (0.75, "#d9d58a")])
l.new(nz.outputs["Fac"], pr.inputs["Fac"])
l.new(pr.outputs["Color"], b.inputs["Base Color"])

snake = principled("snake_leaf", "#2f5a2a", 0.35, coat=0.3)
t, n, l, b = nodes(snake)
tc = n.new("ShaderNodeTexCoord")
sep = n.new("ShaderNodeSeparateXYZ")
l.new(tc.outputs["UV"], sep.inputs["Vector"])
edge = n.new("ShaderNodeMath")
edge.operation = "PINGPONG"
edge.inputs[1].default_value = 0.5
l.new(sep.outputs["Y"], edge.inputs[0])
bands = n.new("ShaderNodeTexWave")
bands.inputs["Scale"].default_value = 9
bands.inputs["Distortion"].default_value = 4
l.new(tc.outputs["UV"], bands.inputs["Vector"])
sr = ramp_node(n, [(0.0, "#1f3f1d"), (1.0, "#5b8a4a")])
l.new(bands.outputs["Fac"], sr.inputs["Fac"])
mixe = n.new("ShaderNodeMix")
mixe.data_type = "RGBA"
lt = n.new("ShaderNodeMath")
lt.operation = "LESS_THAN"
lt.inputs[1].default_value = 0.09
l.new(edge.outputs[0], lt.inputs[0])
l.new(lt.outputs[0], mixe.inputs[0])
l.new(sr.outputs["Color"], mixe.inputs[6])
mixe.inputs[7].default_value = (*srgb("#d8c75a"), 1)
l.new(mixe.outputs[2], b.inputs["Base Color"])


# ===================================================================== plants ==
def leaf_into(bm, uv, mat_w, L, W, droop=0.25, fold=0.18, nu=16, nv=4, heart=False):
    """Add one leaf (along +X in leaf space) to bm, transformed by mat_w."""
    grid = []
    for i in range(nu + 1):
        t_ = i / nu
        if heart:
            w = W * (math.sin(math.pi * min(t_ * 0.85 + 0.15, 0.999)) ** 0.6) * (1.15 - t_)
        else:
            w = W * math.sin(math.pi * min(t_, 0.999)) ** 0.7 * (1 - 0.25 * t_)
        row = []
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            p = Vector((L * t_, v * w / 2, abs(v) * w * fold - droop * L * t_ ** 2))
            row.append(bm.verts.new(mat_w @ p))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.smooth = True
            for lp, (a, c) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (a / nu, c / nv)


def mesh_from(name, build, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    build(bm, uv)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


def aim(direction, roll=0.0):
    q = Vector(direction).to_track_quat("X", "Z")
    return q.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "X")


def pot(at, r, h, mat, z0=FZ, flare=1.15):
    lathe("pot", [(r * 0.8, 0), (r, h * 0.1), (r * flare, h * 0.95), (r * flare * 1.04, h),
                  (r * flare * 0.95, h)], (at[0], at[1], z0), mat)
    cyl("soil", r * flare * 0.93, 0.01, (at[0], at[1], z0 + h - 0.02), soil)
    return z0 + h - 0.02


def palm(at, h=1.6, n_stems=9, seed=1, pot_r=0.22, pot_mat=None):
    """Areca-style palm: arching stems with paired drooping leaflets."""
    rnd = random.Random(seed)
    top = pot(at, pot_r, 0.42, pot_mat or mahogany, flare=1.0)
    base_ = Vector((at[0], at[1], top))
    stalks = []

    def build(bm, uv):
        for s in range(n_stems):
            a = rnd.uniform(0, 2 * math.pi)
            lean = rnd.uniform(0.1, 0.55)
            L = h * rnd.uniform(0.65, 1.0)
            pts = []
            for k in range(13):
                u = k / 12
                bend = lean + u * u * 1.1
                pts.append(base_ + Vector((math.cos(a) * math.sin(bend) * u * L * 0.6,
                                           math.sin(a) * math.sin(bend) * u * L * 0.6,
                                           u * L * math.cos(lean * 0.6) * (1 - 0.3 * u * u))))
            stalks.append(pts)
            for k in range(3, 12):
                d = pts[k + 1] - pts[k]
                for side in (-1, 1):
                    side_dir = d.cross(Vector((0, 0, 1))).normalized() * side
                    ldir = (d.normalized() * 0.5 + side_dir).normalized()
                    ln = 0.34 * (1 - abs(k - 7) / 8)
                    mw = Matrix.Translation(pts[k]) @ aim(ldir, rnd.uniform(-0.4, 0.4))
                    leaf_into(bm, uv, mw, ln, 0.03, droop=0.5, fold=0.3, nu=8, nv=2)

    obj("palm", mesh_from("palm", build, leaf))
    for pts in stalks:
        tube("palm_stem", pts, 0.005, leaf)


def snake_plant(at, n_leaves=9, h=0.75, seed=2):
    rnd = random.Random(seed)
    top = pot(at, 0.15, 0.28, white_pot)

    def build(bm, uv):
        for i in range(n_leaves):
            a = rnd.uniform(0, 2 * math.pi)
            off = Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(0, 0.08)
            tilt = rnd.uniform(0.0, 0.3)
            d = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
            mw = Matrix.Translation(Vector((at[0], at[1], top)) + off) @ aim(d, rnd.uniform(0, math.pi))
            leaf_into(bm, uv, mw, h * rnd.uniform(0.7, 1.1), 0.075, droop=0.02, fold=0.25, nu=10, nv=4)

    obj("snake_plant", mesh_from("snake", build, snake))


def pothos(origin, n_vines=7, length=1.1, seed=4, spread=0.25):
    """Trailing pothos: vines go over the rim and hang down; heart leaves along them."""
    rnd = random.Random(seed)
    origin = Vector(origin)
    stems = []

    def build(bm, uv):
        for v in range(n_vines):
            a = 2 * math.pi * v / n_vines + rnd.uniform(-0.3, 0.3)
            out = Vector((math.cos(a), math.sin(a), 0))
            L = length * rnd.uniform(0.4, 1.0)
            pts = []
            for k in range(16):
                u = k / 15
                p = origin + out * (spread * min(1, u * 4) + 0.05 * u) + Vector((0, 0, 0.08 - L * max(0, u - 0.1)))
                p += Vector((rnd.uniform(-0.02, 0.02), rnd.uniform(-0.02, 0.02), 0))
                pts.append(p)
            stems.append(pts)
            for k in range(1, 15):
                side = 1 if k % 2 else -1
                d = (out * 0.8 + Vector((0, 0, 0.3)) + out.cross(Vector((0, 0, 1))) * side * 0.6).normalized()
                mw = Matrix.Translation(pts[k]) @ aim(d, rnd.uniform(-0.6, 0.6))
                s = rnd.uniform(0.07, 0.12)
                leaf_into(bm, uv, mw, s, s * 0.75, droop=0.15, fold=0.1, nu=8, nv=4, heart=True)
        for i in range(14):   # a crown of leaves on top
            a = rnd.uniform(0, 2 * math.pi)
            d = Vector((math.cos(a), math.sin(a), rnd.uniform(0.4, 1.2))).normalized()
            mw = Matrix.Translation(origin + Vector((0, 0, 0.02))) @ aim(d, rnd.uniform(-0.5, 0.5))
            s = rnd.uniform(0.09, 0.13)
            leaf_into(bm, uv, mw, s, s * 0.75, droop=0.2, fold=0.1, nu=8, nv=4, heart=True)

    obj("pothos", mesh_from("pothos", build, pothos_leaf))
    for pts in stems:
        tube("pothos_vine", pts, 0.003, pothos_leaf)


# ================================================================== furniture ==
def sideboard(at):
    """Honey-teak sideboard: three drawers between two doors, on a plinth."""
    root = empty("sideboard", at)
    W, D, H = 1.3, 0.47, 0.84
    box("sb_plinth", (W - 0.08, D - 0.06, 0.06), (0, 0, 0.03), teak, parent=root)
    box("sb_body", (W, D, H - 0.1), (0, 0, 0.06 + (H - 0.1) / 2), teak, parent=root)
    box("sb_top", (W + 0.03, D + 0.02, 0.035), (0, 0.0, H - 0.02), teak, bevel=0.006, parent=root)
    fy = -D / 2 - 0.006
    dark = principled("sb_gap", "#3b2412", 0.8)
    box("sb_recess", (W - 0.04, 0.004, H - 0.16), (0, -D / 2 - 0.001, 0.06 + (H - 0.1) / 2), dark, parent=root)
    dw = 0.5
    for k in range(3):
        z = 0.12 + k * 0.215 + 0.1
        box("sb_drawer", (dw, 0.02, 0.2), (0, fy, z), teak, bevel=0.004, parent=root)
        box("sb_pull", (0.22, 0.015, 0.012), (0, fy - 0.014, z + 0.05), pull_m, bevel=0.003, parent=root)
    for sx in (-1, 1):
        x = sx * (dw / 2 + 0.005 + (W - 0.04 - dw) / 4)
        box("sb_door", ((W - 0.04 - dw) / 2 - 0.01, 0.02, H - 0.17), (x, fy, 0.06 + (H - 0.1) / 2), teak_v,
            bevel=0.004, parent=root)
        box("sb_handle", (0.014, 0.016, 0.22), (x - sx * 0.12, fy - 0.015, 0.5), pull_m, bevel=0.004, parent=root)
    return root


def club_chair(at, yaw):
    """Deco club chair: white upholstered body between bent dark-wood C arms."""
    root = empty("club_chair", at, yaw)
    W = 0.68
    arm_prof = profile_curve("cc_arm_prof", rounded_rect(0.04, 0.025, 0.012, 4))
    box("cc_seat_base", (W - 0.1, 0.72, 0.3), (0, -0.02, 0.2), white_uph, bevel=0.05, soft=True, parent=root)
    box("cc_seat", (W - 0.12, 0.6, 0.13), (0, -0.07, 0.4), white_uph, bevel=0.055, soft=True, parent=root)
    bk = box("cc_back", (W - 0.1, 0.2, 0.55), (0, 0.27, 0.62), white_uph, bevel=0.07, soft=True, parent=root)
    bk.rotation_euler = (math.radians(-8), 0, 0)
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.02)
        box("cc_side", (0.09, 0.66, 0.42), (x - sx * 0.02, 0.0, 0.33), white_uph, bevel=0.04, soft=True,
            parent=root)
        pts = [(x, -0.36, z) for z in (0.07, 0.2, 0.36)]
        for k in range(1, 9):
            a = math.pi - math.pi / 2 * k / 8
            pts.append((x, -0.22 + 0.14 * math.cos(a), 0.36 + 0.14 * math.sin(a)))
        pts += [(x, 0.05, 0.5), (x, 0.3, 0.5)]
        tube("cc_arm", pts, 0, mahogany_y, profile=arm_prof, parent=root)
        box("cc_foot_f", (0.1, 0.11, 0.07), (x, -0.34, 0.035), mahogany, bevel=0.01, parent=root)
        box("cc_foot_b", (0.1, 0.11, 0.07), (x, 0.3, 0.035), mahogany, bevel=0.01, parent=root)
        box("cc_rail", (0.06, 0.62, 0.06), (x, -0.02, 0.06), mahogany_y, bevel=0.01, parent=root)
    return root


def planters_chair(at, yaw):
    """Colonial mahogany armchair with turned legs and a caned seat and back."""
    root = empty("planters_chair", at, yaw)
    W, D = 0.62, 0.56
    turned = [(0.024, 0), (0.02, 0.03), (0.026, 0.08), (0.017, 0.14), (0.024, 0.2), (0.019, 0.27),
              (0.022, 0.33), (0.022, 0.45)]
    for sx in (-1, 1):
        lathe("pc_leg_f", turned, (sx * (W / 2 - 0.03), -D / 2 + 0.03, 0), mahogany, parent=root)
        lathe("pc_arm_post", [(0.02, 0), (0.017, 0.1), (0.021, 0.2), (0.019, 0.25)],
              (sx * (W / 2 - 0.03), -D / 2 + 0.05, 0.45), mahogany, parent=root)
        lg = box("pc_leg_b", (0.045, 0.045, 0.98), (sx * (W / 2 - 0.03), D / 2 - 0.02, 0.48), mahogany, parent=root)
        lg.rotation_euler = (math.radians(-6), 0, 0)
        box("pc_arm", (0.065, D + 0.05, 0.035), (sx * (W / 2 - 0.02), 0.0, 0.71), mahogany_y, bevel=0.012,
            parent=root)
        box("pc_scroll", (0.07, 0.06, 0.06), (sx * (W / 2 - 0.02), -D / 2 - 0.01, 0.69), mahogany, bevel=0.025,
            soft=True, parent=root)
        box("pc_side_rail", (0.035, D - 0.04, 0.07), (sx * (W / 2 - 0.03), 0, 0.41), mahogany_y, parent=root)
        box("pc_stretcher", (0.025, D - 0.04, 0.025), (sx * (W / 2 - 0.03), 0, 0.12), mahogany_y, parent=root)
    box("pc_front_rail", (W - 0.04, 0.035, 0.08), (0, -D / 2 + 0.03, 0.41), mahogany_x, parent=root)
    box("pc_back_rail", (W - 0.04, 0.035, 0.07), (0, D / 2 - 0.03, 0.41), mahogany_x, parent=root)
    plane("pc_seat_cane", W - 0.08, D - 0.08, (0, 0, 0.445), cane, rot=(0, 0, 0), parent=root)
    back = empty("pc_back", (0, D / 2 - 0.03, 0.47))
    back.parent = root
    back.rotation_euler = (math.radians(-8), 0, 0)
    plane("pc_back_cane", W - 0.12, 0.42, (0, 0.0, 0.29), cane, parent=back)
    box("pc_top_rail", (W - 0.02, 0.05, 0.09), (0, 0, 0.53), mahogany_x, bevel=0.015, parent=back)
    box("pc_back_lo", (W - 0.06, 0.035, 0.04), (0, 0, 0.06), mahogany_x, parent=back)
    for sx in (-1, 1):
        box("pc_back_stile", (0.035, 0.035, 0.5), (sx * (W / 2 - 0.045), 0, 0.29), mahogany, parent=back)
    return root


def pedestal_table(at, r=0.26, h=0.6):
    root = empty("pedestal_table", at)
    cyl("pt_top", r, 0.03, (0, 0, h - 0.015), mahogany_x, verts=64, parent=root)
    cyl("pt_shelf", r * 0.85, 0.025, (0, 0, h * 0.45), mahogany_x, verts=64, parent=root)
    lathe("pt_column", [(0.045, 0), (0.035, 0.1), (0.03, h * 0.5), (0.036, h - 0.03)], (0, 0, 0.03), mahogany,
          parent=root)
    lathe("pt_foot", [(r * 0.8, 0), (r * 0.8, 0.02), (r * 0.6, 0.045), (0.06, 0.05)], (0, 0, 0), mahogany,
          segs=64, parent=root)
    return root


def fluted_cabinet(at, W=0.6, D=0.42, H=1.05):
    root = empty("fluted_cabinet", at)
    box("fc_body", (W, D, H), (0, 0, H / 2 + 0.04), mahogany, parent=root)
    box("fc_top", (W + 0.03, D + 0.03, 0.03), (0, 0, H + 0.055), mahogany_x, bevel=0.008, parent=root)
    box("fc_plinth", (W - 0.04, D - 0.04, 0.04), (0, 0, 0.02), mahogany, parent=root)
    nflute = 11
    for k in range(nflute):
        x = -W / 2 + W * (k + 0.5) / nflute
        cyl("fc_flute", W / nflute / 2, H - 0.08, (x, -D / 2, H / 2 + 0.04), mahogany, verts=20, parent=root)
    return root


def wire_chair(at, yaw):
    """Spun-wire pedestal chair: straight wires between rings make the hourglass."""
    root = empty("wire_chair", at, yaw)

    def hyper(z0, r0, z1, r1, n, twist, name, keep=None):
        for s in (-1, 1):
            for k in range(n):
                a0 = 2 * math.pi * k / n
                if keep and not keep(a0):
                    continue
                a1 = a0 + s * twist
                tube(name, [(r0 * math.cos(a0), r0 * math.sin(a0), z0),
                            (r1 * math.cos(a1), r1 * math.sin(a1), z1)], 0.0035, enamel, parent=root)

    hyper(0.015, 0.25, 0.4, 0.2, 26, 2.3, "wc_base")
    hyper(0.4, 0.2, 0.62, 0.3, 30, 0.9, "wc_bowl")
    hyper(0.62, 0.3, 0.9, 0.3, 20, 0.7, "wc_back", keep=lambda a: math.sin(a) > -0.1)
    for r, z in ((0.25, 0.015), (0.2, 0.4), (0.3, 0.62), (0.3, 0.9)):
        torus(r, 0.008, (0, 0, z), enamel, root)
    c = cyl("wc_cushion", 0.27, 0.08, (0, -0.01, 0.6), yellow, verts=64, parent=root)
    c.modifiers["bevel"].width = 0.03
    c.modifiers["bevel"].segments = 5
    c.modifiers["bevel"].harden_normals = False
    return root


def wire_stand(at, h=0.85):
    root = empty("wire_stand", at)
    for s in (-1, 1):
        for k in range(22):
            a0 = 2 * math.pi * k / 22
            tube("ws_wire", [(0.2 * math.cos(a0), 0.2 * math.sin(a0), 0.01),
                             (0.14 * math.cos(a0 + s * 1.6), 0.14 * math.sin(a0 + s * 1.6), h)], 0.0035, enamel,
                 parent=root)
    for r, z in ((0.2, 0.01), (0.14, h)):
        torus(r, 0.007, (0, 0, z), enamel, root)
    return root


# ======================================================================= place ==
sideboard((0.55, WALL_Y - 0.26, FZ))
club_chair((-0.42, 0.75, FZ), math.radians(8))
planters_chair((1.45, 0.45, FZ), math.radians(28))
pedestal_table((0.45, 0.55, FZ))
fluted_cabinet((2.45, WALL_Y - 0.23, FZ))
wire_chair((-2.35, 0.65, FZ), math.radians(-25))
wire_stand((-2.85, -0.1, FZ))

book_cols = ["#c24f2a", "#e8dcc4", "#2e5e4e", "#1f3a5f", "#d9a441", "#f3efe6", "#7a2e2a"]
zb = FZ + 0.84
for i, c in enumerate(book_cols):
    th = 0.025 + 0.01 * (i % 3)
    bk = box("book", (0.26 - 0.02 * (i % 2), 0.19 - 0.01 * (i % 3), th), (0.62, WALL_Y - 0.25, zb + th / 2),
             principled("book%d" % i, c, 0.7))
    bk.rotation_euler = (0, 0, math.radians(-6 + 5 * (i % 3)))
    zb += th
lathe("vase", [(0.04, 0), (0.08, 0.05), (0.09, 0.12), (0.05, 0.24), (0.035, 0.3), (0.042, 0.32)],
      (0.15, WALL_Y - 0.25, FZ + 0.84), principled("glaze_black", "#151515", 0.15, coat=0.6))
lathe("bowl", [(0.05, 0), (0.12, 0.04), (0.15, 0.08), (0.145, 0.08)], (1.0, WALL_Y - 0.24, FZ + 0.84),
      principled("glaze_sea", "#2a7f8f", 0.15, coat=0.6))
box("pt_book", (0.2, 0.14, 0.03), (0.42, 0.55, FZ + 0.615), principled("bk_green", "#2e5e4e", 0.7))
lathe("cup", [(0.03, 0), (0.04, 0.02), (0.042, 0.09), (0.04, 0.09)], (0.52, 0.6, FZ + 0.6),
      principled("glaze_sand", "#e5d8c0", 0.25, coat=0.4))

palm((1.98, WALL_Y - 0.4), h=1.7, n_stems=10, seed=11, pot_r=0.2, pot_mat=mahogany)
snake_plant((-1.78, WALL_Y - 0.35), seed=5)
snake_plant((-2.25, WALL_Y - 0.3), n_leaves=7, h=0.6, seed=9)
top = pot((-2.85, -0.1), 0.14, 0.2, white_pot, z0=FZ + 0.85)
pothos((-2.85, -0.1, top), n_vines=8, length=0.85, seed=4, spread=0.13)
top = pot((2.45, WALL_Y - 0.25), 0.1, 0.15, white_pot, z0=FZ + 1.09)
pothos((2.45, WALL_Y - 0.25, top), n_vines=6, length=0.7, seed=6, spread=0.12)

# ==================================================================== paintings ==
gilt = principled("gilt", "#c8a253", 0.3, metal=1.0)
frame_white = principled("frame_white", "#f3f1ec", 0.5)
frame_dark = principled("frame_dark", "#2a1a10", 0.45, coat=0.3)
mat_board = principled("mat_board", "#f7f5ef", 0.9)
art_mats = {}


def painting(file, w, h, x, z, frame, mat_w=0.0, depth=0.04, fw=0.045):
    y = WALL_Y - 0.002
    key = Path(file).stem
    if key not in art_mats:
        art_mats[key] = img_mat("art_" + key, file, rough=0.5, bump=0.02)
    ow, oh = w + 2 * (mat_w + fw), h + 2 * (mat_w + fw)
    for name, sz, loc in (("frame_t", (ow, depth, fw), (x, y - depth / 2, z + oh / 2 - fw / 2)),
                          ("frame_b", (ow, depth, fw), (x, y - depth / 2, z - oh / 2 + fw / 2)),
                          ("frame_l", (fw, depth, oh - 2 * fw), (x - ow / 2 + fw / 2, y - depth / 2, z)),
                          ("frame_r", (fw, depth, oh - 2 * fw), (x + ow / 2 - fw / 2, y - depth / 2, z))):
        box(name, sz, loc, frame, bevel=0.006)
    if mat_w:
        plane("mat", w + 2 * mat_w, h + 2 * mat_w, (x, y - depth * 0.6, z), mat_board)
    plane("canvas", w, h, (x, y - depth * 0.6 - 0.001, z), art_mats[key])


painting(TEX / "village.png", 0.62, 0.47, -0.05, 1.68, frame_white, fw=0.03)
painting(TEX / "landscape.png", 0.52, 0.39, 0.72, 1.78, gilt, fw=0.06)
painting(TEX / "sketch.png", 0.3, 0.38, 1.4, 1.8, frame_white, mat_w=0.06, fw=0.03)
painting(TEX / "cubist.png", 0.2, 0.26, 1.42, 1.25, frame_dark, mat_w=0.05, fw=0.025)
painting(TEX / "seascape.png", 0.33, 0.22, 0.3, 1.22, frame_dark, mat_w=0.045, fw=0.025)

# ==================================================================== lighting ==
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*srgb("#dfe8f0"), 1)
bg.inputs["Strength"].default_value = 0.6

for x in (-1.8, 1.4):   # daylight from big windows behind the camera
    day = bpy.data.lights.new("window", "AREA")
    day.shape = "RECTANGLE"
    day.size, day.size_y = 2.6, 2.0
    day.energy = 700
    day.color = srgb("#f4f7fb")
    d = obj("window", day, None, (x, -4.6, 1.7))
    d.rotation_euler = (Vector((x * 0.3, 1.0, 1.0)) - d.location).to_track_quat("-Z", "Y").to_euler()
bounce = bpy.data.lights.new("ceiling_bounce", "AREA")
bounce.size = 4.0
bounce.energy = 250
bounce.color = srgb("#fffaf2")
obj("ceiling_bounce", bounce, None, (0, 0.2, ROOM_H - 0.05))

# ===================================================================== cameras ==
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
scene.cycles.transparent_max_bounces = 24
scene.cycles.sample_clamp_indirect = 8
scene.cycles.blur_glossy = 0.5
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.0


def camera(name, loc, target, lens, fstop=5.6):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = fstop
    o = obj(name, cam, None, loc)
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.dof.focus_distance = d.length
    return o


only = [a for a in sys.argv[1:] if a in ("wide", "lamp")]
shots = {
    "wide": (camera("cam_wide", (0.05, -4.1, 1.28), (-0.1, 1.6, 1.22), 24, 8.0), (1920, 1280)),
    "lamp": (camera("cam_lamp", (-2.05, -0.95, 1.1), (-0.85, 1.25, 1.45), 35, 2.8), (1200, 1500)),
}
OUT = HERE / "renders"
OUT.mkdir(exist_ok=True)
for key, (cam, (w, h)) in shots.items():
    if only and key not in only:
        continue
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = (w // 2, h // 2) if DRAFT else (w, h)
    scene.render.filepath = str(OUT / (f"draft_{key}.png" if DRAFT else f"mello_caribbean_modern_{key}.png"))
    bpy.ops.render.render(write_still=True)
    print("wrote", scene.render.filepath)
