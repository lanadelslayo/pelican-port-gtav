"""Bundle the built add-on for installing on another GTA V Enhanced copy.

usage: python -I converter/make_release.py <gta_dir> <version>

Takes what is installed / built now:
  build/dist/halopelican/dlc.rpf          vehicle + rocket pod prop (pack_dlc.py)
  mod/build/HaloPelican.asi               companion script
  <gta_dir>/HaloPelican.ini               current settings ([Debug] forced off)
  build/gta/sound/*.wav                   Halo sounds
  diag/build/HaloPelicanDiag.asi          optional test harness (inert unless [Debug] DiagTools=1)
and writes build/release/HaloPelican_v<version>.zip containing HaloPelican.oiv (OpenIV package: dlc.rpf +
the dlclist.xml line) and the loose script files, with README.txt. Personal use: it holds assets converted from
the user's own Halo MCC install, so it is never uploaded anywhere by this script.
"""
import configparser
import io
import shutil
import sys
import uuid
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
gta = Path(sys.argv[1])
version = sys.argv[2]
major, minor = (version.split(".") + ["0"])[:2]
name = f"HaloPelican_v{version}"
out_dir = ROOT / "build" / "release"
stage = out_dir / name
icon_src = ROOT / "build" / "release_icon.png"     # build/render_icon.py
preview_src = ROOT / "build" / "release_preview.png"

DEBUG_OFF = {"Log": "0", "PodAngleLog": "0", "IniMessage": "0", "DiagTools": "0"}


def release_ini():
    """The live ini with every [Debug] key set to 0 (comments and key order kept)."""
    lines = (gta / "HaloPelican.ini").read_text(encoding="utf-8").splitlines()
    out, sec, seen = [], "", set()
    for ln in lines:
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            if sec == "Debug":
                out += [f"{k}={v}" for k, v in DEBUG_OFF.items() if k not in seen]
            sec = s[1:-1]
        elif sec == "Debug" and "=" in s and not s.startswith(";"):
            k = s.split("=", 1)[0].strip()
            if k in DEBUG_OFF:
                ln = f"{k}={DEBUG_OFF[k]}"
                seen.add(k)
        out.append(ln)
    if sec == "Debug":
        out += [f"{k}={v}" for k, v in DEBUG_OFF.items() if k not in seen]
    elif "Debug" not in {l.strip()[1:-1] for l in lines if l.strip().startswith("[")}:
        out += ["", "[Debug]"] + [f"{k}={v}" for k, v in DEBUG_OFF.items()]
    text = "\r\n".join(out) + "\r\n"
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    cp.read_string(text)
    assert all(cp["Debug"][k] == "0" for k in DEBUG_OFF), "debug keys not off"
    return text


def icon_png():
    im = Image.open(icon_src).convert("RGBA")
    im = im.crop(im.getbbox())
    side = int(max(im.size) * 1.08)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im)
    b = io.BytesIO()
    sq.resize((128, 128), Image.LANCZOS).save(b, "PNG")
    return b.getvalue()


ASSEMBLY = """<?xml version="1.0" encoding="UTF-8"?>
<package version="2.2" id="{{{guid}}}" target="Five">
	<metadata>
		<name>Halo Pelican (GTA V Enhanced)</name>
		<version>
			<major>{major}</major>
			<minor>{minor}</minor>
			<tag>Enhanced</tag>
		</version>
		<author>
			<displayName>Halo Pelican project</displayName>
		</author>
		<description><![CDATA[Adds the UNSC Pelican dropship as an add-on aircraft (spawn name: halopelican).

This package installs the vehicle data only:
 - update\\x64\\dlcpacks\\halopelican\\dlc.rpf
 - one line in update\\update.rpf\\common\\data\\dlclist.xml

Install it to the mods folder. The companion script (HaloPelican.asi, HaloPelican.ini and the
HaloPelican\\sounds folder) is copied by hand -- see README.txt in the download. Without the script the
Pelican still spawns, but VTOL mixing, doors, cargo, rockets and sounds will not work.

For GTA V Enhanced only. Needs ScriptHookV, an ASI loader and OpenRPF.]]></description>
		<licence><![CDATA[Personal use only. Contains models, textures and sounds converted from Halo: The Master Chief
Collection (Microsoft / 343 Industries). Do not re-upload or share publicly.]]></licence>
	</metadata>
	<colors>
		<headerBackground useBlackTextColor="False">$FF3B4A2F</headerBackground>
		<iconBackground>$FF3B4A2F</iconBackground>
	</colors>
	<content>
		<add source="dlc.rpf">update\\x64\\dlcpacks\\halopelican\\dlc.rpf</add>
		<archive path="update\\update.rpf" createIfNotExist="False" type="RPF7">
			<xml path="common\\data\\dlclist.xml">
				<add append="Last" xpath="/SMandatoryPacksData/Paths">
					<Item>dlcpacks:/halopelican/</Item>
				</add>
			</xml>
		</archive>
	</content>
</package>
"""

