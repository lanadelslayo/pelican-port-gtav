"""Render a quick preview of a .blend: frames all meshes from a 3/4 view.

usage: blender -b <file.blend> --python converter/blender_preview.py -- <out.png> [collection ...]
"""
import sys
import math
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out, only = argv[0], set(argv[1:])

def wanted(o):
    if o.type != "MESH" or not o.visible_get():
        return False
    st = getattr(o, "sollum_type", "")
    if st and st != "sollumz_none":  # Sollumz scene: drawable models only (skip collision), or the named objects
        return (st == "sollumz_drawable_model") if not only else (o.name in only)
    return not only or any(c.name in only for c in o.users_collection)


meshes = [o for o in bpy.context.scene.objects if wanted(o)]
for o in bpy.context.scene.objects:
    if o.type == "MESH" and o not in meshes:
        o.hide_render = True
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector(map(min, zip(*pts))); hi = Vector(map(max, zip(*pts)))
ctr, size = (lo + hi) / 2, (hi - lo).length
print(f"bounds lo={tuple(round(v,3) for v in lo)} hi={tuple(round(v,3) for v in hi)} size={size:.3f}")

cam_data = bpy.data.cameras.new("PreviewCam"); cam = bpy.data.objects.new("PreviewCam", cam_data)
bpy.context.scene.collection.objects.link(cam)
import os
view = os.environ.get("PREVIEW_VIEW", "1.0,-1.1,0.55")
d = Vector(tuple(float(x) for x in view.split(","))).normalized() * size * 1.35
cam.location = ctr + d
cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.clip_end = size * 10
bpy.context.scene.camera = cam

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4; sun.rotation_euler = (math.radians(50), 0, math.radians(30))
bpy.context.scene.collection.objects.link(sun)
world = bpy.context.scene.world or bpy.data.worlds.new("W"); bpy.context.scene.world = world
world.use_nodes = True; world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.7, 1); world.node_tree.nodes["Background"].inputs[1].default_value = 0.8

r = bpy.context.scene.render
r.engine = "BLENDER_EEVEE"; r.resolution_x, r.resolution_y = 1280, 720; r.filepath = out
bpy.ops.render.render(write_still=True)
