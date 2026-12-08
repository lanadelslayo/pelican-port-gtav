# Halo Pelican Port for GTA V Enhanced

A custom asset-conversion pipeline and ScriptHookV companion mod that brings the **UNSC Pelican** dropship from *Halo: Reach* and *Halo 3* into **Grand Theft Auto V Enhanced** (story mode) as a fully flyable add-on VTOL aircraft (`halopelican`).

> **Personal-Use & Asset Notice:** This repository contains **only** the conversion scripts, C++ mod source code, DLC metadata configs, and development log. It does **not** include any copyrighted models, textures, or audio from *Halo: The Master Chief Collection* or *Grand Theft Auto V*. The pipeline reads offline from your own local game installs to build the add-on pack. Story mode only (`-nobattleye`) — never use script mods in GTA Online.

---

## AI Usage Disclosure

**AI was used heavily throughout this entire project.** Almost all of the code in this repository — including the Python/Blender/Sollumz asset pipeline, C++ ScriptHookV companion mod, XAudio2 audio engine, diagnostic harness, and DLC metadata — was authored and iteratively debugged with AI coding agents (using the `universal-modder` modding workflow), with **lanadelslayo** directing the design, providing Halo/in-game visual references, testing every build in GTA V Enhanced, and guiding fixes and feature iterations.

The full chronological engineering log of experiments, bugs, root-cause investigations, and fixes is documented in [`MODLOG.md`](MODLOG.md).

---

## What Has Been Accomplished

### 1. End-to-End Offline Conversion Pipeline (`converter/`)
- **Halo MCC Extraction:** Reads *Halo: Reach* (`m45.map`, `forge_halo.map`) and *Halo 3* (`030_outskirts.map`) map files offline via Reclaimer (`pythonnet`) to extract the Pelican hull/interior, *Halo 3* cockpit, and *Halo: Reach* Rocket Warthog turret pods without launching or hooking MCC.
- **Gen9 GTA V Asset Build:** Headless Blender 5.2 + Sollumz / PyMateria pipeline (`build_vtol.py`, `build_pod_prop.py`) that converts Halo geometry and textures into GTA V Enhanced (Gen9) `.yft`, `.ytd`, and `.ydr` assets with valid power-of-two BC3/BC5 DDS mip chains, vehicle vertex-color channels, and normalized albedo.
- **Model & Geometry Engineering:**
  - **Halo 3 Cockpit Integration:** Combines the *Halo: Reach* exterior and troop bay with the *Halo 3* Pelican cockpit, sealed bulkhead geometry, emissive cockpit screens, and transparent `vehicle_vehglass` canopy.
  - **Walkable Troop Bay:** Multi-slice hollow convex-hull collision geometry so the player can walk into the rear troop bay up the ramp.
  - **Retractable Landing Gear:** Geometrically solved nose and splayed rear landing gear deployment and retraction limits.
- **Packaging & Release Automation:** Packs `dlc.rpf` (including custom `global.gxt2` localization for `UNSC` / `Pelican` and `props.rpf` for wing pods), verifies archive integrity (`verify_rpf.py`), manages reversible installs (`install.py`), and bundles a ready-to-install OpenIV `.oiv` + script release zip (`make_release.py`).

