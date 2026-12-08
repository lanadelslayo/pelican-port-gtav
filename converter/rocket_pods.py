"""Rocket pods for the Pelican's wing pylons: the Reach rocket Warthog turret (forge_halo.map,
objects\\vehicles\\human\\warthog\\weapons\\warthog_rocket\\warthog_rocket) cut down to its two pods, the centre
connector and the pod vent hatches -- the pedestal, mount base and gunner parts are dropped.

Each wing has two pylon stubs hanging under it (measured: y ~8.8 and ~10.75 m out, 1.96 m apart; the outer one
0.3 m higher with the wing's dihedral). The Pelican's own #hardpoint markers sit inboard behind the front nacelles,
not at the pylons, so the pylons are found by ray-casting the hull. One whole twin-pod unit per pylon, as Forge hangs
it in Reach (user reference). Each unit is turned upside down (180 deg about the fore-aft axis, tubes still facing
forward) so the connector's elevation hinge -- the pivot ball under the pods on the Warthog -- is on top and seated
SINK m up into the pylon's tip (user request); fore-aft the pods stay centred on the pylon. Level, no dihedral roll.

All in Halo space (X fwd, Y left, Z up); build_vtol.py maps the result to GTA space with H2G.
"""
import collections
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# turret bones whose faces are kept: pods (+ crossbar) and the elevation cradle between them (the connector)
KEEP_BONES = {"b_rocket_turret_pylons", "b_rocket_turret_gun",
              "b_rocket_turret_hatch_left", "b_rocket_turret_hatch_right"}
PYLON_Y = (8.78, 10.75)  # approximate |y| of the inner / outer pylon stub centres (refined by ray casts)
SCALE = 1.0  # turret size (user: full size); the unit is 2 m wide and the pylons 1.96 m apart
SINK = 0.05  # m the (flipped) hinge reaches up into the pylon's tip


def hull_tree(objs):
    """BVH of the Pelican hull meshes (Halo space)."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    return BVHTree.FromBMesh(bm)


def find_pylon(tree, y_guess):
    """-> Vector(centre x, centre y, bottom z) of the pylon stub nearest y_guess: the hull points that hang lowest
    in a 0.8 m wide strip there."""
    pts = []
    for yi in range(-40, 41):
        y = y_guess + yi * 0.01
        for xi in range(200):
            x = 4.0 + xi * 0.03
            hit = tree.ray_cast(Vector((x, y, -5.0)), Vector((0, 0, 1)), 20.0)
            if hit[0] is not None:
                pts.append(hit[0])
    zmin = min(p.z for p in pts)
    stub = [p for p in pts if p.z < zmin + 0.5]  # the stub hangs ~1 m below the wing; its bottom slopes
    xs, ys = [p.x for p in stub], [p.y for p in stub]
    return Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, zmin))


def load(blend_path, scratch):
    """Link the turret's undamaged mesh into `scratch`; -> (object, per-face keep mask)."""
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None:
            scratch.objects.link(o)
    bpy.context.view_layer.update()
    # "default:default", renamed "default:default.001" etc. when the scene already has the Pelican's
    obj = next(o for o in dst.objects
               if o is not None and o.type == "MESH" and o.name.split(".")[0].split(":")[-1] == "default")
    names = {g.index: g.name for g in obj.vertex_groups}
    keep = []
    for p in obj.data.polygons:
        w = collections.Counter()
        for i in p.vertices:
            for g in obj.data.vertices[i].groups:
                w[names[g.group]] += g.weight
        keep.append(bool(w) and w.most_common(1)[0][0] in KEEP_BONES)
    return obj, keep


def pod_tops(me, keep):
    """Top centre of each pod (turret space): kept faces left (+y) / right (-y) of the connector."""
    out = []
    for sign in (1, -1):
        vs = {i for p, k in zip(me.polygons, keep) if k and sign * p.center.y > 0.45 for i in p.vertices}
        pts = [me.vertices[i].co for i in vs]
        out.append(Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts),
                           max(p.z for p in pts))))
    return out  # [left pod, right pod]


def muzzles(obj):
    """The turret's six rocket tube mouths (#primary_trigger markers), turret space."""
    arm = next(m.object for m in obj.modifiers if m.type == "ARMATURE")  # the Pelican has its own triggers
    return [o.matrix_world.translation.copy() for o in bpy.data.objects
            if o.type == "EMPTY" and o.name.split(".")[0] == "#primary_trigger" and o.parent is arm]


def placed_meshes(obj, keep, tree, side):
    """Meshes of the whole turret (use `keep` to pick faces), one per pylon of one wing, Halo space.
    side +1 = left wing (+Y), -1 = right. -> [(mesh, info dict)]."""
    dg = bpy.context.evaluated_depsgraph_get()
    base = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), depsgraph=dg)
    base.transform(obj.matrix_world)
    left_pod, right_pod = pod_tops(base, keep)
    mid_pod = (left_pod + right_pod) / 2
    # the hinge: the connector's lowest points (the elevation pivot)
    conn = [base.vertices[i].co for p, k in zip(base.polygons, keep) if k and abs(p.center.y) < 0.45
            for i in p.vertices]
    zmin = min(c.z for c in conn)
    low = [c for c in conn if c.z < zmin + 0.05]
    hinge = Vector(((min(c.x for c in low) + max(c.x for c in low)) / 2, mid_pod.y, zmin))
    out = []
    for pylon in (find_pylon(tree, side * y) for y in PYLON_Y):
        x = pylon.x + (hinge.x - mid_pod.x) * SCALE  # pods centred fore-aft on the pylon, as before
        hit = tree.ray_cast(Vector((x, pylon.y, pylon.z - 2.0)), Vector((0, 0, 1)), 4.0)[0]
        tip_z = hit.z if hit is not None else pylon.z  # the pylon's bottom right above the hinge
        m = Matrix.Translation(Vector((x, pylon.y, tip_z + SINK))) @ Matrix.Scale(SCALE, 4)             @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Translation(-hinge)
        me = base.copy()
        me.transform(m)
        out.append((me, {"pylon": pylon, "scale": SCALE, "hinge": Vector((x, pylon.y, tip_z + SINK)), "matrix": m}))
    bpy.data.meshes.remove(base)
    return out