README = r"""HALO PELICAN for GTA V ENHANCED  --  v{version}
=================================================

The UNSC Pelican dropship from Halo as a flyable add-on aircraft for GTA V Enhanced story mode:
VTOL hover and forward flight, opening ramp and upper hatch, walkable troop bay, Halo 3 cockpit,
cargo hook (pick up vehicles), wing rocket pods with homing and barrage modes, and Halo sounds.

Spawn name: halopelican

Built and tested on GTA5_Enhanced.exe 1.0.1158.16 (Steam). Story mode only -- never take it online.

PERSONAL USE ONLY: this contains models, textures and sounds converted from Halo: The Master Chief
Collection (Microsoft / 343 Industries). Please don't upload or share it publicly.


WHAT'S IN THIS ZIP
------------------
  HaloPelican.oiv                       OpenIV package: installs the vehicle (dlc.rpf + dlclist.xml line)
  Copy into GTA V folder\               the companion script -- copy the CONTENTS into the game folder
      HaloPelican.asi
      HaloPelican.ini
      HaloPelican\sounds\*.wav
  Manual install (no OpenIV)\dlc.rpf    the same vehicle pack, for installing by hand (part 2B)
  Optional - developer tools\           HaloPelicanDiag.asi test harness (not needed; see the end)
  preview.png


PART 1 - REQUIREMENTS (install these first)
-------------------------------------------
Put these in the GTA V Enhanced folder (the one with GTA5_Enhanced.exe). Use versions made for GTA V
Enhanced and for your game version.

  1. ScriptHookV for GTA V Enhanced (Alexander Blade, dev-c.com): ScriptHookV.dll
  2. An ASI loader: dinput8.dll (it comes in the ScriptHookV download)
  3. OpenRPF.asi -- this makes the game load the "mods" folder on Enhanced
  4. To install the .oiv, ONE of:
       a. OpenIV, plus the "OpenIV fix for GTA V Enhanced" (an empty OpenIV.asi file in the game
          folder), so that OpenIV accepts the Enhanced game folder, or
       b. "OIV Package Installer" (a CodeWalker-based installer that supports Enhanced).
  Optional: a trainer such as Menyoo to spawn the Pelican.

  BattlEye must be off for ScriptHookV (in the Rockstar Games Launcher settings for GTA V Enhanced,
  or launch the game with -nobattleye). Script mods only work in story mode.


PART 2A - INSTALL THE VEHICLE WITH THE .OIV (recommended)
---------------------------------------------------------
  OpenIV:
    1. Open OpenIV, choose GTA V (Windows) and point it at your GTA V Enhanced folder.
    2. Tools > Package Installer > open HaloPelican.oiv.
    3. When it asks where to install, choose the "mods" folder (NOT the game folder).
    4. Click Install. If OpenIV says there's no mods\update\update.rpf yet, let it copy it (it does
       this itself), then finish.
  OIV Package Installer:
    1. Select HaloPelican.oiv, select the GTA V Enhanced folder, click Install.

  The result should be:
    <GTA V folder>\mods\update\x64\dlcpacks\halopelican\dlc.rpf
    <GTA V folder>\mods\update\update.rpf  containing  <Item>dlcpacks:/halopelican/</Item>  in
                                           common\data\dlclist.xml


PART 2B - OR INSTALL THE VEHICLE BY HAND (instead of 2A)
--------------------------------------------------------
  1. Copy "Manual install (no OpenIV)\dlc.rpf" to:
       <GTA V folder>\mods\update\x64\dlcpacks\halopelican\dlc.rpf     (make the folders)
  2. If <GTA V folder>\mods\update\update.rpf doesn't exist, copy <GTA V folder>\update\update.rpf there.
     Never edit the original in update\ -- only the copy in mods\update\.
  3. Open mods\update\update.rpf in OpenIV (Edit mode) or CodeWalker's RPF Explorer, open
     common\data\dlclist.xml and add this line just above </Paths>:
         <Item>dlcpacks:/halopelican/</Item>
     Save it back into the rpf.


PART 3 - INSTALL THE COMPANION SCRIPT (always)
----------------------------------------------
  Copy everything inside "Copy into GTA V folder" into the GTA V Enhanced folder, so that you get:
    <GTA V folder>\HaloPelican.asi
    <GTA V folder>\HaloPelican.ini
    <GTA V folder>\HaloPelican\sounds\  (8 .wav files)
  These go in the game folder itself, NOT in mods (the ASI loader only looks in the game folder).


PART 4 - PLAY
-------------
  Start story mode and spawn "halopelican" with your trainer (Menyoo: Vehicle Spawner > search
  halopelican). Enter the pilot seat at the cockpit with F (controller Y).

  Default controls (keyboard keys can be changed in HaloPelican.ini, [Keys]):
    E (controller D-pad right)    switch VTOL hover <-> forward flight
    K                             open / close the ramp and upper hatch together
    L                             open / close the upper hatch only
    U                             grab the vehicle under the belly / drop it
    J                             cycle the thruster effect
    Aircraft fire button          fire rockets
    GTA's "next aircraft weapon"  switch rockets between homing and barrage (controller X)
                                  key
  Homing: hold the nose on a vehicle until the bracket turns red, then fire.
  Losing a front nacelle takes its rocket pods (and half the magazine) with it.

  HaloPelican.ini has the settings, and the game re-reads it when you save it (no restart needed):
  flight mixing, thruster look, sound volumes, cargo, damage, rockets, keys. [Debug] holds developer
  logging, all off.


UNINSTALL
---------
  Delete <GTA V folder>\mods\update\x64\dlcpacks\halopelican\ and remove the
  <Item>dlcpacks:/halopelican/</Item> line from mods\update\update.rpf\common\data\dlclist.xml
  (OpenIV Edit mode or CodeWalker). If mods\update\update.rpf was only created for this mod, you can
  delete that file instead.
  Delete HaloPelican.asi, HaloPelican.ini, HaloPelican.log (if present) and the HaloPelican folder
  from the game folder.


TROUBLESHOOTING
---------------
  "halopelican" won't spawn / unknown model  -> the dlclist.xml line or dlc.rpf is missing, or the game
      isn't loading the mods folder (OpenRPF.asi missing).
  Pelican spawns but no VTOL control / doors / sounds  -> HaloPelican.asi isn't loading: check
      ScriptHookV.dll + dinput8.dll and that the .asi is in the game folder, not in mods.
  Something misbehaves  -> set Log=1 under [Debug] in HaloPelican.ini, play, and read
      HaloPelican.log in the game folder.


OPTIONAL - DEVELOPER TOOLS
--------------------------
  HaloPelicanDiag.asi is a test harness. Copy it to the game folder only if you want it, and turn it
  on with DiagTools=1 under [Debug] in HaloPelican.ini. Its keys: F9 spawn a Pelican in front of you,
  F6 warp into the pilot seat, F11 toggle the doors, F12 delete it, F5 force hover / forward flight.
  It logs to HaloPelicanDiag.log every second while on. With DiagTools=0 it does nothing.
"""


