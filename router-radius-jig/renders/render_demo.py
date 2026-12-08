"""Render the jig demo film.

    cad run renders/render_demo.py                 # the mp4
    cad run renders/render_demo.py draft 24 130    # draft stills of those frames
"""
import ctypes.util
import sys
from pathlib import Path

import bpy
from mathutils import Vector

from cad.blender import load

HERE = Path(__file__).resolve().parent
FPS = 24
args = sys.argv[1:]
draft = bool(args) and args[0] == "draft"
frames = [int(a) for a in args[1:]] if draft else []

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
model = load(HERE / "jig_demo.glb", clip="demo", fps=FPS)


# --- looks ---------------------------------------------------------------------------
def material(name, color, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    return m


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


looks = {
    "table": material("table", srgb("#3a302c"), 0.55),
    "cutter": material("steel", srgb("#c9ccd1"), 0.25, metal=1.0),
    "bearing": material("bearing", srgb("#e4e6ea"), 0.15, metal=1.0),
    "jig": material("petg", srgb("#f28c28"), 0.35, coat=0.3),
    "walnut": material("walnut", srgb("#5a3826"), 0.5, coat=0.2),
}


def owner(obj):
    o = obj
    while o is not None:
        if o.name.startswith(("table", "bit/cutter", "cutter")):
            return "table" if o.name.startswith("table") else "cutter"
        for key in ("bearing", "jig", "stem", "table", "cutter"):
            if key in o.name:
                return "walnut" if key == "stem" else key
        o = o.parent
    return None


for obj in bpy.data.objects:
    if obj.type == "MESH":
        k = owner(obj)
        if k:
            obj.data.materials.clear()
            obj.data.materials.append(looks[k])

# --- camera: keyed locations and aim points (metres) -----------------------------------------
aim = bpy.data.objects.new("aim", None)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
cam.data.lens = 40
cam.data.clip_start = 0.01
cam.constraints.new("TRACK_TO").target = aim
scene.collection.objects.link(aim)
scene.collection.objects.link(cam)
scene.camera = cam

shots = [  # frame, camera, aim
    (0, (-0.10, -0.62, 0.42), (0.11, -0.07, 0.02)),     # operator's view: stem on the table
    (54, (-0.06, -0.56, 0.36), (0.10, -0.07, 0.02)),    # jig down
    (84, (0.34, 0.06, 0.30), (0.03, -0.04, 0.01)),      # swing round
    (110, (0.18, 0.30, 0.10), (0.00, -0.03, 0.008)),    # low on the far side: the cut
    (370, (0.12, 0.31, 0.09), (0.00, -0.03, 0.008)),
    (384, (0.02, 0.33, 0.12), (-0.02, -0.03, 0.01)),
    (402, (-0.16, -0.06, 0.42), (-0.12, -0.02, 0.04)),  # rise over
    (432, (-0.09, -0.31, 0.27), (-0.14, 0.015, 0.05)),  # close on the flipped stem
    (479, (-0.02, -0.27, 0.22), (-0.14, 0.015, 0.05)),
]
shots = sorted({f: (c, a) for f, c, a in shots}.items())
for f, (c, a) in shots:
    cam.location = c
    aim.location = a
    cam.keyframe_insert("location", frame=f)
    aim.keyframe_insert("location", frame=f)

# --- light and world --------------------------------------------------------------------------
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle = 2.2, 0.15
sun.rotation_euler = (0.75, 0.15, 0.9)
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA"))
fill.data.energy, fill.data.size = 12, 0.6
fill.location = (-0.3, -0.4, 0.5)
fill.rotation_euler = (0.7, 0, -0.6)
rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "AREA"))
rim.data.energy, rim.data.size = 8, 0.3
rim.location = (0.15, 0.35, 0.12)
rim.constraints.new("TRACK_TO").target = aim
for o in (sun, fill, rim):
    scene.collection.objects.link(o)
scene.world = bpy.data.worlds.new("world")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*srgb("#d8dde3"), 1)
bg.inputs["Strength"].default_value = 0.6

# --- engine ---------------------------------------------------------------------------------
headless = sys.platform == "linux" and ctypes.util.find_library("EGL") is None
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.compositor_device = "CPU"
scene.cycles.samples = 8 if draft else 16
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.fps = FPS
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

if draft:
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = str(HERE / f"draft_{f:03d}.png")
        bpy.ops.render.render(write_still=True)
else:
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.frame_start, scene.frame_end = 0, int(20 * FPS) - 1
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.filepath = str(HERE / "jig_demo.mp4")
    bpy.ops.render.render(animation=True)
