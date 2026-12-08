# MODLOG: Halo Reach Pelican -> GTA V Enhanced

## 2026-10-08: plan
- Goal: flyable add-on aircraft "halopelican" in GTA V Enhanced story mode, modelled on the Halo: Reach Pelican.
- Route: mashup-mods Pattern 1 (port the content). Halo is a read-only data source; GTA gets a normal add-on dlcpack.
  Passthrough rejected: MCC has EasyAntiCheat and we only need the look + a Pelican-ish flight feel.
- Guest: Halo MCC (Steam 976730, build_tag 2025.08.16.178512.1) at G:\...\Halo The Master Chief Collection,
  `haloreach\maps\*.map`. Read offline with Reclaimer; MCC is never launched or hooked.
- Host: GTA V Enhanced (Steam 3240220, buildid 25261616, GTA5_Enhanced.exe 1.0.1158.16) at
  I:\SteamLibrary\steamapps\common\Grand Theft Auto V Enhanced. Story mode, `-nobattleye`, never online.
  Already present (added by the user today): dinput8 ASI loader, ScriptHookV (dated 2026-07-14, supports 1158.13),
  Menyoo, OpenRPF.asi, OpenIV.asi (0 bytes).
- NOTE: G:\...\Grand Theft Auto V Enhanced is leftover mod files with no game data (Steam moved the game to I:).
- Install footprint: only `mods\update\x64\dlcpacks\halopelican\dlc.rpf` + one line in the mods copy of dlclist.xml.
- Pipeline: Reclaimer (Reach `mode`/`coll` of the Pelican) -> Blender + Sollumz (Gen9 YFT/YTD, collision,
  doors/hatch bones) -> vehicles.meta/handling.meta/carcols/carvariations (VTOL, based on Avenger-class) -> dlc.rpf.
- Assets stay private: converter runs on the user's own install; nothing Halo-derived is published.
- Oracles: (1) converter round-trip: re-import exported YFT in Sollumz, check bounds/material count <=128;
  (2) in game: spawn via Menyoo/ScriptHookV, screenshot, fly test (hover, forward flight, landing).

## 2026-10-08: Halo extraction done
- Tags: m45.map has the full Pelican (`mode` pelican / pelican_interior / pelican_chin_gun, `coll`, `jmad`, `hlmt`).
  m10 only has some shaders.
