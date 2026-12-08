"""Build the GTA V 'halopelican' VTOL from the Halo Reach Pelican, using the user's own Avenger as the template:
tilting nacelles (engine_l/engine_r), retractable landing gear (gear_f/gear_rl/gear_rr), cargo ramp (boot),
thruster exhausts, VTOL hover/forward flight.

Run inside Blender with Sollumz:
  blender -b <ref_avenger.blend> --python converter/build_vtol.py -- <pelican_raw.blend> <tex_out_dir> <out.blend>

Coordinates: Halo X fwd / Y left / Z up (metres) -> GTA X right / Y fwd / Z up:  gta = (-hy, hx, hz - ORIGIN_DROP)
"""
import collections
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
PELICAN_BLEND, TEX_OUT, OUT_BLEND = Path(argv[0]), Path(argv[1]), Path(argv[2])
SABRE_BLEND = Path(argv[3]) if len(argv) > 3 else None  # optional: Reach Sabre cockpit fitted as the flight deck
# VTOL_COCKPIT=h3: argv[3] is the Halo 3 Pelican instead (build/blend/h3_pelican_raw.blend) and its own cockpit is the
# flight deck. Reach's Pelican shares Halo 3's layout -- seat / cockpit markers match to the centimetre -- so it drops
# in untransformed.
ROCKET_BLEND = Path(argv[4]) if len(argv) > 4 else None  # optional: rocket Warthog turret -> pods on the wing pylons
TEX_OUT.mkdir(parents=True, exist_ok=True)

import os
NAME = os.environ.get("VTOL_NAME", "halopelican")
SKIP_BONES = os.environ.get("VTOL_SKIP_BONES") == "1"      # bisect: keep the Avenger skeleton untouched
NO_REORIENT = os.environ.get("VTOL_NO_REORIENT") == "1"    # bisect: move bones but never rewrite their matrices
ORIGIN_DROP = 3.0  # Halo z of the new vehicle origin (roughly mid-fuselage height)
OLIVE = np.array([0.147, 0.162, 0.091])  # Halo colour-change primary (linear)
SABRE_ALBEDO = 0.08  # minimum mean linear albedo for the Sabre cockpit panels
COCKPIT = os.environ.get("VTOL_COCKPIT", "sabre")  # "sabre" or "h3"
# Halo x where the Halo 3 cockpit starts: Reach's bay bulkhead (y 8.2). At 9.3 the doorway passage between them lost
# both Reach's and Halo 3's ceiling / upper walls and the bay looked out at the sky (user screenshot); from 8.25 Halo
# 3's own closed bulkhead (y 8.30, door panel) ends the bay. build/probe_holes.py maps what is left.
H3_CUT_X = float(os.environ.get("VTOL_H3_CUT", 8.25))
H3_FROM_X = H3_CUT_X - 0.2  # Halo 3 faces kept from here: its door jambs reach back to 8.14 (a 2 cm slit by the door)
H3_BULKHEAD_Y = 8.30  # Halo 3 bulkhead face. Its floor is 4 cm above Reach's, so Reach's bay floor (ends 8.23) runs on
#                       0.3 m under the bulkhead or a sliver of sky shows below the door panel (probe_holes.py)
H3_KEEP = {"pelican_interior", "pelican_instances", "pelican_troop_seat", "pelican_monitor", "pelican_screen"}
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
    # block-compressed mip chains need power-of-two sides (the Sabre's 248x372 screen broke the .ytd)
    p2 = lambda n: max(4, 2 ** round(math.log2(n)))
    if (w & (w - 1)) or (h & (h - 1)):
        img.scale(p2(w), p2(h))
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
        alpha = np.ones_like(a)
        if (mat.name.startswith("sabre_interior") and "screens" not in mat.name) or (
                mat.name.startswith("h3_") and not mat.name.startswith(("h3_pelican_screen", "h3_pelican_monitor"))):
            # Reach lights its cockpits hard; in GTA the Sabre panels read black. Lift to a realistic dark-grey albedo.
            lin = np.power(np.clip(rgb, 0, 1), 2.2)
            lin *= max(1.0, SABRE_ALBEDO / max(1e-4, float(lin.mean())))
            rgb = lin_to_srgb(np.clip(lin, 0, 1))
        if mat.name.startswith("cockpit_screen"):
            # the Sabre's hologram is additive in Reach; as a GTA decal its brightness becomes its opacity
            alpha = np.clip(rgb.max(-1, keepdims=True) * 1.6, 0, 1)
        out["diffuse"] = save_png(np.concatenate([rgb, alpha], -1), f"{NAME}_{mat.name}_d")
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
    is_glass = "glass" in name  # both Halo canopy glasses (opaque + trans) become see-through vehicle glass
    is_decal = "decal" in name or name.startswith("cockpit_screen")   # + the Sabre hologram (alpha = brightness)
    is_screen = name.startswith(("sabre_illum_screens", "sabre_interior_screens", "h3_pelican_screen",
                                 "h3_pelican_monitor"))
    if is_glass:
        m = create_shader("vehicle_vehglass.sps")
    elif is_decal:
        m = create_shader("vehicle_decal.sps")
    elif is_screen:
        m = create_shader("vehicle_dash_emissive_opaque.sps")
    else:
        m = create_shader("vehicle_mesh.sps")
    m.name = f"{NAME}_{name}"
    t = bake_material(halo_mat)
    set_tex(m, "DiffuseSampler", t["diffuse"])
    if is_glass:
        # GTA vehicle glass takes its opacity from the diffuse alpha; the baked textures are fully opaque, which made
        # the canopy a solid dark shell. Use a light smoked tint at ~30% opacity instead.
        tint = np.tile(np.array([0.16, 0.18, 0.2, 0.3], dtype=np.float32), (4, 4, 1))
        set_tex(m, "DiffuseSampler", save_png(tint, f"{NAME}_canopy_glass"))
    if not is_glass and not is_decal:
        set_tex(m, "BumpSampler", t["normal"])
        set_tex(m, "SpecSampler", t["spec"])
    if is_decal and not name.startswith("cockpit_screen"):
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
# 4. carve the Halo meshes into Avenger parts, posing gear (deployed) and nacelles (hover) on the way
# ---------------------------------------------------------------------------------------------------------------
PART_OF_BONE = {
    "b_hatch_lower": "boot",            # cargo ramp -> the Avenger's own rear ramp bone
    "b_hatch_upper": "bonnet",          # upper tail hatch -> script door slot 4
    # The four nacelles are "doors" in script slots 0-3 so HaloPelican.asi can mix pitch/roll/yaw into each one
    # (GTA's control surfaces only follow one axis each). Entry uses the side-hatch bones instead (LAYOUT_HALOPELICAN).
    # Halo left = GTA -X.
    "b_engine_l_main": "door_dside_f", "b_flaps_l": "door_dside_f",
    "b_engine_r_main": "door_pside_f", "b_flaps_r": "door_pside_f",
    "b_engine_l_rear": "door_dside_r", "b_engine_r_rear": "door_pside_r",
    "b_gear_front": "gear_f", "b_gear_front_tire": "TIRE_F",
    "b_landing_l_arm": "gear_rl", "b_landing_l_gear": "gear_rl", "b_landing_l_tire": "TIRE_RL",
    "b_landing_r_arm": "gear_rr", "b_landing_r_gear": "gear_rr", "b_landing_r_tire": "TIRE_RR",
    "b_l_gear_hatch": "gear_door_fl", "b_r_gear_hatch": "gear_door_fr",
}
CHAIN = {  # which pose matrix each Halo bone's vertices get
    "b_gear_front": "F", "b_gear_front_tire": "F",
    "b_landing_l_arm": "L", "b_landing_l_gear": "L", "b_landing_l_tire": "L",
    "b_landing_r_arm": "R", "b_landing_r_gear": "R", "b_landing_r_tire": "R",
    "b_engine_l_main": "NFL", "b_flaps_l": "NFL", "b_engine_r_main": "NFR", "b_flaps_r": "NFR",
    "b_engine_l_rear": "NRL", "b_engine_r_rear": "NRR",
}
# Doors only open one way from rest, so each nacelle is baked tilted back by NACELLE_RANGE_DEG and its door limit is
# 2x that: door ratio 0.5 = level, 0 / 1 = full tilt either way.
NACELLE_RANGE_DEG = 25.0
NACELLES = {"NFL": ("door_dside_f", "b_engine_l_main"), "NFR": ("door_pside_f", "b_engine_r_main"),
            "NRL": ("door_dside_r", "b_engine_l_rear"), "NRR": ("door_pside_r", "b_engine_r_rear")}
