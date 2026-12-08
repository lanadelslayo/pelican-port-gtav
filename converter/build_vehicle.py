"""Build the GTA V 'halopelican' fragment from the Halo Reach Pelican, using the user's own Cargobob as the template
(skeleton, bone tags, physics groups, wheel/seat/door semantics).

Run inside Blender with Sollumz:
  blender -b <ref_cargobob.blend> --python converter/build_vehicle.py -- <pelican_raw.blend> <tex_out_dir> <out.blend>

Coordinates: Halo X fwd / Y left / Z up (metres) -> GTA X right / Y fwd / Z up:
  gta = (-hy, hx, hz - ORIGIN_DROP)
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
PELICAN_BLEND, TEX_OUT, OUT_BLEND = Path(argv[0]), Path(argv[1]), Path(argv[2])
TEX_OUT.mkdir(parents=True, exist_ok=True)

NAME = "halopelican"
ORIGIN_DROP = 3.0  # Halo z of the new vehicle origin (roughly mid-fuselage height)
OLIVE = np.array([0.147, 0.162, 0.091])  # Halo colour-change primary (linear)
HULL_ALBEDO = 0.13  # target mean linear albedo for the tinted hull (olive drab paint ~12-15%). Halo's own maths
# (diffuse^1.95 * primary) gives ~2.6%, which GTA's physically lit renderer shows as black.
H2G = Matrix.Translation((0, 0, -ORIGIN_DROP)) @ Matrix.Rotation(math.radians(90), 4, "Z")


def log(*a):
    print("[build]", *a, flush=True)


def h2g(v):
    return H2G @ Vector(v)


# ---------------------------------------------------------------------------------------------------------------
# 1. bring in the Halo objects
# ---------------------------------------------------------------------------------------------------------------
with bpy.data.libraries.load(str(PELICAN_BLEND), link=False) as (src, dst):
    dst.objects = list(src.objects)
halo = {o.name: o for o in dst.objects if o is not None}
scratch = bpy.data.collections.new("halo_src")
bpy.context.scene.collection.children.link(scratch)
for o in halo.values():
    scratch.objects.link(o)
bpy.context.view_layer.update()

h_arm = next(o for o in halo.values() if o.type == "ARMATURE" and o.name.startswith("pelican armature"))
h_bone = {b.name: (h_arm.matrix_world @ b.head_local) for b in h_arm.data.bones}
h_marker = {o.name.split(".")[0] if o.name.endswith(tuple(f".{i:03d}" for i in range(1, 20))) else o.name:
            o.matrix_world.translation.copy() for o in halo.values() if o.type == "EMPTY" and o.name.startswith("#")}
h_marker_all = {o.name: o.matrix_world.copy() for o in halo.values() if o.type == "EMPTY" and o.name.startswith("#")}
log("halo bones", len(h_bone), "markers", len(h_marker_all))


def world_tris(obj, keep_face=None):
    """Return (positions[N,3] GTA space, normals, uvs, material per face, face groups) as a bmesh copy."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
    me.transform(H2G @ obj.matrix_world)
    return me


def dominant_group(obj, me):
    """Per-face dominant Halo bone name (rigid parts are single-bone skinned)."""
    names = {g.index: g.name for g in obj.vertex_groups}
    vbone = []
    for v in me.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        vbone.append(names.get(best.group) if best else None)
    return [vbone[p.vertices[0]] for p in me.polygons]


# ---------------------------------------------------------------------------------------------------------------
# 2. textures: bake Halo shading into GTA-ready PNGs
# ---------------------------------------------------------------------------------------------------------------
def img_pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


TEXCONV = Path(__file__).resolve().parents[1] / "tools" / "dl" / "texconv" / "texconv.exe"