def main():
    if stage.exists():
        shutil.rmtree(stage)
    scripts = stage / "Copy into GTA V folder"
    (scripts / "HaloPelican" / "sounds").mkdir(parents=True)
    (stage / "Manual install (no OpenIV)").mkdir()
    (stage / "Optional - developer tools").mkdir()

    dlc = ROOT / "build" / "dist" / "halopelican" / "dlc.rpf"
    shutil.copy2(ROOT / "mod" / "build" / "HaloPelican.asi", scripts / "HaloPelican.asi")
    (scripts / "HaloPelican.ini").write_bytes(release_ini().encode("utf-8"))
    for w in sorted((ROOT / "build" / "gta" / "sound").glob("*.wav")):
        shutil.copy2(w, scripts / "HaloPelican" / "sounds" / w.name)
    shutil.copy2(dlc, stage / "Manual install (no OpenIV)" / "dlc.rpf")
    shutil.copy2(ROOT / "diag" / "build" / "HaloPelicanDiag.asi", stage / "Optional - developer tools")
    if preview_src.exists():
        shutil.copy2(preview_src, stage / "preview.png")
    (stage / "README.txt").write_text(README.format(version=version).replace("\n", "\r\n"), encoding="utf-8",
                                      newline="")

    oiv = stage / "HaloPelican.oiv"
    with zipfile.ZipFile(oiv, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("assembly.xml", ASSEMBLY.format(guid=str(uuid.uuid4()).upper(), major=major, minor=minor)
                   .replace("\n", "\r\n"))
        z.writestr("icon.png", icon_png())
        z.write(dlc, "content/dlc.rpf")

    zip_path = out_dir / f"{name}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(stage.rglob("*")):
            if f.is_file():
                z.write(f, f"{name}/{f.relative_to(stage).as_posix()}")
    print("wrote", zip_path)
    for f in sorted(stage.rglob("*")):
        if f.is_file():
            print("  ", f.relative_to(stage))


main()
