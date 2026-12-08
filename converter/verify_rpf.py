"""Verify a packed dlc.rpf: every file inside (recursing into nested RPFs) must extract byte-identical to its source.

usage: python -I converter/verify_rpf.py <gta_dir> <dlc.rpf>
(The CodeWalker build used here cannot parse current Gen9 .yft at all, the game's own included, so this checks the
container only. Model validity is checked by Sollumz re-import and in game.)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_env  # noqa: E402

cw_env.load()
import System  # noqa: E402
from CodeWalker.GameFiles import GTA5Keys, RpfFile, RpfFileEntry, RpfResourceFileEntry, ResourceBuilder  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GTA5Keys.LoadFromPath(sys.argv[1], True, None)
p = Path(sys.argv[2]).resolve()
rpf = RpfFile(str(p), p.name)
errors = []
rpf.ScanStructure(System.Action[System.String](lambda s: None), System.Action[System.String](errors.append))

sources = {f.name: f for f in (ROOT / "build" / "gta" / "yft").iterdir()}
sources.update({f.name: f for f in (ROOT / "build" / "gta" / "props").iterdir()})
sources.update({f.name: f for f in (ROOT / "dlcpack").rglob("*") if f.is_file()})


def walk(r):
    yield r
    for c in (r.Children or []):
        yield from walk(c)


checked = bad = 0
for r in walk(rpf):
    print(f"rpf {r.Path} encryption={r.Encryption}")
    for e in r.AllEntries:
        if not isinstance(e, RpfFileEntry) or e.Name.endswith(".rpf"):
            continue
        if e.Name.endswith(".gxt2"):  # generated at pack time; check it parses and list its strings
            from CodeWalker.GameFiles import Gxt2File
            g = Gxt2File(); g.Load(r.ExtractFile(e), e)
            print(f"  OK  {e.Path} {[t.Text for t in g.TextEntries]}")
            checked += 1
            continue
        data = r.ExtractFile(e)
        if isinstance(e, RpfResourceFileEntry):
            data = ResourceBuilder.AddResourceHeader(e, ResourceBuilder.Compress(data))
            # recompression can differ byte-wise; compare decompressed pages instead
            src = sources[e.Name].read_bytes()
            s_entry, s_raw = RpfFile.CreateResourceFileEntry(System.Array[System.Byte](src), 0)
            same = bytes(ResourceBuilder.Decompress(s_raw)) == bytes(r.ExtractFile(e)) and s_entry.Version == e.Version
        else:
            same = bytes(data) == sources[e.Name].read_bytes()
        checked += 1
        bad += not same
        print(f"  {'OK ' if same else 'BAD'} {e.Path}")
print(f"checked {checked}, mismatched {bad}, scan errors {len(errors)}")
sys.exit(1 if bad or errors else 0)