def to_dds(png: Path) -> Path:
    """BC3 (DXT5) with a full mip chain, the usual format for GTA vehicle textures."""
    import subprocess
    w, h = bpy.data.images.load(str(png), check_existing=True).size
    # Gen9 block-compressed textures stop at 4x4 (Sollumz/szio and the game both expect that), not 1x1
    mips = max(1, int(math.log2(min(w, h))) - 1)
    subprocess.run([str(TEXCONV), "-nologo", "-y", "-f", "BC3_UNORM", "-m", str(mips), "-o", str(png.parent), str(png)],
                   check=True, capture_output=True)
    return png.with_suffix(".dds")


def save_png(arr, name):
    # block-compressed textures need at least 4x4 (Halo has 1x1 placeholder maps)
    if arr.shape[0] < 4 or arr.shape[1] < 4:
        arr = np.tile(arr, (max(1, 4 // arr.shape[0]), max(1, 4 // arr.shape[1]), 1))[:max(4, arr.shape[0]), :max(4, arr.shape[1])]
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    path = TEX_OUT / f"{name}.png"
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return to_dds(path)


def lin_to_srgb(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 0), 1 / 2.4) - 0.055)


def halo_textures(mat):
    nodes = mat.node_tree.nodes
    tex = {}
    for n in nodes:
        if n.type == "TEX_IMAGE" and n.image:
            for l in n.outputs["Color"].links:
                tex.setdefault(l.to_node.type, n.image)
    # the diffuse is whichever image feeds Base Color (directly, through the gamma node or the colour-change group)
    diffuse = None
    for n in nodes:
        if n.type != "TEX_IMAGE" or not n.image:
            continue
        for l in n.outputs["Color"].links:
            to = l.to_node
            if to.type == "GAMMA" or (to.type == "BSDF_PRINCIPLED" and l.to_socket.name == "Base Color"):
                diffuse = n.image
    normal = tex.get("NORMAL_MAP")
    tinted = any(n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith("Color Change") for n in nodes)
    gamma = next((n.inputs[1].default_value for n in nodes if n.type == "GAMMA"), 1.0)
    return diffuse, normal, tinted, gamma


baked = {}


def bake_material(mat):
    """-> dict(diffuse=path, spec=path|None, normal=path|None) for a Halo material."""
    if mat.name in baked:
        return baked[mat.name]
    diffuse, normal, tinted, gamma = halo_textures(mat)
    out = {"diffuse": None, "spec": None, "normal": None}
    if diffuse is not None:
        diffuse.colorspace_settings.name = "Non-Color"  # raw stored values
        px = img_pixels(diffuse)
        rgb, a = px[..., :3], px[..., 3:4]
        if tinted:
            # Halo: diffuse^gamma (to linear) * primary colour -> store sRGB for GTA
            lin = np.power(rgb, gamma) * (OLIVE / OLIVE.max())
            lin *= HULL_ALBEDO / max(1e-4, float(lin.mean()))
            rgb = lin_to_srgb(np.clip(lin, 0, 1))
        out["diffuse"] = save_png(np.concatenate([rgb, np.ones_like(a)], -1), f"{NAME}_{mat.name}_d")
        # diffuse alpha is Halo's specular mask
        out["spec"] = save_png(np.concatenate([np.repeat(a, 3, -1), np.ones_like(a)], -1), f"{NAME}_{mat.name}_s")
    if normal is not None:
        normal.colorspace_settings.name = "Non-Color"
        n = img_pixels(normal)
        out["normal"] = save_png(n, f"{NAME}_{mat.name}_n")
    baked[mat.name] = out
    log("baked", mat.name, {k: (v.name if v else None) for k, v in out.items()}, "tinted" if tinted else "")
    return out


# ---------------------------------------------------------------------------------------------------------------
# 3. Sollumz materials
# ---------------------------------------------------------------------------------------------------------------
from bl_ext.user_default.sollumz.ydr.shader_materials import create_shader  # noqa: E402

gta_mats = {}


def set_tex(m, param, path):
    node = m.node_tree.nodes.get(param)
    if node is None or path is None:
        return
    img = bpy.data.images.load(str(path), check_existing=True)
    if param != "DiffuseSampler":
        img.colorspace_settings.name = "Non-Color"
    node.image = img
    node.texture_properties.embedded = False  # shipped in halopelican.ytd


def gta_material(halo_mat):
    name = halo_mat.name
    if name in gta_mats:
        return gta_mats[name]
    blend = getattr(halo_mat, "blend_method", "OPAQUE")
    is_glass = "glass" in name and "trans" in name
    is_decal = "decal" in name
    if is_glass:
        m = create_shader("vehicle_vehglass.sps")
    elif is_decal:
        m = create_shader("vehicle_decal.sps")
    else:
        m = create_shader("vehicle_mesh.sps")
    m.name = f"{NAME}_{name}"
    t = bake_material(halo_mat)
    set_tex(m, "DiffuseSampler", t["diffuse"])
    if not is_glass and not is_decal:
        set_tex(m, "BumpSampler", t["normal"])
        set_tex(m, "SpecSampler", t["spec"])
    if is_decal:
        # decals need the real alpha
        d = halo_textures(halo_mat)[0]
        if d is not None:
            px = img_pixels(d)
            p = save_png(px, f"{NAME}_{name}_da")
            set_tex(m, "DiffuseSampler", p)
    gta_mats[name] = m
    log("material", m.name, "<-", name, f"({blend})")
    return m


# ---------------------------------------------------------------------------------------------------------------
# 4. carve the Halo meshes into GTA parts
# ---------------------------------------------------------------------------------------------------------------
PART_OF_BONE = {
    "b_hatch_lower": "door_dside_r",   # cargo ramp
    "b_hatch_upper": "boot",           # upper tail hatch (new bone)
}
DROP_MATERIALS = {"pelican_hull_damaged", "cov_damage_blast_mark_01", "cov_damage_charred_hole_01",
                  "hum_damage_streak", "hum_damage_ripped_open_tech_03", "bloody_interior", "unsc_decals_fp"}

parts = {}  # gta bone -> bmesh


def add_faces(target, me, face_mask, mat_map):
    bm = parts.setdefault(target, bmesh.new())
    src = bmesh.new()
    src.from_mesh(me)
    src.faces.ensure_lookup_table()
    drop = [f for f in src.faces if not face_mask[f.index]]
    bmesh.ops.delete(src, geom=drop, context="FACES")
    # remap material indices into the target's material list
    tmp = bpy.data.meshes.new("tmp")
    src.to_mesh(tmp)
    src.free()
    for i, m in enumerate(me.materials):
        tmp.materials.append(m)
    off = len(bm.verts)
    uv_src = tmp.uv_layers.active
    uv_dst = bm.loops.layers.uv.get("UVMap 0") or bm.loops.layers.uv.new("UVMap 0")  # Sollumz naming
    for v in tmp.vertices:
        bm.verts.new(v.co)
    bm.verts.ensure_lookup_table()
    mats = mat_map.setdefault(target, [])
    for p in tmp.polygons:
        hm = tmp.materials[p.material_index]
        if hm is None or hm.name.split(".")[0] in DROP_MATERIALS:
            continue
        gm = gta_material(hm)
        if gm not in mats:
            mats.append(gm)
        try:
            f = bm.faces.new([bm.verts[off + i] for i in p.vertices])
        except ValueError:
            continue
        f.material_index = mats.index(gm)
        f.smooth = True
        if uv_src:
            for loop, li in zip(f.loops, p.loop_indices):
                u, v = uv_src.data[li].uv
                loop[uv_dst].uv = (u, v)
    bpy.data.meshes.remove(tmp)


mat_map = {}
wheel_src = None
def source_model(o):
    """RMF scene name from the parent chain ('pelican', 'pelican_interior', 'pelican_chin_gun')."""
    p = o.parent
    while p is not None:
        if "::" in p.name:
            return p.name.split("::")[0]
        p = p.parent
    return ""


for o in [o for o in halo.values() if o.type == "MESH"]:
    coll = source_model(o)
    log("mesh", o.name, "from", coll)
    perm = o.name.split(":")[-1]
    if perm in ("major", "destroyed") or "cockpit_blood" in o.name or "bloody" in o.name:
        continue
    me = world_tris(o)
    if coll.startswith("pelican_chin_gun"):
        # place the chin gun at the #turret marker (gun is modelled around its own origin)
        me.transform(H2G @ h_marker_all["#turret"] @ (H2G @ o.matrix_world).inverted())
        add_faces("bodyshell", me, [True] * len(me.polygons), mat_map)
    elif coll.startswith("pelican_interior"):
        # the interior is a separate Halo object attached (its #attach_interior = origin) at the Pelican's
        # #spawn_interior marker
        me.transform(H2G @ Matrix.Translation(h_marker_all["#spawn_interior"].translation) @ H2G.inverted())
        add_faces("chassis", me, [True] * len(me.polygons), mat_map)
    elif "glass_transparent" in o.name:
        add_faces("windscreen", me, [True] * len(me.polygons), mat_map)
    else:
        groups = dominant_group(o, me)
        targets = [PART_OF_BONE.get(g, "bodyshell") for g in groups]
        for t in set(targets):
            if t == "WHEEL_DROP":
                continue
            mask = [tt == t for tt in targets]
            if t == "WHEEL":
                wheel_src = (me.copy(), mask)
                continue
            add_faces(t, me, mask, mat_map)
    bpy.data.meshes.remove(me)

for k, bm in parts.items():
    log("part", k, "faces", len(bm.faces), "materials", [m.name for m in mat_map.get(k, [])])

# ---------------------------------------------------------------------------------------------------------------
# 5. re-skeleton: move Cargobob bones to Pelican positions
# ---------------------------------------------------------------------------------------------------------------
arm = next(o for o in bpy.data.objects if getattr(o, "sollum_type", "") == "sollumz_fragment")
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones


def move_bone(name, pos, with_children=True, rot_z_deg=None):
    b = eb.get(name)
    if b is None:
        log("missing bone", name)
        return
    delta = Vector(pos) - b.head
    todo = [b] + (list(b.children_recursive) if with_children else [])
    for x in todo:
        x.head += delta
        x.tail += delta
    if rot_z_deg is not None:
        R = Matrix.Translation(b.head) @ Matrix.Rotation(math.radians(rot_z_deg), 4, "Z") @ Matrix.Translation(-b.head)
        b.transform(R, scale=False, roll=True)


# Halo's bind pose has the landing gear stowed. GTA still needs the template's wheels: without them a heli's body
# sinks into the ground and the physics pins it (verified in game: driveable, throttle 1.0, speed 0.0).
# Keep the Cargobob's small wheels, moved to just under the Pelican's belly (lowest hull point + 0.2 m clearance).
belly = min(v.co.z for v in parts["bodyshell"].verts)
WHEEL_R = 0.23  # Cargobob wheel radius (its wheel_*.col discs)
wz = belly - 0.2 + WHEEL_R
nose_y = h2g(h_bone["b_gear_front"]).y
for bname, pos in (("wheel_lf", (0.0, nose_y, wz)), ("hub_lf", (0.0, nose_y, wz)),
                   ("wheel_lr", (-1.6, -3.5, wz)), ("hub_lr", (-1.6, -3.5, wz)),
                   ("wheel_rr", (1.6, -3.5, wz)), ("hub_rr", (1.6, -3.5, wz))):
    move_bone(bname, Vector(pos))
log("wheels at z", round(wz, 2), "belly", round(belly, 2), "nose y", round(nose_y, 2))

move_bone("seat_dside_f", h2g(h_marker_all["#pelican_d"].translation))
move_bone("seat_pside_f", h2g(h_marker_all["#pelican_p_copilot"].translation))
for gta, halo_m, rot in [("seat_dside_r", "#pelican_p_l01", -90), ("seat_dside_r1", "#pelican_p_l02", -90),
                         ("seat_dside_r2", "#pelican_p_l03", -90), ("seat_dside_r3", "#pelican_p_l04", -90),
                         ("seat_pside_r", "#pelican_p_r01", 90), ("seat_pside_r1", "#pelican_p_r02", 90),
                         ("seat_pside_r2", "#pelican_p_r03", 90), ("seat_pside_r3", "#pelican_p_r04", 90)]:
    move_bone(gta, h2g(h_marker_all[halo_m].translation), rot_z_deg=rot)

move_bone("door_dside_r", h2g(h_bone["b_hatch_lower"]))
cockpit = h2g(h_marker_all["#cockpit"].translation)
move_bone("door_dside_f", cockpit + Vector((-1.3, 0, 0)))
move_bone("door_pside_f", cockpit + Vector((1.3, 0, 0)))
move_bone("windscreen", cockpit + Vector((0, 2.5, 0.6)), with_children=False)
move_bone("steeringwheel", h2g((h_marker_all["#hand_left_pilot"].translation + h_marker_all["#hand_right_pilot"].translation) / 2))
move_bone("rotor_main", h2g(h_marker_all["#crane"].translation))
move_bone("rotor_rear", h2g(h_marker_all["#tailend"].translation))
move_bone("engine", h2g((h_bone["b_engine_l_main"] + h_bone["b_engine_r_main"]) / 2))
move_bone("exhaust", h2g(h_marker_all["#fx_thrusters_back.003"].translation))
move_bone("exhaust_2", h2g(h_marker_all["#fx_thrusters_back.002"].translation))
move_bone("petroltank", h2g(h_marker_all["#tailmid"].translation))
move_bone("interiorlight", h2g(h_marker_all["#spawn_interior"].translation) + Vector((0, 0, 1.4)))

# new bone for the upper tail hatch
if "boot" not in eb:
    up = eb.new("boot")
    up.head = h2g(h_bone["b_hatch_upper"])
    up.tail = up.head + Vector((0, 0.05, 0))
    up.parent = eb["chassis"]
bpy.ops.object.mode_set(mode="OBJECT")
boot = arm.data.bones["boot"]
boot.sollumz_use_physics = True
ref_gp = arm.data.bones["door_dside_r"].group_properties
boot.bone_properties.flags_enum = arm.data.bones["door_dside_r"].bone_properties.flags_enum
log("boot flags", boot.bone_properties.flags_enum, "tag", boot.bone_properties.tag)
for k in ("strength", "force_transmission_scale_up", "force_transmission_scale_down", "joint_stiffness",
          "min_soft_angle_1", "max_soft_angle_1", "damage_health", "weapon_health", "latch_strength"):
    setattr(boot.group_properties, k, getattr(ref_gp, k))
# hinge: the template doors carry a LIMIT_ROTATION pose constraint (ramp: local X 0..0.873 rad). The upper hatch
# hinges on its top edge and swings up/back, i.e. the opposite sense.
pb = arm.pose.bones["boot"]
for c in list(pb.constraints):
    pb.constraints.remove(c)
lim = pb.constraints.new("LIMIT_ROTATION")
lim.owner_space = "LOCAL"
lim.use_limit_x = lim.use_limit_y = lim.use_limit_z = True
lim.min_x, lim.max_x = -1.3, 0.0
log("bones moved")

# ---------------------------------------------------------------------------------------------------------------
# 6. drawable models: swap geometry into the Cargobob objects (all LOD levels)
# ---------------------------------------------------------------------------------------------------------------
drawable = next(o for o in arm.children if getattr(o, "sollum_type", "") == "sollumz_drawable")
keep = {"bodyshell", "chassis", "door_dside_r", "windscreen", "wheel_lf.child"}
for o in list(drawable.children):
    if o.name not in keep:
        bpy.data.objects.remove(o, do_unlink=True)


def mesh_from_bm(bm, name, mats, bone=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    for m in mats:
        me.materials.append(m)
    me.validate()
    for extra in ("UVMap 1", "UVMap 2"):  # some vehicle shaders sample UV1/UV2 (glass, decals)
        if extra not in me.uv_layers and "UVMap 0" in me.uv_layers:
            uvx = me.uv_layers.new(name=extra)
            src_uv = me.uv_layers["UVMap 0"].data
            for i, d in enumerate(uvx.data):
                d.uv = src_uv[i].uv
    # GTA vehicle vertex colour (Color 1): R = ambient occlusion, G = body deformation, B = BURN LEVEL, A as the
    # template uses it. All-white means "fully burnt" and renders the part charcoal black.
    body = name.split("_hi")[0] in ("bodyshell", "boot", "door_dside_r")
    rgba = (1.0, 0.7, 0.0, 0.075) if body else (1.0, 0.1, 0.0, 1.0)  # values from the Cargobob's own parts
    ca = me.color_attributes.new("Color 1", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", list(rgba) * len(me.loops))
    return me


def assign_lods(obj, me):
    for lv in ("very_high", "high", "medium", "low", "very_low"):
        getattr(obj.sz_lods, lv).mesh = None
    obj.sz_lods.very_high.mesh = me
    obj.sz_lods.high.mesh = me
    obj.sz_lods.medium.mesh = me
    obj.sz_lods.low.mesh = me
    obj.sz_lods.set_highest_lod_active()


def bind_rigid(obj, bone):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")


def make_model(bone, bm, mats, template):
    obj = bpy.data.objects.get(bone) or bpy.data.objects[template].copy()
    if obj.name not in drawable.children:
        obj.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(obj) if not obj.users_collection else None
        obj.parent = drawable
        obj.name = bone
    me = mesh_from_bm(bm, f"{bone}_hi", mats)
    obj.data = me
    assign_lods(obj, me)
    bind_rigid(obj, bone)
    log("model", bone, len(me.polygons), "faces")
    return obj


for bone, bm in parts.items():
    make_model(bone, bm, mat_map.get(bone, []), "door_dside_r")


# ---------------------------------------------------------------------------------------------------------------
# 7. collision: convex hulls from the Pelican shape, linked to bones like the template's
# ---------------------------------------------------------------------------------------------------------------
composite = next(o for o in arm.children if getattr(o, "sollum_type", "") == "sollumz_bound_composite")
template_geom = bpy.data.objects["chassis.col"]
template_door = bpy.data.objects["door_dside_r.col"]
for o in list(composite.children_recursive):
    if not o.name.startswith(("wheel_", "chassis_dummy")) and o is not template_geom and o is not template_door:
        bpy.data.objects.remove(o, do_unlink=True)


def hull_from_points(points, name, template, bone, mass):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    # simplify to keep the hull light
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(8), verts=bm.verts, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    obj = template.copy()
    obj.data = bpy.data.meshes.new(name)
    bone_inv = arm.data.bones[bone].matrix_local.inverted()
    bm.transform(bone_inv)  # collision meshes live in bone space
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.materials.append(template.data.materials[-1])
    for c in obj.constraints:
        if c.type == "COPY_TRANSFORMS":
            c.subtarget = bone
    obj.name = name
    for coll in composite.users_collection:
        coll.objects.link(obj)
    obj.parent = composite
    obj.child_properties.mass = mass
    log("hull", name, len(obj.data.polygons), "tris, mass", mass)
    return obj


body = parts["bodyshell"]
pts = [v.co.copy() for v in body.verts]
P = np.array([tuple(p) for p in pts])
# GTA axes now: x right, y fwd, z up
sections = {
    "fuselage": (np.abs(P[:, 0]) < 2.6),
    "wing_l": (P[:, 0] <= -2.6) & (P[:, 1] > -4.0),
    "wing_r": (P[:, 0] >= 2.6) & (P[:, 1] > -4.0),
    "tail_l": (P[:, 0] <= -2.6) & (P[:, 1] <= -4.0),
    "tail_r": (P[:, 0] >= 2.6) & (P[:, 1] <= -4.0),
}
masses = {"fuselage": 9000.0, "wing_l": 2500.0, "wing_r": 2500.0, "tail_l": 1500.0, "tail_r": 1500.0}
for i, (sec, mask) in enumerate(sections.items()):
    sel = P[mask]
    if len(sel) < 8:
        log("section empty", sec)
        continue
    # fuselage: split front/back so the hull hugs the shape better
    if sec == "fuselage":
        for j, (lo, hi) in enumerate([(-99, -6), (-6, 4), (4, 99)]):
            s2 = sel[(sel[:, 1] >= lo) & (sel[:, 1] < hi)]
            if len(s2) >= 8:
                hull_from_points([Vector(p) for p in s2], f"chassis.col.{sec}{j}", template_geom, "chassis",
                                 masses[sec] / 3)
    else:
        hull_from_points([Vector(p) for p in sel], f"chassis.col.{sec}", template_geom, "chassis", masses[sec])

ramp = parts["door_dside_r"]
hull_from_points([v.co.copy() for v in ramp.verts], "door_dside_r.col.ramp", template_door, "door_dside_r", 400.0)
if "boot" in parts:
    hull_from_points([v.co.copy() for v in parts["boot"].verts], "boot.col", template_door, "boot", 300.0)

for bname in ("rotor_main", "rotor_rear"):
    c = arm.data.bones[bname].matrix_local.translation
    cube = [c + Vector((x, y, z)) * 0.15 for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    hull_from_points(cube, f"{bname}.col", template_door, bname, 50.0)
for bname in ("door_dside_f", "door_pside_f", "window_lf", "window_rf", "windscreen", "vehicle_blocker",
              *[f"misc_{c}" for c in "abcdefghij"]):
    if bname in arm.data.bones:
        arm.data.bones[bname].sollumz_use_physics = False
bpy.data.objects.remove(template_geom, do_unlink=True)
bpy.data.objects.remove(template_door, do_unlink=True)


# vehicle bounding box (chassis_dummy) to the new extents
allp = np.array([tuple(v.co) for bm in parts.values() for v in bm.verts])
lo, hi = allp.min(0), allp.max(0)
dummy = bpy.data.objects.get("chassis_dummy.col")
if dummy is not None:
    dlo = np.array([min(v.co[i] for v in dummy.data.vertices) for i in range(3)])
    dhi = np.array([max(v.co[i] for v in dummy.data.vertices) for i in range(3)])
    for v in dummy.data.vertices:
        t = (np.array(v.co) - dlo) / np.maximum(dhi - dlo, 1e-6)
        v.co = Vector(lo + t * (hi - lo))
log("extents lo", lo.round(2).tolist(), "hi", hi.round(2).tolist())

# texture dictionary 'halopelican' with every image the materials use
txds = bpy.context.scene.sz_txds
for t in list(txds.texture_dictionaries):
    pass
txd = txds.new_texture_dictionary()
txd.name = NAME
seen = set()
for m in gta_mats.values():
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.image.name not in seen:
            seen.add(n.image.name)
            if not n.image.packed_file:
                n.image.pack()
            txd.new_texture(n.image)
log("txd textures", len(seen))

# ---------------------------------------------------------------------------------------------------------------
# 8. names, cleanup, save
# ---------------------------------------------------------------------------------------------------------------
arm.name = NAME
drawable.name = f"{NAME}.mesh"
composite.name = f"{NAME}.col"
for o in list(scratch.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.data.collections.remove(scratch)
bpy.ops.outliner.orphans_purge(do_recursive=True)
OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND.resolve()))
log("saved", OUT_BLEND)
