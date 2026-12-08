"""Pack the add-on: dlcpack/ (metas) + build/gta/yft/* (yft/ytd) -> <out>/halopelican/dlc.rpf (OPEN encryption).
Props (build/gta/props: the rocket pod .ydr from build_pod_prop.py) go in x64/props.rpf with an archetype file
(halopelican_props.ytyp, generated here from the .json bounds next to each .ydr) so scripts can spawn them.

usage: python -I converter/pack_dlc.py <gta_dir> <out_dir>
gta_dir is only used to load CodeWalker's keys (read-only).
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_env  # noqa: E402

cw_env.load()
from CodeWalker.GameFiles import GTA5Keys, RpfFile, RpfEncryption, Gxt2File, Gxt2Entry, JenkHash, XmlMeta  # noqa: E402
from CodeWalker.GameFiles import YtypFile, MetaFormat  # noqa: E402
import json  # noqa: E402
import System  # noqa: E402
import clr  # noqa: E402
clr.AddReference("System.Xml")
import System.Xml  # noqa: E402

# in-game text: vehicles.meta gameName / vehicleMakeName labels -> display strings
TEXT = {"HALOPEL": "Pelican", "UNSC": "UNSC"}

ROOT = Path(__file__).resolve().parents[1]
gta, out = sys.argv[1], Path(sys.argv[2]).resolve()
GTA5Keys.LoadFromPath(gta, True, None)

stage = out / "_stage"
shutil.rmtree(stage, ignore_errors=True)
stage.mkdir(parents=True)

# 1. inner x64/vehicles.rpf with the models and textures
vrpf = RpfFile.CreateNew(str(stage), "vehicles.rpf", RpfEncryption.OPEN)
for f in sorted((ROOT / "build" / "gta" / "yft").iterdir()):
    if f.suffix in (".yft", ".ytd"):
        RpfFile.CreateFile(vrpf.Root, f.name, f.read_bytes(), True)
        print("  vehicles.rpf +", f.name, f.stat().st_size)

# 2. dlc.rpf
pack_dir = out / "halopelican"
pack_dir.mkdir(parents=True, exist_ok=True)
(pack_dir / "dlc.rpf").unlink(missing_ok=True)
dlc = RpfFile.CreateNew(str(pack_dir), "dlc.rpf", RpfEncryption.OPEN)
src = ROOT / "dlcpack"
dirs = {"": dlc.Root}


def ensure_dir(rel):
    if rel in dirs:
        return dirs[rel]
    parent = ensure_dir(str(Path(rel).parent) if str(Path(rel).parent) != "." else "")
    d = RpfFile.CreateDirectory(parent, Path(rel).name)
    dirs[rel] = d
    return d


for f in sorted(p for p in src.rglob("*") if p.is_file()):
    rel = f.relative_to(src)
    parent = ensure_dir(str(rel.parent).replace("\\", "/") if str(rel.parent) != "." else "")
    RpfFile.CreateFile(parent, rel.name, f.read_bytes(), True)
    print("  dlc.rpf +", rel.as_posix())
x64 = ensure_dir("x64")
RpfFile.CreateFile(x64, "vehicles.rpf", (stage / "vehicles.rpf").read_bytes(), True)
print("  dlc.rpf + x64/vehicles.rpf")

# x64/props.rpf: prop drawables + their archetypes
props = ROOT / "build" / "gta" / "props"
ARCH = """  <Item type="CBaseArchetypeDef">
   <lodDist value="300"/>
   <flags value="0"/>
   <specialAttribute value="0"/>
   <bbMin x="{bbMin[0]}" y="{bbMin[1]}" z="{bbMin[2]}"/>
   <bbMax x="{bbMax[0]}" y="{bbMax[1]}" z="{bbMax[2]}"/>
   <bsCentre x="{bsCentre[0]}" y="{bsCentre[1]}" z="{bsCentre[2]}"/>
   <bsRadius value="{bsRadius}"/>
   <hdTextureDist value="60"/>
   <name>{name}</name>
   <textureDictionary/>
   <clipDictionary/>
   <drawableDictionary/>
   <physicsDictionary/>
   <assetType>ASSET_TYPE_DRAWABLE</assetType>
   <assetName>{name}</assetName>
   <extensions/>
  </Item>
"""
bounds = [json.loads(f.read_text()) for f in sorted(props.glob("*.json"))]
xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<CMapTypes>\n <extensions/>\n <archetypes>\n'
       + "".join(ARCH.format(**b) for b in bounds)
       + ' </archetypes>\n <name>halopelican_props</name>\n <dependencies/>\n <compositeEntityTypes/>\n</CMapTypes>\n')
doc = System.Xml.XmlDocument()
doc.LoadXml(xml)
ytyp_data = bytes(XmlMeta.GetData(doc, MetaFormat.RSC, ""))
(props / "halopelican_props.ytyp").write_bytes(ytyp_data)
check = YtypFile()
check.Load(System.Array[System.Byte](ytyp_data))
print("  ytyp archetypes", [a.Name for a in check.AllArchetypes])
prpf = RpfFile.CreateNew(str(stage), "props.rpf", RpfEncryption.OPEN)
for f in sorted(props.iterdir()):
    if f.suffix in (".ydr", ".ytyp"):
        RpfFile.CreateFile(prpf.Root, f.name, f.read_bytes(), True)
        print("  props.rpf +", f.name)
RpfFile.CreateFile(x64, "props.rpf", (stage / "props.rpf").read_bytes(), True)
print("  dlc.rpf + x64/props.rpf")

# x64/data/lang/americandlc.rpf/global.gxt2 (English text for the pack)
gxt = Gxt2File()
entries = []
for label, text in TEXT.items():
    e = Gxt2Entry()
    e.Hash = JenkHash.GenHash(label.lower())
    e.Text = text
    entries.append(e)
gxt.TextEntries = System.Array[Gxt2Entry](sorted(entries, key=lambda e: e.Hash))
gxt.EntryCount = len(entries)
lang_rpf = RpfFile.CreateNew(str(stage), "americandlc.rpf", RpfEncryption.OPEN)
RpfFile.CreateFile(lang_rpf.Root, "global.gxt2", gxt.Save(), True)
RpfFile.CreateFile(ensure_dir("x64/data/lang"), "americandlc.rpf", (stage / "americandlc.rpf").read_bytes(), True)
print("  dlc.rpf + x64/data/lang/americandlc.rpf/global.gxt2", {k: f"0x{JenkHash.GenHash(k.lower()):08X}" for k in TEXT})
shutil.rmtree(stage)
print("wrote", pack_dir / "dlc.rpf", (pack_dir / "dlc.rpf").stat().st_size)