DROP_MATERIALS = {"pelican_hull_damaged", "cov_damage_blast_mark_01", "cov_damage_charred_hole_01",
                  "hum_damage_streak", "hum_damage_ripped_open_tech_03", "bloody_interior", "unsc_decals_fp"}
GROUND_HALO_Z = -0.5   # landed ground plane in Halo space: belly (z 0.31) ~0.8 m up (user's Halo 3 reference)
REAR_TRACK = 4.8       # |x| of the rear tyres: legs splay wide from the bay sides (Halo 3 rear-view reference, ramp = 4.06 m)


def rot_x_about(pivot, deg):
    return Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(deg), 4, "X") @ Matrix.Translation(-pivot)


def yz_angle(v):
    return math.degrees(math.atan2(v.z, v.y))


def norm_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def source_model(o):
    """RMF scene name from the parent chain ('pelican', 'pelican_interior', 'pelican_chin_gun')."""
    p = o.parent
    while p is not None:
        if "::" in p.name:
            return p.name.split("::")[0]
        p = p.parent
    return ""


# tyre radii from the stowed tyre geometry (the hull mesh is skinned to every Halo bone)
hull_obj = max((o for o in halo.values() if o.type == "MESH" and source_model(o) == "pelican"),
               key=lambda o: len(o.vertex_groups))
_me0 = world_tris(hull_obj)
_g0 = {g.index: g.name for g in hull_obj.vertex_groups}


def tyre_radius(bone):
    zs = [v.co.z for v in _me0.vertices
          if v.groups and _g0.get(max(v.groups, key=lambda g: g.weight).group) == bone]
    return (max(zs) - min(zs)) / 2 if zs else 0.4


r_f, r_r = tyre_radius("b_gear_front_tire"), tyre_radius("b_landing_l_tire")
bpy.data.meshes.remove(_me0)

# deployed gear. Reclaimer can't read Reach animations, so solve each leg's deploy rotation about its Halo hinge:
# a swing about the lateral axis (X) followed by a splay about the fore-aft axis (Y), hitting the ride-height and
# track targets. The product is one rotation (axis, angle); the GTA gear bone is aligned to that axis and its
# LIMIT_ROTATION undoes it to retract.
ground = h2g((0, 0, GROUND_HALO_Z)).z


def rot_about(pivot, axis, deg):
    return Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-pivot)


def solve_leg(P, T, r, track):
    """Swing down about the lateral axis (X), then for the rear legs yaw outward about the vertical (Z) to reach the
    track. User feedback: rolling the leg about the fore-aft axis tilts the feet inward (splay) or turns the leg
    upside down (172 deg flip); a yaw moves the foot sideways and keeps it upright."""
    best = None
    for a in range(-180, 181):
        for b in (range(-90, 91) if track is not None else (0,)):
            M = rot_about(P, "Z", b) @ rot_about(P, "X", a)
            t = M @ T
            err = (t.z - (ground + r)) ** 2 + ((abs(t.x) - track) ** 2 if track is not None else 0.0)
            err += 1e-6 * (a * a + b * b)
            if best is None or err < best[0]:
                best = (err, a, b)
    _, a, b = best
    M = rot_about(P, "Z", b) @ rot_about(P, "X", a)
    q = M.to_quaternion()
    axis, ang = q.axis, math.degrees(q.angle)
    return M, axis, ang, (a, b)


Pf, Tf = h2g(h_bone["b_gear_front"]), h2g(h_bone["b_gear_front_tire"])
POSE, gear_axis = {}, {}
POSE["F"], ax, ang, ab = solve_leg(Pf, Tf, r_f, None)
gear_axis["gear_f"] = (Pf, ax, ang)
log("gear_f swing/splay", ab, "tyre", tuple(round(x, 2) for x in POSE["F"] @ Tf))
for key, arm_b, tyre_b, gear in (("L", "b_landing_l_arm", "b_landing_l_tire", "gear_rl"),
                                 ("R", "b_landing_r_arm", "b_landing_r_tire", "gear_rr")):
    P, T = h2g(h_bone[arm_b]), h2g(h_bone[tyre_b])
    POSE[key], ax, ang, ab = solve_leg(P, T, r_r, REAR_TRACK)
    gear_axis[gear] = (P, ax, ang)

    log(gear, "swing/splay", ab, "tyre", tuple(round(x, 2) for x in POSE[key] @ T))
for key, (door, hb) in NACELLES.items():
    POSE[key] = rot_about(h2g(h_bone[hb]), "X", -NACELLE_RANGE_DEG)
log("ground z", round(ground, 2), "tyre r", round(r_f, 3), round(r_r, 3))

parts = {}  # gta bone -> bmesh
mat_map = {}
tyre_faces = {}  # TIRE_* -> [(mesh, face mask)] (deployed, GTA space)


def add_faces(target, me, face_mask):
    bm = parts.setdefault(target, bmesh.new())
    src = bmesh.new()
    src.from_mesh(me)
    src.faces.ensure_lookup_table()
    bmesh.ops.delete(src, geom=[f for f in src.faces if not face_mask[f.index]], context="FACES")
    tmp = bpy.data.meshes.new("tmp")
    src.to_mesh(tmp)
    src.free()
    for m in me.materials:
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
        if hm is None or hm.name.split(".")[0] in DROP_MATERIALS or hm.name.startswith("cockpit_screen"):
            # cockpit_screen_*: the Sabre's hologram display -- removed at the user's request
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
                loop[uv_dst].uv = uv_src.data[li].uv
    bpy.data.meshes.remove(tmp)


