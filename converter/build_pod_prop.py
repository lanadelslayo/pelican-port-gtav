"""Build the rocket pod prop (halopelican_rocketpod.ydr) from the mesh build_vtol.py wrote.

The unit (one cut-down rocket Warthog turret, flipped, origin at its hinge, Pelican axes) is a prop that
HaloPelican.asi attaches under each wing pylon, so it can stay level with the hull while the nacelles tilt.
The build_vtol materials are vehicle shaders; a prop gets GTA's standard normal_spec shader with the same textures,
embedded in the .ydr. Also writes <out_dir>/halopelican_rocketpod.json (bounds) for the archetype in pack_dlc.py.

usage: blender -b --python converter/build_pod_prop.py -- <halopelican_vtol_rocketpod_src.blend> <out_dir> <out.blend>
"""
import json
import os
import sys

import bpy
from mathutils import Vector

from bl_ext.user_default.sollumz.ydr.shader_materials import create_shader
from bl_ext.user_default.sollumz.tools.drawablehelper import convert_obj_to_drawable

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT_DIR, OUT_BLEND = argv[0], os.path.abspath(argv[1]), os.path.abspath(argv[2])
NAME = "halopelican_rocketpod"

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
with bpy.data.libraries.load(SRC, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == NAME]
obj = dst.objects[0]
bpy.context.scene.collection.objects.link(obj)
me = obj.data

# vehicle_mesh -> normal_spec (vehicle_decal -> decal), same images, embedded
for i, vm in enumerate(list(me.materials)):
    pm = create_shader("decal.sps" if "decal" in vm.name else "normal_spec.sps")  # decals keep their alpha
    pm.name = vm.name.replace("halopelican_", NAME + "_")
    for param in ("DiffuseSampler", "BumpSampler", "SpecSampler"):
        a, b = vm.node_tree.nodes.get(param), pm.node_tree.nodes.get(param)
        if a is not None and b is not None and a.image is not None:
            b.image = a.image
            b.texture_properties.embedded = True
    me.materials[i] = pm
if "Color 1" not in me.color_attributes:
    ca = me.color_attributes.new("Color 1", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", [1.0, 1.0, 1.0, 1.0] * len(me.loops))

drawable = convert_obj_to_drawable(obj)
drawable.name = NAME
print("prop", NAME, len(me.polygons), "faces", [m.name for m in me.materials])

os.makedirs(OUT_DIR, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
drawable.select_set(True)
for c in drawable.children:
    c.select_set(True)
bpy.context.view_layer.objects.active = drawable
r = bpy.ops.sollumz.export_assets(
    directory=OUT_DIR, direct_export=True, use_custom_settings=True,
    target_formats={"NATIVE"}, target_versions={"GEN9"}, limit_to_selected=True, export_ytds=False,
)
print("export result", r)

lo = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
hi = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
centre = (lo + hi) / 2
bounds = {"name": NAME, "bbMin": list(lo), "bbMax": list(hi), "bsCentre": list(centre),
          "bsRadius": max((v.co - centre).length for v in me.vertices)}
with open(os.path.join(OUT_DIR, NAME + ".json"), "w") as f:
    json.dump(bounds, f, indent=1)
print("bounds", {k: (v if isinstance(v, str) else [round(x, 3) for x in v] if isinstance(v, list) else round(v, 3))
                 for k, v in bounds.items()})
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
for f in sorted(os.listdir(OUT_DIR)):
    print("  ", f, os.path.getsize(os.path.join(OUT_DIR, f)))