- converter/export_mode.py (Reclaimer 2.1.1644 via pythonnet) -> build/halo/*.rmf + DDS under tag paths.
- Gotchas: ContentFactory lives in Reclaimer.Blam.Common; ParameterExpression must be imported from
  System.Linq.Expressions; DynamicInvoke needs System.Int32(0), not a Python int.
- ToDds(0) writes only mip 0 but keeps the mip count; normal maps get an 'XBOX' FourCC and the payload is BC5 SNORM.
  converter/convert_textures.py fixes both -> 60/61 PNGs (default_vector placeholder fails, unused).
- RMF importer in Blender 5.2.2 (portable) works headless via SceneBuilder; BITMAP_ROOT must be absolute.
- Colour-change slots default to red/green/blue; set to olive drab for the hull.
- Scale check: hull bounds 31.3 x 25.6 x 10.7 m vs Halopedia 30.5 m length / 23.9 m wingspan -> RMF is in metres.
- Evidence: evidence/01_raw_import.png

## 2026-10-08: GTA build + install
- Template: the user's own cargobob.yft (patchday4ng, Gen9 v171) via CodeWalker.Core (netfx pythonnet, keys from the
  I: install) -> Sollumz 2.9.0 + szio 1.3.0.dev9 + PyMateria 0.2.0 (user accepted the Cfx licence) in Blender 5.2.2.
- converter/build_vehicle.py: Halo parts -> Cargobob bones (bodyshell / chassis=interior / door_dside_r=lower ramp /
  new bone boot=upper hatch / windscreen=glass), seats moved to Pelican markers (benches rotated +-90 to face in),
  convex-hull collision (fuselage x3, wings, tail pods, ramp, hatch, tiny rotor boxes), textures baked (olive tint)
  -> BC3 DDS -> halopelican.ytd.
- Halo bind pose has all landing gear STOWED (rear tyres at z~6 m in the tail boom), so v1 is a skid-style heli
  (no wheels, belly collision). Follow-up: deploy gear from the jmad and add wheels.
- Gotchas: Sollumz names UVs "UVMap 0/1/2" and colours "Color 1/2"; Sollumz packs only DDS into YTDs; Blender
  read_factory_settings disables add-ons; library-loaded objects lose their collections (use the parent chain).
- This CodeWalker build (Mar 2025) cannot parse any current Gen9 .yft (the game's own Cargobob fails too) ->
  only used for RPF IO. verify_rpf.py: dlc.rpf 8/8 entries byte-identical to sources.
- Installed via converter/install.py (manifest at mods/halopelican_install.json; --remove undoes it):
  mods/update/x64/dlcpacks/halopelican/dlc.rpf, mods/update/update.rpf (copy, switched to OPEN encryption because
  CodeWalker had no NG encrypt tables), dlclist.xml + dlcpacks:/halopelican/. Original update.rpf untouched.
- Not yet verified in game.

## 2026-10-08: first in-game run (user drove, agent screenshotted)
- WORKS on GTA5_Enhanced 1.0.1158.16: ScriptHookV + Menyoo load, dlcpacks:/halopelican/ loads, Menyoo spawns
  `halopelican`, the Gen9 yft/ytd render. Evidence: evidence/03_ingame_spawn.png, 03_ingame_crop.png.
- Bug 1: troop-bay interior hung ~below the belly. Cause: pelican_interior is a separate Halo object whose
  #attach_interior (= its origin) attaches at the Pelican's #spawn_interior (6.79, 0, 1.62). Fixed in build_vehicle.py.
- Bug 2: hull near-black on the shadow side; straight Halo bake (diffuse^1.95 * olive) too dark for GTA -> HULL_GAIN 2.0.
- Tooling: chocolatey ffmpeg 7.1.1 has no gfxcapture although `um win setup` reported "gfxcapture ok"; used BtbN
  master build (sha256 checked) via UM_FFMPEG_WIN.
- Rebuilt + repacked (verify 8/8) + reinstalled while GTA was running: needs a game restart to pick it up.

## 2026-10-08: second in-game run
- Interior fix confirmed (nothing under the belly). evidence/04_ingame_fixed*.png
- Hull still black in full sun. 10x boost of the capture shows only environment reflection, i.e. diffuse ~0.
  Root cause found offline: our .ytd was malformed for Gen9 -> szio/Sollumz could not even re-import it:
  (a) mips generated down to 1x1 (Gen9 BC textures stop at 4x4), (b) two 1x1 Halo placeholder maps (BC needs >=4x4).
  Fix: texconv -m (log2(min(w,h)) - 1), pad tiny maps to 4x4. Oracle added: szio try_load_asset on the .ytd must load
  (62 textures) and yft+ytd import must resolve every hull sampler.
- Reinstalled; needs a game restart.

## 2026-10-08: third run -> burnt hull
- With the fixed .ytd the hull was still ~7/255 in sun (evidence/05_ingame_textured*.png).
- Root cause: vehicle vertex colour Color 1 channels are R=AO, G=body deformation, B=BURN LEVEL (Sollumz vehicle
  shader docs). I had painted all vertices white -> the whole hull rendered fully burnt. The interior's bright
  textures hid it. Fix: per-part values copied from the Cargobob (body (1,0.7,0,0.075), interior/glass (1,0.1,0,1)),
  single colour set like the template. Reinstalled; needs a restart.

## 2026-10-08: fourth run -> still dark; real cause = albedo
- Vertex-colour fix made no visible change (evidence/06_ingame_vcol*.png). A 12x boost shows our hull texture
  correctly mapped (panel lines) plus GTA's dirt layer: shader/texture/UVs all work.
- Real cause: the Halo-faithful bake (diffuse^1.95 * primary) is ~2.6% linear albedo; Reach compensates with its own
  lighting, GTA doesn't. Now normalised to HULL_ALBEDO 0.13 linear (mean sRGB ~0.39). The burn-channel fix stays
  (it is still correct per the docs and the template).
- Lesson: check albedo ranges against the host's own assets before blaming the pipeline.
- CONFIRMED in game (evidence/07_ingame_albedo*.png): hull now renders textured olive with panel detail in daylight.
  Reads a little yellow/lime under GTA sun -> optional tone tweak (desaturate the tint, ~0.10 albedo).

## 2026-10-08: "nothing works" -> diagnostic harness
- User: Menyoo spawned them inside the Pelican, no controls did anything (sessions 1-4); session 5 froze right after
  spawn (ScriptHookV.log: exception in Menyoo.asi at GTA5_Enhanced.exe+0x13A5EA, 20:43:14; spawned into a hillside
  tree + power line). Albedo fix confirmed visually in that session (07_ingame_albedo).
- Built diag/ HaloPelicanDiag.asi (ScriptHookV SDK 1.0.617.1a, MSVC 2022 BuildTools): F9 spawn halopelican on flat
  ground + pilot seat + engine on, F10 same for vanilla cargobob (baseline), F11 ramp+boot toggle, F12 delete;
  1 Hz state log (driveable, engine/heli/rotor health, speed, AGL, door ratios, throttle input) to
  <GTA>\HaloPelicanDiag.log. Installed and added to the uninstall manifest.

## 2026-10-08: diag run -> pinned in the ground
- HaloPelicanDiag.log: cargobob baseline flies. halopelican: driveable=1, engine_on=1, all healths 1000, player is
  driver, throttle input 1.00, speed 0.0 throughout; rests with origin 1.3-1.4 m AGL although the belly is 2.69 m
  below the origin (cargobob 1.1 m) -> body ~1.3 m into the terrain, physics pinned. Ramp opened (0.67) but stuck
  at 0.12 on shut; boot never moved (no LIMIT_ROTATION on the new bone).
- Fix: keep the template's three wheels (bones/discs/model), moved to 0.2 m under the belly (nose y=10.56, rear
  x=+-1.6 y=-3.5, contact z=-2.90). Boot gets LIMIT_ROTATION local X -1.3..0.

## 2026-10-08: heli works -> rebuilt as an Avenger-based VTOL
- Wheel fix confirmed in game: the heli Pelican flies (user). User wants: engine nacelles, landing gear, thruster FX.
  None exist on a GTA heli, so the template changed to the user's own Avenger (mpchristmas2017):
  engine_l/r (VTOL tilt), gear_f/gear_rl/gear_rr (retract via LIMIT_ROTATION), boot (ramp), VFXVEHICLEINFO_PLANE_AVENGER.
- converter/build_vtol.py (copy of build_vehicle.py sections 1-3; consolidate later):
  * Reclaimer has no Reach animation decoding -> deployed gear solved geometrically: nose leg -110.1 deg (tyre under
    hinge), rear legs +61.4 deg so all tyres sit on one plane (z -3.53, belly clearance ~1.2 m). Retract limits = undo.
  * Nacelles pre-rotated +90 deg about X (GTA VTOL bind pose = hover; Halo bind = forward flight).
  * Ramp -> boot (limit X 0..1.5), upper hatch -> door_hatch_l (limit X -1.3..0), nose gear hatches -> gear_door_fl/fr,
    exhaust..exhaust_4 bones at the four #fx_thrusters_back markers (front pair parented to the nacelles).
  * Seats: Avenger layout = 3 (pilot, co-pilot, one bay seat). Troop benches need a custom layout (follow-up).
  * Rear nacelles stay fixed (GTA's VTOL rig moves two engine bones).
- metas: Avenger entry/handling (two CFlyingHandlingData, weapons removed, CoM offset 0, audio avenger).
  Heli-version metas kept in dlcpack_heli/.
- Diag v2: F10 = avenger baseline, logs gear_state + nozzle + doors 0-7; log opened _SH_DENYNO (readable live).

## 2026-10-08: VTOL v2 after user feedback
- User: nacelles don't tilt 90 deg; each has a down thruster (hover) and a rear thruster (cruise) and the nacelles
  pivot for pitch/yaw/roll like ailerons. Gear far too tall and too narrow. Couldn't get in.
- Nacelles now level (no pre-rotation) on aileron_l/r (world-aligned, pivot at the Halo nacelle mounts) -> they
  deflect with roll input. VTOL engine_l/r + props are empty bones inside the nacelles. Front rear-facing exhausts
  parented to the ailerons.
- Gear: solve swing (X) then splay (Y) per leg to targets: landed ground Halo z -0.35 (belly ~0.65 m), rear track
  |x| 2.8 m. Results: nose -54 deg; rear swing 52 / splay +-29 -> one rotation each (rear 59 deg); gear bones
  aligned so local X = that axis, retract limit = -angle. Still a guess (no Reach animation decoding available).
- Entry: door_dside_f/pside_f moved to ground + 1 m beside the cockpit (were ~3.5 m up).

## 2026-10-08: entry diagnosed, gear matched to the user's Halo 3 reference
- Diag v3 (F8): vanilla avenger -> entry points 1.06 m above ground ~1.23 m outboard of the door bones, seats free,
  TASK_ENTER_VEHICLE succeeds. halopelican -> GET_ENTRY_POINT_POSITION (0,0,0) for every door, every seat "not free".
  Cause (most likely): entry points land inside our coarse convex hulls (one hull spanned y 4..16) and get dropped.
  Fix: 40 collision hulls in 2 m slices (centre/left/right); cockpit doors at y 12 (ahead of the nacelles) at the
  measured fuselage half-width (2.86 m), z = ground + 0.9.
- Gear vs user's Halo 3 rear-view screenshot (build/ref_img/user_h3_ref.jpg): rear legs splay down/out from the bay
  sides to |x| ~4.8 m, belly ~0.8 m. Solver: GROUND_HALO_Z -0.5, REAR_TRACK 4.8, splay range +-90 ->
  rear swing 59 / splay 58 (one 80.9 deg rotation), nose -63. evidence/11_vtol_rear.png.

## 2026-10-08: zero seats -> in-game bisect
- Latest log: halopelican (all VTOL builds) model_max_passengers=0 / max_passengers=-1, i.e. no seats exist at all
  (avenger 3, heli Pelican 10). Exported skeleton has every seat/door bone with the Avenger's tags, no duplicate
  tags; vehicles.meta item matches the Avenger's apart from names/audio/LODs/flags. Cause not findable offline.
- Bisect shipped in the same pack (diag F7 cycles them, logs seats + entry points):
  hpel_a = untouched Avenger through our Sollumz pipeline (txd avenger); hpel_b = Pelican, Avenger skeleton untouched
  (VTOL_SKIP_BONES); hpel_c = Pelican, bones moved but never re-oriented (VTOL_NO_REORIENT); halopelican = full.
- Gear: user says feet rotated inward -> foot+tyre counter-rotated by -splay about the foot joint (stay upright).
- The bisect pack (34.9 MB, 4 models incl. hpel_a with txdName avenger) crashed GTA to desktop mid-load; no Windows
  event logged. Rolled back to the single-model pack (halopelican only, with the foot fix), verified 8/8, installed.
  Suspect: hpel_a (raw Sollumz round-trip of the Avenger, textures from another DLC's txd).

## 2026-10-08: gear = fore-aft flip; safer bisect
- Rear legs stow folded up along the bay sides; a pure ~172 deg rotation about the fore-aft axis through the hinge lands
  the tyre at |x| 4.8, z ground (no swing). Rear view now matches the user's Halo 3 screenshot (evidence/13_*).
  Foot counter-rotation removed. Gear retract limit = 172 deg about the aligned bone X.
- Bisect v2 (lighter, no cross-DLC txd): hpel_b (skeleton untouched) + hpel_c (no re-orient), txdName halopelican
  (shared ytd), diag F7 cycles hpel_b, hpel_c, halopelican, avenger. Pack 18.8 MB, verify 12/12.

## 2026-10-08: seat root cause found; gear = swing + yaw
- Bisect: hpel_b (Avenger skeleton untouched) and hpel_c also have 0 seats; vanilla avenger 3 -> not the skeleton.
  Root cause (strong hypothesis): our setup2.xml <order value="1"> loads the pack before mpchristmas2017 (order 29),
  so LAYOUT_PLANE_AVENGER doesn't exist yet when our vehicles.meta resolves layouts -> no seats/entry points.
  (Cargobob's layout is base-game, which is why the heli version had seats.) Order -> 100 (newest pack is 57).
- Gear: 172 deg fore-aft flip put the legs upside down (user). Now swing about X then yaw about Z (feet stay upright):
  rear swing 57 / yaw -+33 -> tyres |x| 4.79, ground; one 65.2 deg rotation. evidence/14_*.
- Bisect variants removed from the pack.

## 2026-10-08: CAN ENTER (load-order fix confirmed). Flies, front nacelles work. Rear nacelles + forward flight next
- User: can get in now (setup2 order 100 fixed seats). Flies like a heli; can't get into forward flight. Front
  nacelles on the ailerons "working really well"; wants the rear ones too.
- Log: nozzle stayed 1.00 (hover) all session, max 23.5 m/s -> the VTOL toggle never happened.
  Diag F5 now forces SET_VEHICLE_FLIGHT_NOZZLE_POSITION 1<->0 to separate "key not pressed" from "mode blocked".
- Rear nacelles (b_engine_*_rear) -> rudder / rudder_2, bones re-oriented so local Z (rudder hinge) is lateral,
  mirrored -> differential tilt with yaw input. exhaust_3/4 reparented to them. Avenger control-surface bones are
  world-aligned (aileron hinge X, rudder hinge Z).
- E / controller VTOL toggle tried many times by the user: no effect (nozzle stayed 1.00).

## 2026-10-08: F5 works, E doesn't -> custom layout + companion script
- User: E and the controller VTOL bind do nothing (story mode ignores the toggle); diag F5
  (SET_VEHICLE_FLIGHT_NOZZLE_POSITION) does switch to forward flight. Wants all 4 nacelles mixing pitch/yaw/roll.
- Script-addressable door slots are 0-5 only (F11 log: 0,1,5 moved; slot 6 never moved -> door_hatch_l is not
  addressable). User chose the custom layout:
  * dlcpack/common/data/vehiclelayouts.meta: LAYOUT_HALOPELICAN = Avenger layout with the 4 front entry points on
    door_hatch_l/r (handles cleared); registered as VEHICLE_LAYOUTS_FILE in content.xml.
  * Slots: 0/1/2/3 = FL/FR/RL/RR nacelles (door_dside_f, door_pside_f, new door_dside_r, door_pside_r),
    4 = upper hatch (new bone bonnet), 5 = ramp (boot). Nacelles baked -25 deg, limit X 0..50 deg (0.5 = level),
    strength -1 (never detach). Exhausts parented to the nacelle doors.
  * mod/ HaloPelican.asi (shipped with the add-on, installed + in the uninstall manifest): mixes controls 110 pitch,
    107 roll, 90-89 yaw into the four nacelles (pitch all, roll L/R, yaw diagonal) via SET_VEHICLE_DOOR_CONTROL,
    unpiloted Pelicans level; INPUT_CONTEXT (E / D-pad right) toggles the nozzle; K ramp, L upper hatch.
- User: all good so far; in forward flight the pitch tilt felt inverted -> pitch sign = 2*nozzle-1 (blends hover +1 to forward -1).

## 2026-10-09: entry + canopy
- User: flight feels good; ramp works; troop seating not needed (single player). Normal entry fails: the player runs to
  the right side and circles (entering via F6 works). Cockpit looked empty.
- Entry: GTA computes the entry point from the seat plus the entry clip offset; Avenger clips drop ~1.2 m below the
  seat, and the Pelican's pilot seat is ~3.2 m up -> target ~2 m in the air, unreachable -> circling.
  HaloPelican.asi now handles F/Y within 16 m of a Pelican: suppresses INPUT_ENTER, puts the player in the pilot seat
  (or next free seat).
- Canopy: Halo's glass_opaque was a solid vehicle_mesh shell and every baked diffuse had alpha 1, so all canopy glass
  rendered as a dark opaque shell. Both glass materials -> vehicle_vehglass with a 4x4 smoked tint at alpha 0.3; all
  glass faces on the windscreen bone. The Halo interior (frame, dash, monitors) is present behind it.
  (Blender can't preview GTA vehglass; verify in game.)
- In-game cockpit screenshot (build/ref_img/cockpit_user.jpg): canopy glass now transparent (confirmed). Hands float at
  face height: the steeringwheel bone sat at Halo's hand markers (~0.35 m above the seat); Avenger yoke is 0.40 m
  forward / 0.32 m below its seat -> steeringwheel = Pelican seat + that offset.

## 2026-10-09: cockpit + nacelle ini
- User cockpit screenshot after the yoke fix: hands low, dash visible, but sparse. Every Reach map uses the same
  pelican_interior; the only other cockpit is the Sabre's (m45 objects\vehicles\human\sabre\attachments\cockpit,
  tandem 2-seat, 11,100 faces). User agreed to use it.
- build_vtol.py takes an optional 4th arg (sabre_cockpit.blend): front leather cushion centroid (0.83, 0, -0.4)
  -> Pelican #pelican_d; Pelican interior faces inside the Sabre footprint dropped. evidence/18_*.
- HaloPelican.asi: per-mode nacelle mixing from HaloPelican.ini ([Hover]/[Forward] Pitch/Roll/Yaw), re-read on save,
  blended by nozzle. Defaults hover pitch -1 (user: VTOL pitch inverted), forward pitch -1. ini in the manifest.
- Sabre texture cockpit_screen_pic was 248x372 -> malformed mip chain in the .ytd (szio refused it). save_png now scales non-power-of-two images to the nearest power of two; ytd loads (92 textures); reinstalled. Lesson: always run the ytd load check BEFORE install (it is now the gate).
- User album (build/ref_img/album_1..3): hologram an opaque blue slab, Sabre panel near-black, canopy struts cut into
  slivers by the dash removal, Sabre parts visible through/at the canopy front. Fixes: hologram materials
  (cockpit_screen_*) -> vehicle_decal with alpha = brightness*1.6; sabre screens -> vehicle_dash_emissive_opaque;
  Sabre interior albedo lifted to >= 0.08 linear; old dash removal limited to cushion+0.45 m; Sabre faces kept only
  when hull/glass is found above, left and right (11053/11100). Install is now gated on the ytd load check.
- User album 2 (build/ref_img/album2_*): cockpit panel/screens good, canopy front clean, frame intact. User asked to remove the hologram entirely -> cockpit_screen_* faces dropped.

## 2026-10-09: first-person clearance, name, thrusters
- User album 3: straight-ahead view good; looking left/right buried in the old Pelican pilot seat back / consoles
  (0.19 m and 0.34 m from the head). inside_sabre now also drops old interior faces around the head (behind
  pilot_y + 0.3, below cushion + 1.25) -> nothing within 0.45 m of the head.
- Name: dlc.rpf/x64/data/lang/americandlc.rpf/global.gxt2 (CodeWalker Gxt2File): HALOPEL -> "Pelican", UNSC -> "UNSC".
  CodeWalker JenkHash matches the game's GET_HASH_KEY.
- Thrusters: bones thruster_d1..4 at the #fx_thrusters_down markers (on the nacelle doors). HaloPelican.asi starts
  looped ptfx on exhaust..exhaust_4 + thruster_d1..4, picks the first working candidate (core/veh_exhaust_afterburner,
  veh_impexp_rocket/veh_rocket_boost, core/veh_exhaust_spacecraft, core/ent_sht_flame) and logs it; rear set fades in
  with forward flight, down set with hover, both with throttle; [Thrusters] in HaloPelican.ini (live).

## 2026-10-09 album 4 (build/ref_img/album4_*): left-look shards, invisible thrusters, ".planes" name
- Cockpit left view: jagged light-grey shards = remains of the old Pelican cockpit wall shell (material pelican_interior,
  one 824-face piece) sliced by the head-zone box. build_vtol.interior_keep_mask now (a) cuts wall faces within 1.3 m of
  the eye and behind the windscreen line (y < eye.y+0.25), (b) drops small pieces (<2.5 m) that reach into the Sabre zone
  whole, (c) drops leftovers <1.2 m within 1 m of the eye. Checked with build/probe_cut.py renders using back-face
  culling (as in game): left/right clean, struts + dash ahead unchanged.
- Thrusters: log said core/veh_exhaust_afterburner OK but nothing visible in the album (the white "discs" in album4_4 are
  the observatory dishes). HaloPelican.asi: Scale default 2.5, evolutions boost/throttle/speed/strength/charge = level,
  more candidates (ent_sht_flame, exp_grd_flare), J cycles + subtitle + saves Effect= to the ini.
- Name: HUD shows ".planes" (was NULL before the gxt2). Our gxt2 matches vanilla layout (probe_lang.py /
  probe_gxt_bytes.py). The ASI now logs DOES_TEXT_LABEL_EXIST / GET_LABEL_TEXT for the display name, HALOPEL, UNSC on entry.

## 2026-10-09 album 5 (build/ref_img/album5_*)
- Thrusters visible (afterburner at Scale 2.5 + evolutions): down plumes in hover, rear plumes in forward flight, but
  purple. Tint changed to R 0.15 G 0.55 B 1.0 (code default + installed ini).
- Name: log showed DOES_TEXT_LABEL_EXIST(HALOPEL)=0 -> the gxt2 was never loaded. Vanilla packs declare text with
  common/data/dlctext.meta (CExtraTextMetaFile, fileType TEXTFILE_METAFILE, persistent, in filesToEnable). Added
  (hasAdditionalText false). ".planes" is just the HUD fallback when the label is missing.
- No "(J)" log lines in that session.
- album 6: afterburner too big at full throttle -> Scale 2.0, new [Thrusters] Power=0.5 scales the throttle evolutions, scale only grows 30%*Power with throttle. Still purple despite the tint change (tint may not apply to this effect). Name confirmed: label HALOPEL exists=1 text="Pelican".
- album 7: hover plumes leaned toward the nose and straight down sideways. DownRot 90->70 (X), new DownSplay=15 (Y +left d1/d3, -right d2/d4). Signs unverified; both live in the ini.
- Ini rotation edits had no visible effect though reloads were logged: a restarted looped effect on the same bone likely comes back as the old instance. Now SET_PARTICLE_FX_LOOPED_OFFSETS re-applies rotation every frame; reloads log all thruster values and show them on screen.
- album 9 (DownRot 0, splay 80): hover plumes pointed straight back -> rotation DOES apply (X tilts from -Y back to down). Splay on Y only spun the plume about its axis; moved to Z (left -, right +). Restored user's DownRot 60 / DownSplay 25.
- album 10: user happy with hover (DownRot 50, DownSplay 35, Scale 1.5) -> made defaults. Forward plumes pointed ~25-30 deg down (exhaust bones ride the nacelles' rest tilt): RearRot default -25 0 0 (negative X lifts toward horizontal). Installed.
- User: forward-flight thrusters looking good with the RearRot tilt.

## 2026-10-09 sounds (user: current Avenger audio "doesn't match what I know from Halo"; chose real Halo sounds)
- MCC Reach audio lives in FMOD banks: haloreach/fmod/pc/sfx.fsb (FSB5, Vorbis, 16162 subsongs, name table).
  Pelican entries by name: pelican_engine1r, pelican_engine_lod, pelican_hover1r..3r, pel_bank1r..3r,
  pelican_hatch_open/close, pelican1/2_crash, pelican2_start. Decoded with vgmstream r2117 (tools/dl, 2026-05-19).
- converter/convert_sounds.py -> build/gta/sound/*.wav (48 kHz mono): loops get tail->head cross-fades (0.25 s), Halo's
  random loop variations chained into one loop. Seam steps checked < median sample step.
- mod/src/audio.cpp: XAudio2 (created on its own MTA thread), mono loops steered per frame via output matrix
  (equal-power pan) + frequency ratio; one-shots get their own voice, reaped when done. Silent standalone test
  (build/audiotest) passed: init, 8 files loaded, cleanup.
- halopelican.cpp driveSound: audible Pelican = yours else nearest with engine on (<500 m). Engine (near) / engine_far
  cross-fade 50-160 m, hover loop x nozzle, bank loop from roll-rate + speed, pitch from spool/throttle, attenuation
  1/(1+(d/25)^1.5), pan from GET_FINAL_RENDERED-style cam coords/rot, Interior factor in first-person, muted on
  pause/fade/unfocused. Start one-shot on engine on, crash on death, hatch open/close on K/L.
  GTA's engine sound swapped via FORCE_USE_AUDIO_GAME_OBJECT (0x4F0C413926060B38) = [Sound] GtaAudio (default blimp,
  untested on aircraft). install.py copies sounds to <gta>/HaloPelican/sounds (in the manifest).
- album 11: upper hatch (bonnet) opened into the bay. Limit X -1.3..0 -> 0..1.3; checked: +1.3 moves the hatch centroid
  (y .75, z .86) -> (y -.1, z 2.78) = up/out, -1.3 -> z -.48 = into the bay (the bug).
- Troop bay not walkable: centre 2 m collision hulls were solid. Bay measured with rays: floor -1.36 (= ramp hinge),
  roof ~1.9, walls +-1.85, y 1.38..9. Those slices are now a hollow shell (floor/roof/wall slabs + hull points beyond
  each), behind the hinge roof+walls only. Collision-only rays from the bay centre line: open, surfaces at the
  measured places. chassis_dummy.col (full-extents box) has no ped-blocking evidence (user walks up to the hull).
  Installed.
- album 12: hatch window (8 glass faces skinned to b_hatch_upper) was on the fixed windscreen -> glass now routed by bone (hatch glass -> bonnet, ramp glass -> boot). Hatch open limit 1.3 -> 0.8 rad (46 deg); tail boom contact starts ~1.0. Renders: clean doorway when open. User confirmed the troop bay is walkable.
- album 13: hatch still too high at 46 deg (renders: never pokes out of the hull at any angle up to 46; from behind a lip shows at <=17 deg). Hatch now driven by the script: [Hatch] Open (fraction of the 0.8 rad limit, default 0.5 = 23 deg), eased with SET_VEHICLE_DOOR_CONTROL, shut at 0.
- User: hatch position good at Open=0.5 (23 deg) -> kept as the default. Log shows the audio system running (XAudio2 ready, GtaAudio=blimp applied); no sound feedback yet.
- User: engine start "sounds like a car crashing": pelican2_start is a cutscene clip (sits with the crash sounds, loud for all 11 s). Start one-shot off by default (Start=0, set live in the installed ini); the engine loop spool-up carries the start.
- K now opens/closes ramp + upper hatch together (either open -> both close); L still toggles the hatch alone. Installed with the Start=0 default.

## 2026-10-09 cargo (user: "make the magnet operational to pick up vehicles and drop them off")
- GTA's cargobob magnet natives are heli-only; done as attachment in HaloPelican.asi (no SHVDN needed).
- Hook: Halo #cargo marker (hx 3.77 -> GTA y 3.77, it sits at bay-ceiling height) -> belly underside measured with
  rays at y 3.77: z -2.26 -> hook (0, 3.77, -2.35). Parked clearance to ground ~1.2 m, so grabs happen in a hover.
- U (piloting): nearest vehicle (not plane/heli/Pelican, <4.5 x 14 x 5 m) whose roof is within Depth 8 m below and
  Range 4.5 m around the hook; help text + DRAW_MARKER cone over it. Grab = mission entity, pulled up over 1.2 s
  (smoothstep, re-attached every frame), turned to face fwd/back (nearest), roof 5 cm under the hook, no collision
  with the Pelican. U again: DETACH + Pelican velocity, no-collision for 2.5 s, then no longer needed.
  [Cargo] Enabled/Y/Z/Range/Depth live in the ini. Untested in game.
- Cargo position (user: wrong; reference = Halo 1 render, Warthog hangs under the tail boom just behind the ramp):
  tail underside measured flat at z 2.52 for y -3..-7.5 -> hook (0, -5.2, 2.45), Depth 10. Set live in the ini and
  as code defaults. Log already showed grab/drop working (SANCHEZ02, MESA).
- User: cargo carry under the tail 'impressed' (tested with a 9F: grab, forward flight, hover, drop). Rebuilt ASI with tail-hook defaults installed.
- User: Rhino tank carried under the tail 'looks pretty good' (second cargo test, heavy/wide vehicle).
- Cargo weight: estimated mass (bbox volume x class density; military 400 kg/m3 -> Rhino ~37 t) vs Pelican 18 t; while airborne the script adds downward pull min(0.35k, MaxSag) g and horizontal drag min(0.12k, MaxDrag)/s via SET_ENTITY_VELOCITY, eased in with the pull-up. Ini [Cargo] Weight/MaxSag/MaxDrag. Help text shows est. tonnes. Built + installed, untested in game.
- User: Rhino attached -> Pelican can't take off (0.5 g pull > hover thrust margin). Live ini MaxSag=0.15 as stopgap. Reworked: climb speed damped (min(0.6k, MaxClimbDrag 1.2)/s) instead of extra gravity, so any load lifts slowly; downward pull (MaxSag 0.3 g) only while sinking faster than 0.5 m/s. Built; install pending game close.
- Installed weight rework. Thrust raised (user: 'a bit more power'): forward fThrust 0.9->1.1, vertical 1.25->1.6 (hover margin 0.25 g -> 0.6 g). [Keys] Doors/Hatch/Cargo/Effect/VTOL rebindable (parseKey: letters, F-keys, NUMn, names, 0x); VTOL key replaces E on keyboard only, pad context button kept. Help text uses bound key names. DLC repacked (verify 11/11), ASI installed.
- User: nacelles break off too easily. Armour: script _SET_VEHICLE_DOOR_BREAKABLE(false) on door slots 0-3 per Pelican ([Damage] NacellesBreak=0); handling strDamageFlags 20->3F (doors+bonnet+boot can't break), collision dmg 1.5->0.8, weapon 0.5->0.35, deformation 4->1.5, engine 1.5->0.8. Packed (verify ok) + installed.
- User: nacelles should break only on severe damage, and losing one should affect handling. Reworked: game door-breaking off for slots 0-3; per-nacelle health (NacelleHealth 150) drained by body-health drops >= MinHit 15, shared by deformation growth at each nacelle bone (GET_VEHICLE_DEFORMATION_AT_POS), even 25% when no dent; at 0 -> SET_VEHICLE_DOOR_BROKEN. Lost nacelle (IS_VEHICLE_DOOR_DAMAGED; shares front 0.3, rear 0.2): sag share*1.6g*power (hover-weighted), forward drag, roll/pitch toward missing side via SET_ENTITY_ANGULAR_VELOCITY (0x8339643499D1222E, world axes assumed - unverified). Its thruster FX stop. Repair resets health. Handling strDamageFlags 30 (bonnet+boot). Installed, untested.
- User: nacelles still broke on small nudges (log: burst of hits 22-371 on two Pelicans at one second, mostly with no deformation -> even 25% split broke all four), Rhino (est 46 t) too sluggish ('Halo Pelicans carry Scorpions with no problem'). Live ini: Weight 0.25, MaxClimbDrag 0.4, MaxSag 0.15, MaxDrag 0.12, NacelleHealth 600, MinHit 50. Code: same defaults, no even split (only deformation near a nacelle counts), 3 s grace after first sight. Built; install pending game close.
- Installed nacelle damage v2 (deformation-only, grace period) + light cargo defaults.
- User: Pounder (est 35.8 t) carried at the hook clipped its front into the troop bay (screenshot). Underside profile ray-cast y 4..-14 (build/probe_under.py): bay drops to z ~1 forward of y -2.5, boom flat 2.52 to -7.5 then rises. cargoFit slides long vehicles back from the hook (up to 6 m) until the span clears, lowering only if needed: 4.6 m stays at -5.2, 6.5 -> -6.2, 10.5 -> -8.45, 14 -> -10.2, roof 2.45. Installed, untested.
- User: nacelle damage v2 'a lot better', light cargo weight 'feels much better', Halo sounds 'acceptable'. Long-cargo fit (Pounder) still untested.
- User: entry radius too wide (was 16 m from the Pelican's origin). F/Y now enters only within [Entry] Range 3.5 m (flat, vehicle-local XY) of the seat_dside_f bone and |dz| <= Height 6 m (build/patch_entry.py). Elsewhere F stays GTA's (other cars work), but if GTA starts walking you to a Pelican (GET_VEHICLE_PED_IS_TRYING_TO_ENTER) CLEAR_PED_TASKS cancels it, so no circling. Installed, untested.

## 2026-10-10 rocket pods (user: rocket Warthog turret, pods + centre connector only, on the wing weapon pylons)
- Restore point first: C:\Users\conno\halo-pelican-gta_restore\2026-10-10_pre-rocket-pods (project minus .venv,
  9077/9077 files; installed dlc.rpf hash-checked, ASI, ini, sounds, manifest) + restore.ps1 (close GTA first).
- Source: forge_halo.map (also m10/m70/boneyard..., not m45) objects\vehicles\human\warthog\weapons\warthog_rocket\
  warthog_rocket -> build/halo_rocket (export_mode.py), convert_textures -> build/blend/rocket_raw.blend
  (BITMAP_ROOT must be build/halo_rocket/textures; the first import pointed one level up -> 4x4 black bake).
- Parts by dominant bone (evidence/20_rocket_turret_parts.png): b_rocket_turret_pylons = both pods + crossbar,
  b_rocket_turret_gun = centre connector (cradle), hatch_l/r = pod vent flaps -> kept (2361 faces);
  b_rocket_turret_mount_base / pedestal / gunner dropped.
- Pelican #hardpoint_left/right are NOT the pylons (they sit inboard behind the front nacelles, pods there were buried
  in the nacelle). The visible pylon stubs (ray-cast): inner y +-8.79, bottom z 4.41; outer y +-10.75, bottom 4.71
  (Halo space), 1.96 m apart. They are skinned to b_engine_l/r_main -> they tilt with the front nacelles.
- converter/rocket_pods.py: finds the pylons, scales the unit 1.334x so the pod centres sit under the two pylons,
  rolls 8.9 deg to the dihedral, pod tops 2 cm under the pylon bottoms, fronts level with the inner pylon.
  build_vtol.py optional 5th arg rocket_raw.blend: pods get POSE[NFL/NFR] and go on door_dside_f / door_pside_f
  (so they tilt with the nacelles and come off if a nacelle is shot off).
- Previews: build/preview_pods.py + ortho_wing.py (raw Halo), build/render_pods_gta.py (built model);
  evidence/20_rocket_pods_*.png. ytd 83 textures loads; pack verify 11/11; installed. Visual only, untested in game.
- Next (agreed): firing from the pods (6 tube markers #primary_trigger per unit).

### 2026-10-10 rocket pods v2: one whole unit per pylon
- User screenshots of v1 (one 1.33x unit stretched across both pylons) + a Reach Forge reference: they want a whole
  twin-pod unit on each hardpoint, the pylon running between the pods. Reference: evidence/21_user_reference_reach_forge.jpg.
- rocket_pods.placed_meshes(): a unit per pylon (4 total, 8 pods), SCALE 0.85 (unscaled the 2 m wide units on
  pylons 1.96 m apart would touch; now ~0.25 m gap), connector top SINK 0.10 m up into the pylon bottom, dihedral
  roll 8.9 deg kept. build_vtol.py loops over the units. probe_podclear.py: no pod vertex inside the hull.
- Mishap fixed: a scripted edit of build_vtol.py used an end marker found before the start marker, so str.replace('')
  sprayed the new block between every character; recovered exactly by splitting on the block, diffed clean against
  the restore point (only the rocket-pod lines differ).
- Built, ytd 83 textures, pack verify 11/11, installed (hash matches). Renders: evidence/21_pods_per_pylon_*.png.
  Untested in game.

### 2026-10-10 rocket pods v3: raised beside the pylons, level
- User screenshot of v2: the units hung under the pylon tips (connector top only 0.1 m into the pylon) and looked
  like they floated; user also preferred no tilt.
- rocket_pods: the pods' vertical centre now POD_RISE 0.45 m above the pylon bottom, so the pylon runs between the
  pods and through the connector (pod tops ~0.3 m under the wing). Dihedral roll removed. SCALE 0.85 kept.
- Built, ytd 83, verify 11/11, installed (hash matches). Renders: evidence/22_pods_beside_pylons_*.png. Untested in game.

### 2026-10-10 rocket pods v4: full size
- User: v3 position good, asked for 1.0x. SCALE 1.0; probe_podgap.py: the two units on a wing don't intersect
  (neighbouring pods 1 cm apart in y, staggered 1.15 m fore-aft by the pylon positions); pod tops ~0.23 m under the wing.
- Built, ytd 83, verify 11/11, installed (hash matches). Render: evidence/23_pods_full_size_front.png. Untested in game.

### 2026-10-10 rocket pods v5: flipped, hung by the hinge
- User: flip them 180 so the units' hinge is what connects to the hardpoints. Each unit is rotated 180 deg about the
  fore-aft axis (tubes still forward) and the connector's elevation pivot (its lowest points, now its top) is seated
  SINK 0.05 m up into the pylon tip, at the pylon bottom ray-cast right above it; fore-aft the pods stay centred on the
  pylon. The pods now hang ~1 m lower (pod bottoms ~0.8 m under the pylon tips). Full size; units don't intersect.
- Built, ytd 83, verify 11/11, installed (hash matches). Renders: evidence/24_pods_hinge_mounted_*.png. Untested in game.

### 2026-10-10 rocket pods v6: units follow the nose, not the nacelles (props)
- User: the units should follow the nose on the vertical axis independently of the nacelles. GTA only lets a script
  swing door slots (all six used), so the pods left the Pelican model and became a prop:
  - build_vtol.py writes the unit (flipped turret, origin = hinge, Pelican axes) to
    build/blend/halopelican_vtol_rocketpod_src.blend and generates mod/src/pod_data.h (4 hinges in the doors' rest
    pose, door pivots, reference bones, 6 tube mouths per unit from the turret's #primary_trigger markers).
  - converter/build_pod_prop.py -> build/gta/props/halopelican_rocketpod.ydr (normal_spec / decal shaders, textures
    embedded) + .json bounds. Run: blender -b --python converter/build_pod_prop.py -- <rocketpod_src.blend>
    build\gta\props build\blend\halopelican_rocketpod.blend (after build_vtol, before pack).
  - pack_dlc.py generates halopelican_props.ytyp (CodeWalker XmlMeta, MetaFormat.RSC) and packs x64/props.rpf;
    content.xml registers props.rpf (RPF_FILE) + the ytyp (DLC_ITYP_REQUEST). verify_rpf checks build/gta/props too.
  - HaloPelican.asi drivePods(): 4 props per Pelican, no collision, attached to the Pelican root and re-placed every
    frame at hinge = pivot + RotX(door ratio x 50 deg)(rest hinge - pivot), rotation 0 (level with the hull).
    Deleted when their nacelle is lost (back on repair) or the Pelican despawns. [Pods] Enabled=1 in the ini.
    logPodAngles() logs the door-ratio angle vs the angle measured from the exhaust bones every 5 s while piloting
    (to confirm the hinge maths in game).
- Blender check across the tilt range (evidence/25_pods_level_nacelle_*.png): units level, hinges on the pylon tips.
- Built, ytd 83, verify 13/13, pack + asi installed (hashes match). Untested in game.

### 2026-10-10 rockets: homing + barrage
- User asked for a homing single-shot mode and an unguided barrage mode. HaloPelican.asi driveRockets() (pilot only):
  - Fire = GTA's aircraft fire control (INPUT_VEH_FLY_ATTACK 114, disabled for the game and read by the script);
    mode = [Keys] RocketMode (R) or, on a controller, INPUT_VEH_FLY_SELECT_NEXT_WEAPON (115).
  - Rockets leave from the 24 tube mouths (pod_data.h tubes + current hinge), order: left inner, right inner,
    left outer, right outer, next tube; units on a lost nacelle are skipped.
  - Shot via SHOOT_SINGLE_BULLET_BETWEEN_COORDS_IGNORE_ENTITY_NEW (0xBFE5756E7407064A, ignores the Pelican):
    barrage = VEHICLE_WEAPON_PLANE_ROCKET along the nose with Spread scatter at BarrageRate while held; homing =
    VEHICLE_WEAPON_SPACE_ROCKET with targetEntity = the locked target, one per press (HomingInterval); no lock = straight.
  - Lock: vehicle (peds with LockPeds=1) nearest the nose within LockCone deg / LockRange m with line of sight, held
    LockTime s; on-screen bracket (yellow locking, red locked) + frontend beep; HUD text bottom right (mode, ammo).
  - Shared Magazine 24, Reload 4 s when empty, IdleReload 3 s refill after a pause. All in [Rockets] (live reload).
- Unverified in game: whether the _NEW native's targetEntity really steers the Buzzard rocket (fallback plan: steer
  our own projectile), the frontend sound name, and the keyboard key for INPUT_VEH_FLY_ATTACK.
- Built, installed (asi hash matches). Untested in game.
- Fix: the controller mode switch did nothing (user presses X, as for vehicles with weapons). GTA doesn't pass its
  weapon-select control on for the weapon-less Pelican, so the script reads the pad itself via XInput (xinput1_4,
  any connected pad): [Keys] PadRocketMode=X (A B X Y LB RB BACK START LS RS DPAD*). Installed (hash matches).
- In game (16:27-16:31 log): rockets fire (homing shots logged from the tubes); pod hinge maths confirmed -- the door
  ratio angle and the angle measured from the exhaust bones agree to 0.1 deg across 1-48 deg, pivots match the build.
- Keyboard mode switch now uses GTA's own binding (user: needs the correct keybind): [Keys] RocketMode empty (new
  default) = the key GTA has for INPUT_VEH_FLY_SELECT_NEXT_WEAPON, read with _GET_CONTROL_ACTION_NAME(2, 115) every
  2 s ("t_<key>" -> virtual key), logged; if it isn't a plain key (mouse wheel) the script reads controls 115 / 99.
  Warns in the log when it is the same as the VTOL key. Installed (hash matches).

### 2026-10-10 rockets: crosshair + magazine per pod
- User: "working really well"; asked for a crosshair for unguided rockets and a smaller magazine when a nacelle is lost.
- drawCrosshair(): ray (_CAST_RAY_POINT_TO_POINT, ignoring the Pelican) straight along the nose from between the pods
  at their mean tube height; a gap cross + dot at the first hit, else CrosshairRange (600) m out; orange when the hit
  is a vehicle or ped. Both modes. [Rockets] Crosshair / CrosshairRange.
- magCap(): Magazine x (pod units alive / 4), rounded up -> 24 / 12 / 0 with both / one / no front nacelles; ammo
  clamps down when a nacelle goes, reloads refill to the cap, HUD shows x/cap or "ROCKETS OFFLINE".
- Installed (asi hash matches). Untested in game.

## 2026-10-10 Halo 3 cockpit trial (not installed)
- Restore point first: C:\Users\conno\halo-pelican-gta_restore\2026-10-10_pre-h3-cockpit (project 9275 files + game
  pack/asi/ini/sounds, rpf hash verified; restore.ps1).
- Halo 3 MCC Pelican: objects\vehicles\pelican\pelican from halo3\maps\030_outskirts.map -> build/halo3_pelican
  (16 textures to PNG) -> build/blend/h3_pelican_raw.blend. Its seat / cockpit markers equal Reach's exactly
  (#pelican_d 13.53,0,2.74; #pelican_p_copilot; #cockpit; #cockpit_nose), so it drops in untransformed.
- build_vtol.py VTOL_COCKPIT=h3 (argv[3] = the Halo 3 blend; default stays the Sabre): Halo 3 faces ahead of x 9.3 in
  pelican_interior / instances / troop_seat / monitor / screen (materials renamed h3_* -- the names clash with Reach's),
  Reach's own interior ahead of x 9.3 removed. Trim: pieces kept whole when >= 90% inside the hull; the one big
  cockpit shell piece (walls + right console + struts) cut face by face minus faces in the canopy zone above/ahead of
  the eye; long thin faces within 0.2 m of the hull/glass dropped (Halo 3's window pillars showed as shards -- found
  by ray-picking the render). 1989 of 2085 faces kept. h3_ panels get the same albedo lift as the Sabre's; its
  screens / monitors use the emissive dash shader.
- Output build/blend/halopelican_vtol_h3.blend only (not exported / installed). Comparison sheet:
  evidence/26_cockpit_sabre_vs_h3.png.
- User chose the Halo 3 cockpit (option 1). Exported halopelican_vtol_h3.blend; ytd 56 textures (13 h3_*, the Sabre's
  gone), verify 13/13, installed (hash matches). Untested in game.
- Build from now on: VTOL_COCKPIT=h3 blender -b build/blend/ref_avenger.blend --python converter/build_vtol.py --
  <pelican_raw.blend> <build/gta/textures> <build/blend/halopelican_vtol_h3.blend> <build/blend/h3_pelican_raw.blend>
  <rocket_raw.blend>, then sz_export on halopelican_vtol_h3.blend. The Sabre build (no env var, sabre_cockpit.blend,
  halopelican_vtol.blend) still works to switch back.

### 2026-10-10 Halo 3 cockpit: sky seen through the bay's front bulkhead
- User screenshot (Menyoo, from the ramp): white sky around the cockpit doorway at the front of the troop bay.
- Cause: H3_CUT_X 9.3 cut Reach's interior and kept Halo 3's from the same line, but Reach's bay ends in its bulkhead at
  y 8.2 with a doorway passage to ~9.6. That passage's ceiling / upper walls were dropped from both models (Halo 3's
  faces there centre just aft of 9.3), so a 1.2-2.3 m deep ring around the doorway, plus the canopy area behind
  it, looked out through the back-face-culled hull. Halo 3's canopy frame was also dropped as "Reach's is there",
  which it isn't in that zone.
- build/probe_holes.py (new): rays from an eye point over a grid on a plane, back faces skipped as GTA does; '.' =
  sky. Old build from the ramp: 23 hole points on the doorway (0.1 m grid). Also build/pov_bay.py (bay renders,
  magenta = see-through, --glass = canopy glass cyan), probe_bulkhead.py, probe_reach_bulkhead.py, probe_seam.py.
- Fix in build_vtol.py (h3 only): H3_CUT_X 8.25 (env VTOL_H3_CUT overrides) -> Halo 3's own closed bulkhead
  (y 8.30, door panel) now ends the bay; Halo 3 faces kept from H3_FROM_X = 8.05 (its door jambs reach back to 8.14);
  Reach's bay floor (ended 8.23, 4 cm under Halo 3's) runs 0.3 m on under the bulkhead; Halo 3's door slab (3 cm
  behind its doorway with nothing closing the step -> 2 cm sky slit down each side at an angle) moved 4 cm forward,
  1 cm ahead of the wall. The bay no longer looks into the cockpit (closed door, as in Halo 3).
- Probe after: 0 holes from the ramp, mid-bay sides and up high (0.02 m grid), 2 points mid-bay centre; only hairline
  corner specks (bay side wall meets bulkhead, floor level) from within ~0.7 m. Pilot views unchanged.
  Evidence: evidence/27_bay_* (before, h3 vs sabre), 28_bulkhead_before_after.png, 28_bulkhead_fixed_*.png.
- Restore point: C:\Users\conno\halo-pelican-gta_restore\2026-10-10_pre-bulkhead-fix (yft/ytd, dlc.rpf, h3 blend).
- Built, exported, pack verify 13/13, installed (hash matches). Pod prop unchanged (pod_data.h identical). Untested in game.

### 2026-10-10 [Debug] toggles in HaloPelican.ini
- User: a toggle to disable the debug scripts (before packaging for another install).
- [Debug] (live reload, written into the default ini, all 0 by default; missing keys = 0):
  Log = HaloPelican.log (now opened only on the first line with Log=1, closed when set back to 0);
  PodAngleLog = logPodAngles every 5 s while piloting; IniMessage = the "HaloPelican.ini reloaded: DownRot ..."
  subtitle on each save; DiagTools = HaloPelicanDiag.asi, which now re-reads HaloPelican.ini every second and,
  while 0, reads no keys (F5-F12), logs nothing and opens no HaloPelicanDiag.log.
- Built both asi (mod/build.bat, diag/build.bat), installed (hashes match); [Debug] appended to the live ini with
  everything 0. Untested in game.

### 2026-10-10 release package v1.0 (for another GTA V Enhanced install)
- converter/make_release.py <gta_dir> <version> -> build/release/HaloPelican_v<ver>.zip (+ unpacked folder):
  HaloPelican.oiv (OIV 2.2, target Five: content/dlc.rpf -> update\x64\dlcpacks\halopelican\dlc.rpf, xml add
  <Item>dlcpacks:/halopelican/</Item> at /SMandatoryPacksData/Paths in update\update.rpf; icon.png from
  build/render_icon.py), "Copy into GTA V folder" (HaloPelican.asi, live ini with [Debug] forced 0, 8 sounds),
  "Manual install (no OpenIV)\dlc.rpf", "Optional - developer tools\HaloPelicanDiag.asi", preview.png, README.txt
  (requirements, .oiv / manual / script install, controls, uninstall, troubleshooting, personal-use note).
- ASI / sounds kept out of the .oiv: installed to mods\ they would not load (the ASI loader reads the game folder).
- Checked: assembly.xml parses; dlc.rpf in the .oiv / manual folder = build/dist = installed (sha256); both asi =
  installed. The .oiv itself has not been run through OpenIV or the OIV Package Installer yet.