# ---- Sabre cockpit (Reach m45 objectsehicles\human\sabrettachments\cockpit): the Pelican's own interior
# has only a frame and a flat dash, so the Sabre's tandem cockpit becomes the flight deck. Its front seat cushion
# (leather faces ahead of the centre, below z -0.1) goes on the Pelican pilot seat marker; the under-tub is trimmed;
# Pelican interior faces inside the new cockpit's footprint are dropped.
sabre_box = None
if SABRE_BLEND is not None and COCKPIT == "h3":
    # Halo 3 Pelican: its cockpit (ahead of H3_CUT_X; walls, consoles, seats, monitors -- not its hull or glass)
    with bpy.data.libraries.load(str(SABRE_BLEND), link=False) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None:
            scratch.objects.link(o)
    bpy.context.view_layer.update()
    h3 = [o for o in dst.objects if o is not None and o.type == "MESH" and o.name.split(".")[0].split(":")[-1] == "base"]
    for o in h3:  # its material names clash with Reach's (pelican_interior, ...)
        for m in o.data.materials:
            if m is not None and not m.name.startswith("h3_"):
                m.name = "h3_" + m.name
    bm_c, mats_c = bmesh.new(), []  # all of its 'base' pieces, one mesh
    uv_c = bm_c.loops.layers.uv.new("UVMap")
    for o in h3:
        me = world_tris(o)
        uv_s = me.uv_layers.active
        for f in me.polygons:
            m = me.materials[f.material_index]
            if f.center.y < H3_FROM_X or m is None or m.name.split(".")[0][3:] not in H3_KEEP:  # Halo x -> GTA y
                continue
            if m not in mats_c:
                mats_c.append(m)
            try:
                nf = bm_c.faces.new([bm_c.verts.new(me.vertices[i].co) for i in f.vertices])
            except ValueError:
                continue
            nf.material_index = mats_c.index(m)
            if uv_s:
                for loop, li in zip(nf.loops, f.loop_indices):
                    loop[uv_c].uv = uv_s.data[li].uv
        bpy.data.meshes.remove(me)
    sabre_me = bpy.data.meshes.new("h3_cockpit")
    bm_c.to_mesh(sabre_me)
    bm_c.free()
    for m in mats_c:
        sabre_me.materials.append(m)
    # its bulkhead door slab (x 0.298..1.164, y 8.328..8.413) sits 3 cm behind the doorway (x 0.302..1.159, wall y 8.298)
    # with nothing closing the step: at an angle a slit of sky showed down each side of the door (probe_holes.py).
    # Bring the slab 1 cm ahead of the wall; it is 4 mm wider than the opening each side, so it covers the edges.
    door = [v for v in sabre_me.vertices if 0.29 < v.co.x < 1.17
            and H3_BULKHEAD_Y + 0.02 < v.co.y < H3_BULKHEAD_Y + 0.12 and -1.27 < v.co.z < 0.73]
    for v in door:
        v.co.y -= 0.04
    log("h3 bulkhead door slab vertices moved forward", len(door))
    P_s = np.array([tuple(v.co) for v in sabre_me.vertices])
    sabre_box = (P_s.min(0), P_s.max(0))
    sabre_cushion_z = h2g(h_marker_all["#pelican_d"].translation).z
    log("h3 cockpit:", len(sabre_me.polygons), "faces, box", sabre_box[0].round(2).tolist(), sabre_box[1].round(2).tolist(),
        "materials", sorted({m.name for m in sabre_me.materials}))
