"""Headless RMF import into Blender (no Qt dialog), then save a .blend and a preview render.

usage: blender -b --python converter/blender_import_rmf.py -- <out.blend> <bitmap_root> <rmf> [rmf ...]
"""
import sys
import importlib
from pathlib import Path

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
out_blend, bitmap_root, rmfs = Path(argv[0]), argv[1], argv[2:]

pkg = "bl_ext.user_default.reclaimer_rmf_importer"
importlib.import_module(pkg)
SceneReader = importlib.import_module(pkg + ".src.SceneReader").SceneReader
SceneFilter = importlib.import_module(pkg + ".src.SceneFilter").SceneFilter
ImportOptions = importlib.import_module(pkg + ".src.ImportOptions").ImportOptions
SceneBuilder = importlib.import_module(pkg + ".src.SceneBuilder").SceneBuilder
BlenderInterface = importlib.import_module(pkg + ".blender.BlenderInterface").BlenderInterface

bpy.ops.wm.read_factory_settings(use_empty=True)

ImportOptions.BITMAP_ROOT = bitmap_root
ImportOptions.BITMAP_EXT = "png"
ImportOptions.IMPORT_BONES = True
ImportOptions.IMPORT_MARKERS = True
ImportOptions.IMPORT_SKIN = True
ImportOptions.SPLIT_MESHES = False
# Halo colour-change slots. Defaults: UNSC olive drab hull, gunmetal secondary/tertiary (linear RGB).
ImportOptions.DEFAULTCC_1 = (0.147, 0.162, 0.091, 1.0)
ImportOptions.DEFAULTCC_2 = (0.12, 0.12, 0.12, 1.0)
ImportOptions.DEFAULTCC_3 = (0.12, 0.12, 0.12, 1.0)

for rmf in rmfs:
    scene = SceneReader.open_scene(rmf)
    filt = SceneFilter(scene)
    opts = ImportOptions(scene)
    builder = SceneBuilder(BlenderInterface(), scene, filt, opts)
    q = builder.begin_create_scene()
    while not q.finished():
        q.execute_next()
    builder.end_create_scene()
    if q.error:
        raise q.error
    print(f"imported {rmf}")

out_blend.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

# report what came in
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print(f"objects={len(bpy.data.objects)} meshes={len(meshes)} materials={len(bpy.data.materials)} "
      f"armatures={sum(o.type == 'ARMATURE' for o in bpy.data.objects)} "
      f"empties={sum(o.type == 'EMPTY' for o in bpy.data.objects)}")
for c in bpy.data.collections:
    print(f"collection {c.name}: {len(c.all_objects)} objects")
