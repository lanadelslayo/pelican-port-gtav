"""Export every Sollumz fragment in the open .blend as Gen9 native (binary) to <out_dir>.

usage: blender -b <file.blend> --python converter/sz_export.py -- <out_dir>
"""
import sys, os
import bpy

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
os.makedirs(out, exist_ok=True)
frags = [o for o in bpy.data.objects if getattr(o, "sollum_type", "") == "sollumz_fragment"]
bpy.ops.object.select_all(action="DESELECT")
for o in frags:
    o.hide_set(False)
    o.select_set(True)
bpy.context.view_layer.objects.active = frags[0]
r = bpy.ops.sollumz.export_assets(
    directory=out, direct_export=True, use_custom_settings=True,
    target_formats={"NATIVE"}, target_versions={"GEN9"}, limit_to_selected=True,
    export_ytds=os.environ.get("SZ_NO_YTD") != "1", export_ytds_include="ALL",
)
print("export result", r)
for f in sorted(os.listdir(out)):
    print("  ", f, os.path.getsize(os.path.join(out, f)))