elif SABRE_BLEND is not None:
    with bpy.data.libraries.load(str(SABRE_BLEND), link=False) as (src, dst):
        dst.objects = list(src.objects)
    sabre = [o for o in dst.objects if o is not None and o.type == "MESH"]
    for o in dst.objects:
        if o is not None:
            scratch.objects.link(o)
    bpy.context.view_layer.update()
    so = max(sabre, key=lambda o: len(o.data.polygons))
    smat = so.matrix_world
    leather = [smat @ so.data.vertices[i].co for p in so.data.polygons
               if so.data.materials[p.material_index].name.startswith("sabre_interior_fiber") for i in p.vertices]
    front = [v for v in leather if v.x > 0.0 and v.z < -0.1]
    cushion = sum(front, Vector()) / len(front)
    pilot = h_marker_all["#pelican_d"].translation
    S2H = Matrix.Translation(pilot - cushion - Vector((0, 0, 0.05)))  # Sabre space -> Halo Pelican space
    me = bpy.data.meshes.new_from_object(so.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.transform(H2G @ S2H @ smat)
    tub_z = (H2G @ S2H @ cushion).z - 0.7
    P_s = np.array([tuple(v.co) for v in me.vertices])
    sabre_box = (P_s.min(0), P_s.max(0))
    sabre_me, sabre_cushion_z = me, (H2G @ S2H @ cushion).z
    log("sabre cockpit: cushion", tuple(round(x, 2) for x in cushion), "-> pilot", tuple(round(x, 2) for x in pilot),
        "box", sabre_box[0].round(2).tolist(), sabre_box[1].round(2).tolist())


def inside_sabre(me, p):
    """Old Pelican dash faces the Sabre replaces: inside its footprint and below dash height only, so the canopy
    frame struts survive (user screenshot: the first cut left broken slivers of the frame)."""
    if sabre_box is None:
        return False
    c = sum((me.vertices[i].co for i in p.vertices), Vector()) / len(p.vertices)
    if COCKPIT == "h3":
        return c.y > H3_CUT_X  # the Halo 3 cockpit replaces Reach's whole flight deck
    lo, hi = sabre_box
    if abs(c.x) >= hi[0] + 0.05 or not (lo[1] - 0.05 < c.y < hi[1] + 0.05):
        return False
    if lo[2] - 0.05 < c.z < sabre_cushion_z + 0.45:
        return True  # old dash
    # old pilot seat back / side consoles around the head (user: first-person look left/right was buried in them);
    # stop short of the windshield frame ahead of the pilot and of the canopy roof
    pilot_y = h2g(h_marker_all["#pelican_d"].translation).y
    return c.y < pilot_y + 0.3 and c.z < sabre_cushion_z + 1.25


ISLAND_MAX = 2.5  # m: pieces bigger than this (hull walls, canopy frame) are only trimmed face by face


def interior_keep_mask(me):
    """Faces of the old Pelican interior to keep. A face-by-face cut left jagged slivers of the seat back and side
    consoles beside the pilot's head (user screenshot, looking left), so any small connected piece that reaches
    into the Sabre zone is dropped whole."""
    cut = [inside_sabre(me, p) for p in me.polygons]
    if sabre_box is not None:
        # the old cockpit wall shell is one big piece; its faces right beside the head (behind the windscreen line)
        # showed as jagged shards looking left. Checked with back-face-culled renders: the view is clean without
        # them and the canopy struts ahead stay.
        eye = h2g(h_marker_all["#pelican_d"].translation) + Vector((0, 0, 0.75))
        wall = [m is not None and m.name.split(".")[0] == "pelican_interior" for m in me.materials]
        for i, p in enumerate(me.polygons):
            if wall and wall[p.material_index] and not cut[i]:
                c = sum((me.vertices[j].co for j in p.vertices), Vector()) / len(p.vertices)
                cut[i] = (c - eye).length < 1.3 and c.y < eye.y + 0.25
        log("interior: wall materials", sorted({m.name for m, w in zip(me.materials, wall) if w}))
    # islands by shared (welded) vertex positions -- world_tris splits vertices per face
    key = {i: tuple(round(x, 4) for x in v.co) for i, v in enumerate(me.vertices)}
    parent = {}

    def find(k):
        while parent.setdefault(k, k) != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for p in me.polygons:
        ks = [key[i] for i in p.vertices]
        for k in ks[1:]:
            parent[find(k)] = find(ks[0])
    island = [find(key[p.vertices[0]]) for p in me.polygons]
    lo, hi = {}, {}
    for p, isl in zip(me.polygons, island):
        for i in p.vertices:
            co = np.array(tuple(me.vertices[i].co))
            lo[isl] = np.minimum(lo.get(isl, co), co)
            hi[isl] = np.maximum(hi.get(isl, co), co)
    drop = {isl for isl, c in zip(island, cut) if c and (hi[isl] - lo[isl]).max() < ISLAND_MAX}
    keep = [not c and isl not in drop for c, isl in zip(cut, island)]
    # second pass: what the cut left of bigger pieces (a sliced left-side console) -- small leftovers near the
    # pilot's eye go too (user screenshot: jagged shards when looking left)
    if sabre_box is not None:
        eye = np.array(tuple(h2g(h_marker_all["#pelican_d"].translation))) + np.array((0, 0, 0.75))
        parent.clear()
        for p, k in zip(me.polygons, keep):
            if k:
                ks = [key[i] for i in p.vertices]
                for kk in ks[1:]:
                    parent[find(kk)] = find(ks[0])
        lo2, hi2, near = {}, {}, {}
        for p, k in zip(me.polygons, keep):
            if not k:
                continue
            isl = find(key[p.vertices[0]])
            for i in p.vertices:
                co = np.array(tuple(me.vertices[i].co))
                lo2[isl] = np.minimum(lo2.get(isl, co), co)
                hi2[isl] = np.maximum(hi2.get(isl, co), co)
                near[isl] = min(near.get(isl, 9e9), float(np.linalg.norm(co - eye)))
        drop2 = {isl for isl in near if near[isl] < 1.0 and (hi2[isl] - lo2[isl]).max() < 1.2}
        keep = [k and find(key[p.vertices[0]]) not in drop2 for p, k in zip(me.polygons, keep)]
        log("interior: leftover pieces near the eye dropped", len(drop2))
    log("interior: islands dropped whole", len(drop), "faces cut", sum(cut), "faces kept", sum(keep), "of", len(keep))
    return keep


for o in [o for o in halo.values() if o.type == "MESH"]:
    coll = source_model(o)
    perm = o.name.split(":")[-1]
    if perm in ("major", "destroyed") or "cockpit_blood" in o.name or "bloody" in o.name:
        continue
    me = world_tris(o)
    if coll.startswith("pelican_chin_gun"):
        me.transform(H2G @ h_marker_all["#turret"] @ (H2G @ o.matrix_world).inverted())
        add_faces("bodyshell", me, [True] * len(me.polygons))
    elif coll.startswith("pelican_interior"):
        # attached at the Pelican's #spawn_interior marker (its own #attach_interior is its origin)
        me.transform(H2G @ Matrix.Translation(h_marker_all["#spawn_interior"].translation) @ H2G.inverted())
        keep = interior_keep_mask(me)
        if COCKPIT == "h3" and sabre_box is not None:
            # 7 cm sky strip between Reach's floor end and the Halo 3 bulkhead: run the floor on under the bulkhead
            stretched = set()
            for p, k in zip(me.polygons, keep):
                if k and p.normal.z > 0.9 and all(me.vertices[i].co.z < -1.2 for i in p.vertices):
                    for i in p.vertices:
                        v = me.vertices[i].co
                        if H3_CUT_X - 0.1 < v.y <= H3_CUT_X:
                            v.y = H3_BULKHEAD_Y + 0.3
                            stretched.add(i)
            log("interior: floor vertices stretched under the h3 bulkhead", len(stretched))
        add_faces("chassis", me, keep)
    elif "glass_transparent" in o.name or o.name.startswith("glass:"):
        # glass skinned to a hatch rides on that hatch (user: the upper hatch's window pane stayed hanging in the
        # doorway when it opened); the rest is the fixed canopy
        names = {g.index: g.name for g in o.vertex_groups}
        vb = [names.get(max(v.groups, key=lambda g: g.weight).group) if v.groups else None for v in me.vertices]
        targets = [{"b_hatch_upper": "bonnet", "b_hatch_lower": "boot"}.get(vb[p.vertices[0]], "windscreen")
                   for p in me.polygons]
        for t in set(targets):
            add_faces(t, me, [tt == t for tt in targets])
        log("glass", o.name, {t: targets.count(t) for t in set(targets)})
    else:
        names = {g.index: g.name for g in o.vertex_groups}
        vbone = []
        for v in me.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            vb = names.get(best.group) if best else None
            vbone.append(vb)
            if vb in CHAIN:
                v.co = POSE[CHAIN[vb]] @ v.co
        targets = [PART_OF_BONE.get(vbone[p.vertices[0]], "bodyshell") for p in me.polygons]
        for t in set(targets):
            mask = [tt == t for tt in targets]
            if t.startswith("TIRE_"):
                tyre_faces.setdefault(t, []).append((me.copy(), mask))
                continue
            add_faces(t, me, mask)
    bpy.data.meshes.remove(me)

# ---- rocket pods (converter/rocket_pods.py): a whole cut-down rocket Warthog turret hung by its hinge from each of
# the four wing pylons. The pylons ride on the front nacelles (door parts), but the units must stay level with the
# hull whatever the nacelles do (user), and GTA can only swing door slots -- all six are taken. So the unit is NOT
# part of the Pelican model: it becomes its own prop (halopelican_rocketpod, origin = hinge, Pelican axes, level) that
# HaloPelican.asi attaches at each hinge every frame. Here: the prop mesh (written to <out>_rocketpod_src.blend for
# converter/build_pod_prop.py) and mod/src/pod_data.h (hinges in the door's rest pose, the reference bones the
# script measures each nacelle's angle with, and the tube mouths for firing).
if ROCKET_BLEND is not None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rocket_pods
    hull = [o for o in halo.values() if o.type == "MESH" and source_model(o) == "pelican"
            and o.name.split(":")[-1] not in ("major", "destroyed")]
    tree = rocket_pods.hull_tree(hull)
    r_obj, r_keep = rocket_pods.load(ROCKET_BLEND, scratch)
    r_muzzles = rocket_pods.muzzles(r_obj)
    pod_units, pod_prop, pod_tubes = [], None, None
    for side, key in ((1, "NFL"), (-1, "NFR")):
        door = NACELLES[key][0]
        for me, info in rocket_pods.placed_meshes(r_obj, r_keep, tree, side):
            hinge = H2G @ info["hinge"]  # level (door ratio 0.5), Pelican space
            pod_units.append((door, POSE[key] @ hinge))  # the door's rest pose (ratio 0), as the skeleton has it
            if pod_prop is None:
                me.transform(Matrix.Translation(-hinge) @ H2G)
                parts_bak, parts = parts, {}
                add_faces("ROCKETPOD", me, r_keep)
                pod_prop, parts = parts.pop("ROCKETPOD"), parts_bak
                pod_tubes = [Matrix.Translation(-hinge) @ H2G @ info["matrix"] @ t for t in r_muzzles]
            bpy.data.meshes.remove(me)
            log("rocket pod unit ->", door, "hinge (level)", tuple(round(x, 3) for x in hinge))
    pm = bpy.data.meshes.new("halopelican_rocketpod")
    pod_prop.to_mesh(pm)
    for m in mat_map.pop("ROCKETPOD"):
        pm.materials.append(m)
    po = bpy.data.objects.new("halopelican_rocketpod", pm)
    pod_src = OUT_BLEND.with_name(OUT_BLEND.stem + "_rocketpod_src.blend")
    bpy.data.libraries.write(str(pod_src.resolve()), {po}, fake_user=True)
    log("rocket pod prop", len(pm.polygons), "faces ->", pod_src, "tubes", len(pod_tubes))
    pod_refs = {}  # door -> (reference bone riding on the nacelle, its rest position, the door pivot)
    for door, hb, ref_marker, ref_bone, key in (
            ("door_dside_f", "b_engine_l_main", "#fx_thrusters_back", "exhaust", "NFL"),
            ("door_pside_f", "b_engine_r_main", "#fx_thrusters_back.001", "exhaust_2", "NFR")):
        pod_refs[door] = (ref_bone, POSE[key] @ h2g(h_marker_all[ref_marker].translation), h2g(h_bone[hb]))

    def f3(v):
        return "{%.4ff, %.4ff, %.4ff}" % tuple(v)
    hdr = ["// Generated by converter/build_vtol.py (rocket pods) -- do not edit.",
           "// Pelican space (x right, y forward, z up), metres. Hinges are where each unit's hinge sits with its",
           "// front nacelle at rest (door ratio 0, tilted back); the script turns them about the door pivot by the",
           "// nacelle's measured angle (from the reference bone that rides on that nacelle).",
           "#pragma once",
           'constexpr char POD_MODEL[] = "halopelican_rocketpod";',
           "struct PodDoor { const char* door; int slot; const char* refBone; float ref[3]; float pivot[3]; };",
           "constexpr PodDoor POD_DOORS[2] = {"]
    for slot, door in ((0, "door_dside_f"), (1, "door_pside_f")):
        rb, rp, pv = pod_refs[door]
        hdr.append('    {"%s", %d, "%s", %s, %s},' % (door, slot, rb, f3(rp), f3(pv)))
    hdr += ["};", "struct PodUnit { int door; float hinge[3]; };  // door: index into POD_DOORS",
            "constexpr int N_POD_UNITS = %d;" % len(pod_units), "constexpr PodUnit POD_UNITS[N_POD_UNITS] = {"]
    for door, hp in pod_units:
        hdr.append("    {%d, %s}," % (0 if door == "door_dside_f" else 1, f3(hp)))
    hdr += ["};", "// rocket tube mouths, prop space (origin = hinge); the tubes point along +y",
            "constexpr int N_POD_TUBES = %d;" % len(pod_tubes), "constexpr float POD_TUBES[N_POD_TUBES][3] = {"]
    hdr += ["    %s," % f3(t) for t in pod_tubes] + ["};", ""]
    hdr_path = Path(__file__).resolve().parents[1] / "mod" / "src" / "pod_data.h"
    hdr_path.write_text("\n".join(hdr), encoding="utf-8")
    log("wrote", hdr_path)

if sabre_box is not None:
    # keep only Sabre faces enclosed by Pelican hull/canopy glass above, left and right; the rest stuck out
    # through the sloping nose canopy (user screenshot)
    from mathutils.bvhtree import BVHTree
    shell = bmesh.new()
    for k in ("bodyshell", "windscreen"):
        tmp = bpy.data.meshes.new("tmp_shell")
        parts[k].to_mesh(tmp)
        shell.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    tree = BVHTree.FromBMesh(shell)
    keep = []
    for p in sabre_me.polygons:
        c = sum((sabre_me.vertices[i].co for i in p.vertices), Vector()) / len(p.vertices)
        o = c + Vector((0, 0, 0.01))
        keep.append(all(tree.ray_cast(o, d, 6.0)[0] is not None
                        for d in (Vector((0, 0, 1)), Vector((-1, 0, 0)), Vector((1, 0, 0)))))
    if COCKPIT == "h3":
        # whole pieces, not faces: its canopy-frame struts poke through Reach's canopy and a face-by-face cut left
        # thin shards (render check); Reach's hull has its own frame. A piece stays only if nearly all of it is inside.
        key = {i: tuple(round(x, 4) for x in v.co) for i, v in enumerate(sabre_me.vertices)}
        par = {}

        def root(k):
            while par.setdefault(k, k) != k:
                par[k] = par[par[k]]
                k = par[k]
            return k

        for p in sabre_me.polygons:
            ks = [key[i] for i in p.vertices]
            for k in ks[1:]:
                par[root(k)] = root(ks[0])
        isl = [root(key[p.vertices[0]]) for p in sabre_me.polygons]
        tot, ok = collections.Counter(isl), collections.Counter(i for i, k in zip(isl, keep) if k)
        good = {i for i in tot if ok[i] >= 0.9 * tot[i]}
        # the cockpit shell is one big piece (walls, right console and canopy struts joined): cut that one face by
        # face, minus its long needle-thin faces -- what the struts are made of
        big = {i for i in tot if i not in good and tot[i] >= 100 and ok[i] >= 0.7 * tot[i]}

        def needle(p, ratio=12):
            vs = [sabre_me.vertices[j].co for j in p.vertices]
            edges = [(vs[k] - vs[k - 1]).length for k in range(len(vs))]
            longest = max(edges)
            return longest > 0.4 and p.area / max(longest, 1e-6) * 2 < longest / ratio  # altitude < length / ratio

        def pillar(p):  # a long thin face hugging the canopy: Halo 3's own window frame, Reach's is already there
            return needle(p, 8) and all(tree.find_nearest(sabre_me.vertices[j].co)[3] < 0.2 for j in p.vertices)

        # above the pilot's eye and ahead of him is all canopy glass, framed by Reach's own struts
        eye = h2g(h_marker_all["#pelican_d"].translation) + Vector((0, 0, 0.75))

        def canopy(p):
            c = p.center
            return c.z > eye.z - 0.1 and c.y > eye.y - 0.4

        keep = [(i in good or (i in big and k and not needle(p) and not canopy(p))) and not pillar(p)
                for p, i, k in zip(sabre_me.polygons, isl, keep)]
        log("h3 cockpit shell pieces cut face by face", len(big))
        log("h3 cockpit pieces kept", len(good), "of", len(tot))
        for i in tot:
            if i not in good:
                vs = [sabre_me.vertices[j].co for p, ii in zip(sabre_me.polygons, isl) if ii == i for j in p.vertices]
                lo_i = [round(min(v[k] for v in vs), 2) for k in range(3)]
                hi_i = [round(max(v[k] for v in vs), 2) for k in range(3)]
                log("  dropped piece:", tot[i], "faces,", ok[i], "inside, box", lo_i, hi_i)
    add_faces("chassis", sabre_me, keep)
    log(COCKPIT, "cockpit faces kept under the canopy:", sum(keep), "of", len(keep))
    bpy.data.meshes.remove(sabre_me)
    shell.free()

for k, bm in parts.items():
    log("part", k, "faces", len(bm.faces))

tyre_centre = {}
for t, lst in tyre_faces.items():
    pts = [m.vertices[i].co for m, mask in lst for p in m.polygons if mask[p.index] for i in p.vertices]
    tyre_centre[t] = sum(pts, Vector()) / len(pts)
log("tyre centres", {k: tuple(round(x, 2) for x in v) for k, v in tyre_centre.items()})

# ---------------------------------------------------------------------------------------------------------------
# 5. re-skeleton the Avenger to the Pelican
# ---------------------------------------------------------------------------------------------------------------
arm = next(o for o in bpy.data.objects if getattr(o, "sollum_type", "") == "sollumz_fragment")
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones


def move_bone(name, pos, with_children=True, rot_z_deg=None):
    if SKIP_BONES:
        return
    b = eb.get(name)
    if b is None:
        log("missing bone", name)
        return
    delta = Vector(pos) - b.head
    for x in [b] + (list(b.children_recursive) if with_children else []):
        x.head += delta
        x.tail += delta
    if rot_z_deg is not None:
        b.transform(Matrix.Translation(b.head) @ Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
                    @ Matrix.Translation(-b.head), scale=False, roll=True)


def new_bone(name, pos, parent):
    if SKIP_BONES:
        return
    b = eb.get(name) or eb.new(name)
    b.head = Vector(pos)
    b.tail = b.head + Vector((0, 0.05, 0))
    b.parent = eb[parent]


# gear legs at their hinges, wheels at the deployed tyre centres (paired like the Avenger's twin wheels)
for gear, (piv, ax, ang) in gear_axis.items():
    if SKIP_BONES:
        break
    move_bone(gear, piv)
    if NO_REORIENT:
        continue
    b = eb[gear]
    xa = Vector(ax).normalized()
    ya = (Vector((0, 1, 0)) - xa * xa.dot(Vector((0, 1, 0))))
    ya = ya.normalized() if ya.length > 1e-3 else Vector((0, 0, 1)).cross(xa).normalized()
    za = xa.cross(ya)
    m = Matrix((xa, ya, za)).transposed().to_4x4()
    m.translation = piv
    b.matrix = m  # local X = deploy axis, so the retract limit is a pure X rotation
for wheel, tyre, dx in (("wheel_lf", "TIRE_F", -0.12), ("wheel_rf", "TIRE_F", 0.12),
                        ("wheel_lr", "TIRE_RL", 0.12), ("wheel_lm1", "TIRE_RL", -0.12),
                        ("wheel_rr", "TIRE_RR", -0.12), ("wheel_rm1", "TIRE_RR", 0.12)):
    move_bone(wheel, tyre_centre[tyre] + Vector((dx, 0, 0)))
move_bone("gear_door_fl", h2g(h_bone["b_l_gear_hatch"]))
move_bone("gear_door_fr", h2g(h_bone["b_r_gear_hatch"]))

# nacelle doors at the Halo nacelle pivots, world-aligned so they hinge about the lateral axis
for key, (door, hb) in NACELLES.items():
    piv = h2g(h_bone[hb])
    if door in eb:
        move_bone(door, piv)
    else:
        new_bone(door, piv, "chassis")
    if not SKIP_BONES:
        m = Matrix.Identity(4)
        m.translation = piv
        eb[door].matrix = m
new_bone("bonnet", h2g(h_bone["b_hatch_upper"]), "chassis")
# nacelles: the aileron bones at the Halo nacelle pivots, world-aligned so they pitch about the lateral axis.
# The VTOL engine bones (engine_l/r + props) sit inside the nacelles with no geometry.
for ail, side, hb, prop in (("aileron_l", "engine_l", "b_engine_l_main", "prop_1"),
                            ("aileron_r", "engine_r", "b_engine_r_main", "prop_2")):
    piv = h2g(h_bone[hb])
    move_bone(side, piv)
    move_bone(prop, piv + Vector((0, 0, 0.3)))
    move_bone(ail, piv, with_children=False)
    if not NO_REORIENT and not SKIP_BONES:
        m = Matrix.Identity(4)
        m.translation = piv
        eb[ail].matrix = m
for rud, hb, zsign in (("rudder", "b_engine_l_rear", 1.0), ("rudder_2", "b_engine_r_rear", -1.0)):
    piv = h2g(h_bone[hb])
    move_bone(rud, piv, with_children=False)
    if not SKIP_BONES and not NO_REORIENT:
        xa, za = Vector((0, 1, 0)), Vector((zsign, 0, 0))
        m = Matrix((xa, za.cross(xa), za)).transposed().to_4x4()
        m.translation = piv
        eb[rud].matrix = m
move_bone("engine", h2g(h_bone["b_engine_l_main"]))
move_bone("overheat", h2g(h_bone["b_engine_l_main"]))
move_bone("overheat_2", h2g(h_bone["b_engine_r_main"]))

# thruster exhausts: the front pair rides on the nacelles (posed to hover), the rear pair is fixed
new_bone("exhaust", POSE["NFL"] @ h2g(h_marker_all["#fx_thrusters_back"].translation), "door_dside_f")
new_bone("exhaust_2", POSE["NFR"] @ h2g(h_marker_all["#fx_thrusters_back.001"].translation), "door_pside_f")
new_bone("exhaust_3", POSE["NRL"] @ h2g(h_marker_all["#fx_thrusters_back.003"].translation), "door_dside_r")
new_bone("exhaust_4", POSE["NRR"] @ h2g(h_marker_all["#fx_thrusters_back.002"].translation), "door_pside_r")
# down thrusters (hover): HaloPelican.asi attaches particle effects here; Halo left = +Y -> GTA -X
for i, (marker, key, door) in enumerate((("#fx_thrusters_down", "NFL", "door_dside_f"),
                                          ("#fx_thrusters_down.001", "NFR", "door_pside_f"),
                                          ("#fx_thrusters_down.003", "NRL", "door_dside_r"),
                                          ("#fx_thrusters_down.002", "NRR", "door_pside_r")), 1):
    pos = h2g(h_marker_all[marker].translation)
    if (pos.x < 0) != (door in ("door_dside_f", "door_dside_r")):
        log("down thruster side mismatch", marker, door, tuple(round(v, 2) for v in pos))
    new_bone(f"thruster_d{i}", POSE[key] @ pos, door)

# doors, seats, cockpit
move_bone("boot", h2g(h_bone["b_hatch_lower"]))

cockpit = h2g(h_marker_all["#cockpit"].translation)
# entry points hang off the door bones: keep them ~1 m above the landed ground like the Avenger's
# The game drops any entry point that lands inside the vehicle's collision; the Avenger's sit ~1.23 m outboard of
# the door bone and ~0.16 m above it, 1.06 m above ground. Put the doors just ahead of the nacelles, at the
# fuselage's measured half-width there.
DOOR_Y = 12.0
_bp = [v.co for v in parts["bodyshell"].verts if abs(v.co.y - DOOR_Y) < 0.6 and v.co.z < ground + 3.0]
half_w = max(abs(p.x) for p in _bp) if _bp else 1.6
door_z = ground + 0.9
move_bone("door_hatch_l", Vector((-half_w, DOOR_Y, door_z)))   # LAYOUT_HALOPELICAN front entries use these
move_bone("door_hatch_r", Vector((half_w, DOOR_Y, door_z)))
log("doors at y", DOOR_Y, "half width", round(half_w, 2), "z", round(door_z, 2))
move_bone("windscreen", cockpit + Vector((-0.4, 2.5, 0.6)), with_children=False)
move_bone("windscreen_r", cockpit + Vector((0.4, 2.5, 0.6)), with_children=False)
# The pilot animation reaches for the yoke at the steeringwheel bone. Halo's hand markers sit ~0.35 m above the seat,
# which left the hands floating at face height; use the Avenger's own seat->yoke offset instead.
_av_seat, _av_wheel = eb["seat_dside_f"].head.copy(), eb["steeringwheel"].head.copy()
move_bone("steeringwheel", h2g(h_marker_all["#pelican_d"].translation) + Vector((0.0, (_av_wheel - _av_seat).y,
                                                                                  (_av_wheel - _av_seat).z)))
move_bone("seat_dside_f", h2g(h_marker_all["#pelican_d"].translation))
move_bone("seat_pside_f", h2g(h_marker_all["#pelican_p_copilot"].translation))
move_bone("seat_dside_r", h2g(h_marker_all["#pelican_p_l01"].translation), rot_z_deg=-90)
move_bone("interiorlight", h2g(h_marker_all["#spawn_interior"].translation) + Vector((0, 0, 1.4)))
bpy.ops.object.mode_set(mode="OBJECT")


def set_limit(bone, axis, lo, hi):
    pb = arm.pose.bones[bone]
    for c in list(pb.constraints):
        pb.constraints.remove(c)
    lim = pb.constraints.new("LIMIT_ROTATION")
    lim.owner_space = "LOCAL"
    lim.use_limit_x = lim.use_limit_y = lim.use_limit_z = True
    setattr(lim, f"min_{axis}", lo)
    setattr(lim, f"max_{axis}", hi)


# retract = undo the deploy rotation; GTA swings each gear bone to its non-zero limit
for gear, (piv, ax, ang) in gear_axis.items():
    r = math.radians(-ang)
    set_limit(gear, "x", min(r, 0.0), max(r, 0.0))
set_limit("boot", "x", 0.0, 1.5)              # ramp drops down/back about its bottom hinge
set_limit("bonnet", "x", 0.0, 0.8)            # upper hatch swings up/out about its rear hinge (user: -1.3 went
                                               # into the bay; 1.3 went too high and into the tail boom, which
                                               # starts at ~1.0)
for key, (door, hb) in NACELLES.items():
    set_limit(door, "x", 0.0, math.radians(2 * NACELLE_RANGE_DEG))
ref_door = arm.data.bones["door_dside_f"].group_properties
for bn in [d for d, _ in NACELLES.values()] + ["bonnet"]:
    b = arm.data.bones[bn]
    b.sollumz_use_physics = True
    b.bone_properties.flags_enum = arm.data.bones["boot"].bone_properties.flags_enum
    if bn not in ("door_dside_f",):
        for k in ("force_transmission_scale_up", "force_transmission_scale_down", "joint_stiffness",
                  "min_soft_angle_1", "max_soft_angle_1", "damage_health", "weapon_health", "latch_strength"):
            setattr(b.group_properties, k, getattr(ref_door, k))
    b.group_properties.strength = -1.0   # nacelles/hatch never break off
    b.group_properties.latch_strength = 0.0
for bn in ("exhaust", "exhaust_2", "exhaust_3", "exhaust_4", "thruster_d1", "thruster_d2", "thruster_d3", "thruster_d4"):
    if bn in arm.data.bones:
        arm.data.bones[bn].sollumz_use_physics = False
log("bones moved; retract deg", {g: round(-a, 1) for g, (_, _, a) in gear_axis.items()})

# ---------------------------------------------------------------------------------------------------------------
# 6. drawable models: swap geometry into the Avenger objects (all LOD levels)
# ---------------------------------------------------------------------------------------------------------------
drawable = next(o for o in arm.children if getattr(o, "sollum_type", "") == "sollumz_drawable")
keep = set(parts) | {"wheel_lf.child", "boot"}
for o in list(drawable.children):
    if o.name not in keep:
        bpy.data.objects.remove(o, do_unlink=True)


def mesh_from_bm(bm, name, mats, body):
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
    # vehicle vertex colour: R = AO, G = body deformation, B = BURN level (white = charred), A as the template
    rgba = (1.0, 0.7, 0.0, 0.075) if body else (1.0, 0.1, 0.0, 1.0)
    ca = me.color_attributes.new("Color 1", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", list(rgba) * len(me.loops))
    return me


def assign_lods(obj, me):
    for lv in ("very_high", "high", "medium", "low", "very_low"):
        getattr(obj.sz_lods, lv).mesh = None
    for lv in ("very_high", "high", "medium", "low"):
        getattr(obj.sz_lods, lv).mesh = me
    obj.sz_lods.set_highest_lod_active()


tmpl_model = bpy.data.objects["boot"]


def make_model(bone, bm, mats):
    obj = bpy.data.objects.get(bone)
    if obj is None or obj.parent is not drawable:
        obj = tmpl_model.copy()
        obj.data = tmpl_model.data.copy()
        for c in tmpl_model.users_collection:
            c.objects.link(obj)
        obj.parent = drawable
        obj.name = bone
    me = mesh_from_bm(bm, f"{bone}_hi", mats, body=bone not in ("chassis", "windscreen"))
    obj.data = me
    assign_lods(obj, me)
    obj.vertex_groups.clear()
    obj.vertex_groups.new(name=bone).add(list(range(len(me.vertices))), 1.0, "REPLACE")
    log("model", bone, len(me.polygons), "faces")


for bone, bm in parts.items():
    make_model(bone, bm, mat_map.get(bone, []))

# wheel model: the Pelican nose tyre (deployed, axle along X), centred
parts_bak, parts = parts, {}
for m, mask in tyre_faces["TIRE_F"]:
    add_faces("WHEEL", m, mask)
wbm, parts = parts["WHEEL"], parts_bak
bmesh.ops.translate(wbm, verts=wbm.verts, vec=-tyre_centre["TIRE_F"])
wheel = bpy.data.objects["wheel_lf.child"]
wme = mesh_from_bm(wbm, "wheel_lf_hi", mat_map["WHEEL"], body=False)
wheel.data = wme
assign_lods(wheel, wme)

# ---------------------------------------------------------------------------------------------------------------
# 7. collision
# ---------------------------------------------------------------------------------------------------------------
composite = next(o for o in arm.children if getattr(o, "sollum_type", "") == "sollumz_bound_composite")
template_geom = bpy.data.objects["chassis.col"]
template_door = bpy.data.objects["boot.col"]
for o in list(composite.children_recursive):
    if not o.name.startswith(("wheel_", "chassis_dummy")) and o not in (template_geom, template_door):
        bpy.data.objects.remove(o, do_unlink=True)


def hull_from_points(points, name, template, bone, mass):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(8), verts=bm.verts, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    obj = template.copy()
    obj.data = bpy.data.meshes.new(name)
    bm.transform(arm.data.bones[bone].matrix_local.inverted())  # collision meshes live in bone space
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.materials.append(template.data.materials[-1])
    for cns in obj.constraints:
        if cns.type == "COPY_TRANSFORMS":
            cns.subtarget = bone
    obj.name = name
    for coll in composite.users_collection:
        coll.objects.link(obj)
    obj.parent = composite
    obj.child_properties.mass = mass
    log("hull", name, len(obj.data.polygons), "tris, mass", mass)
    return obj


def cube_at(bone, size=0.15):
    c = arm.data.bones[bone].matrix_local.translation
    return [c + Vector((x, y, z)) * size for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


P = np.array([tuple(v.co) for v in parts["bodyshell"].verts])
# Troop bay (measured with rays from the bay centre line): floor z -1.36 (= ramp hinge), ceiling ~1.9, side walls
# ~1.85, from the ramp hinge (y 1.38) to the cockpit bulkhead (~y 9). Solid centre hulls there blocked walking in
# (user: "you can't actually go inside the troop bay"), so those slices become a hollow shell: floor, roof and two
# walls. Behind the hinge (where the lowered ramp lies) the shell has no floor.
BAY_FLOOR, BAY_ROOF, BAY_WALL = -1.36, 1.9, 1.85
BAY_HINGE_Y, BAY_FRONT_Y, BAY_REAR_Y = 1.38, 9.0, -3.0
SHELL = 0.3  # thickness of the floor / roof / wall slabs


def slab(lo_c, hi_c):
    return [Vector((x, y, z)) for x in (lo_c[0], hi_c[0]) for y in (lo_c[1], hi_c[1]) for z in (lo_c[2], hi_c[2])]


def bay_shell(sel, lo, hi, tag, floor):
    """Hollow replacement for one centre slice inside the bay: hull points beyond each surface + a slab on it."""
    pieces = {
        "roof": (sel[sel[:, 2] > BAY_ROOF], slab((-BAY_WALL, lo, BAY_ROOF), (BAY_WALL, hi, BAY_ROOF + SHELL))),
        "wl": (sel[sel[:, 0] < -BAY_WALL], slab((-BAY_WALL - SHELL, lo, BAY_FLOOR), (-BAY_WALL, hi, BAY_ROOF))),
        "wr": (sel[sel[:, 0] > BAY_WALL], slab((BAY_WALL, lo, BAY_FLOOR), (BAY_WALL + SHELL, hi, BAY_ROOF))),
    }
    if floor:
        pieces["floor"] = (sel[sel[:, 2] < BAY_FLOOR], slab((-BAY_WALL, lo, BAY_FLOOR - SHELL), (BAY_WALL, hi, BAY_FLOOR)))
    for part, (pts, sl) in pieces.items():
        hull_from_points([Vector(p) for p in pts] + sl, f"chassis.col.{tag}{part}", template_geom, "chassis", 150.0)


# 2 m slices so the convex hulls hug the hull (coarse hulls swallowed the entry points); the bay ends are slice edges
edges = np.arange(np.floor(P[:, 1].min()), P[:, 1].max() + 2.0, 2.0)
edges = np.unique(np.concatenate([edges[(np.abs(edges - BAY_HINGE_Y) > 0.3) & (np.abs(edges - BAY_FRONT_Y) > 0.3)],
                                  [BAY_HINGE_Y, BAY_FRONT_Y]]))
for j, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
    for tag, mask in (("c", np.abs(P[:, 0]) < 2.6), ("l", P[:, 0] <= -2.6), ("r", P[:, 0] >= 2.6)):
        sel = P[mask & (P[:, 1] >= lo) & (P[:, 1] < hi)]
        mid = (lo + hi) / 2
        if tag == "c" and BAY_REAR_Y <= mid < BAY_FRONT_Y:
            bay_shell(sel, lo, hi, f"{tag}{j:02d}", floor=mid >= BAY_HINGE_Y)
        elif len(sel) >= 8:
            hull_from_points([Vector(p) for p in sel], f"chassis.col.{tag}{j:02d}", template_geom, "chassis", 600.0)
for bone, mass in (("door_dside_f", 2500.0), ("door_pside_f", 2500.0), ("door_dside_r", 1200.0),
                   ("door_pside_r", 1200.0), ("gear_f", 200.0), ("gear_rl", 300.0), ("gear_rr", 300.0),
                   ("boot", 400.0), ("bonnet", 300.0)):
    if bone in parts and len(parts[bone].verts) >= 4:
        hull_from_points([v.co.copy() for v in parts[bone].verts], f"{bone}.col", template_door, bone, mass)
for bone in ("prop_1", "prop_2", "wing_l", "wing_r", "engine_l", "engine_r", "door_hatch_l", "door_hatch_r"):
    hull_from_points(cube_at(bone), f"{bone}.col", template_door, bone, 50.0)
bpy.data.objects.remove(template_geom, do_unlink=True)
bpy.data.objects.remove(template_door, do_unlink=True)

# every physics bone must own a collision; switch physics off on the template bones we left empty
linked = {cns.subtarget for o in composite.children_recursive for cns in o.constraints if cns.type == "COPY_TRANSFORMS"}
off = [b.name for b in arm.data.bones if b.sollumz_use_physics and b.name not in linked]
for bn in off:
    arm.data.bones[bn].sollumz_use_physics = False
log("physics off (no collision):", off)

# wheel discs to the Pelican tyre size
wdx = max(v.co.x for v in wbm.verts) - min(v.co.x for v in wbm.verts)
radius = max(r_f, 0.2)
for o in composite.children_recursive:
    if o.name.startswith("wheel_") and o.type == "MESH":
        vs = o.data.vertices
        old_r = max(max(abs(v.co.y), abs(v.co.z)) for v in vs)
        old_w = (max(v.co.x for v in vs) - min(v.co.x for v in vs)) or 1.0
        for v in vs:
            v.co = Vector((v.co.x * (wdx / 2) / old_w, v.co.y * radius / old_r, v.co.z * radius / old_r))
log("wheel disc radius", round(radius, 3))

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
txd = bpy.context.scene.sz_txds.new_texture_dictionary()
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
