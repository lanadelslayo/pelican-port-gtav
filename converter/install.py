"""Install / remove the halopelican add-on for GTA V Enhanced (OpenRPF mods folder). Never touches original files.

usage: python -I converter/install.py <gta_dir> [--remove]

Install:
  mods/update/x64/dlcpacks/halopelican/dlc.rpf     <- build/dist/halopelican/dlc.rpf
  mods/update/update.rpf                            <- copy of update/update.rpf, only if it doesn't exist yet
  mods/update/update.rpf:common/data/dlclist.xml    + <Item>dlcpacks:/halopelican/</Item>
  mods/halopelican_install.json                     what was done, for an exact --remove
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_env  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "<Item>dlcpacks:/halopelican/</Item>"

gta = Path(sys.argv[1])
remove = "--remove" in sys.argv
mods = gta / "mods"
manifest_path = mods / "halopelican_install.json"
pack_dst = mods / "update" / "x64" / "dlcpacks" / "halopelican" / "dlc.rpf"
mods_update = mods / "update" / "update.rpf"


def open_update_rpf():
    cw_env.load()
    import System
    from CodeWalker.GameFiles import GTA5Keys, RpfFile, RpfFileEntry, RpfEncryption
    GTA5Keys.LoadFromPath(str(gta), True, None)
    rpf = RpfFile(str(mods_update), "update.rpf")
    rpf.ScanStructure(System.Action[System.String](lambda s: None), System.Action[System.String](print))
    entry = next(e for e in rpf.AllEntries
                 if isinstance(e, RpfFileEntry) and e.Path.lower() == r"update.rpf\common\data\dlclist.xml")
    if rpf.Encryption != RpfEncryption.OPEN:
        # our mods/ copy only: OPEN archives are what OpenRPF/OpenIV load, and avoid needing NG encrypt tables
        RpfFile.SetEncryptionType(rpf, RpfEncryption.OPEN)
    return rpf, entry, RpfFile


def set_dlclist(add: bool):
    rpf, entry, RpfFile = open_update_rpf()
    text = bytes(rpf.ExtractFile(entry)).decode("utf-8")
    has = ENTRY in text
    if add and not has:
        i = text.rfind("</Paths>")
        text = text[:i] + "\t" + ENTRY + "\r\n\t" + text[i:]
    elif not add and has:
        text = "".join(line for line in text.splitlines(keepends=True) if ENTRY not in line)
    else:
        return False
    RpfFile.CreateFile(entry.Parent, entry.Name, text.encode("utf-8"), True)
    return True


if not remove:
    if not (gta / "GTA5_Enhanced.exe").exists():
        sys.exit(f"not a GTA V Enhanced folder: {gta}")
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"created": []}
    pack_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "build" / "dist" / "halopelican" / "dlc.rpf", pack_dst)
    if str(pack_dst) not in manifest["created"]:
        manifest["created"].append(str(pack_dst))
    if not mods_update.exists():
        print(f"copying {gta / 'update' / 'update.rpf'} -> {mods_update} (3 GB, one time)")
        shutil.copy2(gta / "update" / "update.rpf", mods_update)
        manifest["created"].append(str(mods_update))
        manifest["update_rpf_size_at_copy"] = (gta / "update" / "update.rpf").stat().st_size
    # companion script (nacelle mixing, VTOL toggle, ramp/hatch keys); needs ScriptHookV + an ASI loader
    asi_src, asi_dst = ROOT / "mod" / "build" / "HaloPelican.asi", gta / "HaloPelican.asi"
    if asi_src.exists():
        shutil.copy2(asi_src, asi_dst)
        for p in (asi_dst, gta / "HaloPelican.log", gta / "HaloPelican.ini"):
            if str(p) not in manifest["created"]:
                manifest["created"].append(str(p))
    # Halo sounds for the script, made from the user's own install by convert_sounds.py (never published)
    snd_src, snd_dst = ROOT / "build" / "gta" / "sound", gta / "HaloPelican" / "sounds"
    if snd_src.exists():
        snd_dst.mkdir(parents=True, exist_ok=True)
        for f in sorted(snd_src.glob("*.wav")):
            shutil.copy2(f, snd_dst / f.name)
            if str(snd_dst / f.name) not in manifest["created"]:
                manifest["created"].append(str(snd_dst / f.name))
    manifest_path.write_text(json.dumps(manifest, indent=2))  # before touching the archive
    manifest["dlclist_entry_added"] = set_dlclist(True) or manifest.get("dlclist_entry_added", False)
    manifest_path.write_text(json.dumps(manifest, indent=2))
    print("installed:", json.dumps(manifest, indent=2))
else:
    if not manifest_path.exists():
        sys.exit("nothing to remove (no manifest)")
    manifest = json.loads(manifest_path.read_text())
    created = [Path(p) for p in manifest["created"]]
    if mods_update.exists() and mods_update not in created and manifest.get("dlclist_entry_added"):
        set_dlclist(False)  # the user's own mods update.rpf: only take our line back out
    for p in created:
        if p.exists():
            p.unlink()
            print("removed", p)
    manifest_path.unlink()
    # remove only folders that are now empty, deepest first
    for d in (gta / "HaloPelican" / "sounds", gta / "HaloPelican",
              pack_dst.parent, pack_dst.parent.parent, pack_dst.parent.parent.parent, mods / "update", mods):
        if d.exists() and not any(d.iterdir()):
            d.rmdir()
    print("removed halopelican")