### 2. Companion Script & Gameplay Systems (`mod/src/`, `HaloPelican.asi`)
- **4-Nacelle Flight Mixing & VTOL:** All four engine nacelles pivot dynamically in response to pilot pitch, roll, and yaw inputs, blending smoothly between VTOL hover and forward flight (`E` / D-pad right).
- **Animated Ramp & Upper Hatch:** Rear cargo ramp and upper tail hatch open/close with eased animation (`K` together, `L` hatch only).
- **Halo-Style Tail Cargo Hook:** Pick up and airlift ground vehicles (from sports cars up to Rhino tanks and Pounders) slung beneath the tail boom (`U`), featuring a smooth pull-up animation, automatic hull-clearance fitting for long vehicles, and simulated cargo mass/drag.
- **Wing-Mounted Rocket Pods (Homing & Barrage):** Four twin-pod props attached to the front nacelle pylons that automatically counter-rotate to stay level with the nose. Fires from all 24 tube mouths with **Homing** (lock-on cone, HUD bracket, and audio cue) and **Barrage** modes plus an unguided ray-cast crosshair.
- **Per-Nacelle Damage Model:** Custom deformation-based health per nacelle; severe impacts break off individual nacelles, cutting their thruster FX, dropping their attached rocket pods (and halving magazine capacity), and unbalancing thrust/roll/pitch.
- **Real Halo Reach Audio (`audio.cpp`):** Custom XAudio2 audio engine playing *Halo: Reach* Pelican engine, hover, banking, hatch, and crash sounds decoded from `sfx.fsb`, with 3D camera panning, distance attenuation, and throttle/roll-rate modulation.
- **Thruster Particle FX & Live Config:** 8 looped particle emitters (4 rear cruise + 4 downward hover) and a live-reloading `HaloPelican.ini` for tuning keys, nacelle mixing, thrusters, cargo, damage, rockets, audio, and debug toggles without restarting the game.

### 3. Custom GTA V DLC Configuration & Diagnostics (`dlcpack/`, `diag/`)
- **Avenger-Based VTOL Setup:** Custom `LAYOUT_HALOPELICAN` (`vehiclelayouts.meta`), `vehicles.meta`, `handling.meta`, `dlctext.meta`, and `setup2.xml` (load order configured after `mpchristmas2017`). The earlier helicopter-based prototype configs are preserved in `dlcpack_heli/`.
- **Diagnostic Harness (`diag/`):** Optional `HaloPelicanDiag.asi` for spawning, seat warping, VTOL/door forcing, and 1 Hz telemetry logging (disabled by default via `[Debug] DiagTools=0`).

---

## Default Controls

All keyboard bindings can be customized in `HaloPelican.ini` under `[Keys]`:

| Action | Default Input |
|---|---|
| Enter pilot seat (near cockpit) | `F` / Controller `Y` |
| Toggle VTOL hover ↔ forward flight | `E` / Controller `D-pad Right` |
| Open / close cargo ramp & upper hatch | `K` |
| Open / close upper hatch only | `L` |
| Grab / drop vehicle under tail hook | `U` |
| Fire rockets | Aircraft fire button |
| Switch rocket mode (Homing ↔ Barrage) | GTA's "next aircraft weapon" key / Controller `X` |
| Cycle thruster particle effect | `J` |

---

## Repository Structure

```text
.
├── converter/       # Python pipeline: Halo MCC extraction, Blender/Sollumz build, RPF/OIV packaging
├── mod/             # C++ ScriptHookV companion mod (HaloPelican.asi) + XAudio2 audio engine
├── dlcpack/         # GTA V Enhanced VTOL DLC metadata (vehicles, handling, layouts, content/setup2)
├── dlcpack_heli/    # Earlier Cargobob-based helicopter prototype metadata
├── diag/            # Optional C++ diagnostic/testing ASI (HaloPelicanDiag.asi)
└── MODLOG.md        # Detailed chronological development & debugging log
```

---

## Requirements (for Building / Running Locally)

- **Running the built mod:** GTA V Enhanced (Story Mode, BattlEye disabled via `-nobattleye`), ScriptHookV for GTA V Enhanced, ASI loader (`dinput8.dll`), `OpenRPF.asi`, and a trainer (e.g., Menyoo) to spawn `halopelican`.
- **Rebuilding from source:** Local installs of *Halo: The Master Chief Collection* (Reach + Halo 3) and *GTA V Enhanced*, Python + `pythonnet`, Reclaimer, `vgmstream`, CodeWalker, Blender 5.2 + Sollumz/PyMateria, and MSVC Build Tools + ScriptHookV SDK for compiling the `.asi` plugins.

---

## License

The original code, scripts, and configuration files in this repository are licensed under the [MIT License](LICENSE) — you are free to use, modify, and redistribute them as long as you keep the copyright and permission notice intact. This license applies only to the files in this repository and does not grant any rights to third-party *Halo* or *Grand Theft Auto V* assets.
