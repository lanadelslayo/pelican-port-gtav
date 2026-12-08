"""Read-only: copy named files out of the GTA V Enhanced RPFs (via CodeWalker.Core) for reference.

usage: python -I converter/extract_gta_ref.py <gta_dir> <out_dir> <name> [name ...]
Names are matched case-insensitively against entry file names; every match (all RPFs, incl. update) is written
under <out_dir>/<rpf path>/<name>.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_env  # noqa: E402

cw_env.load()
import System  # noqa: E402
from CodeWalker.GameFiles import GTA5Keys, RpfManager, RpfFileEntry, RpfResourceFileEntry, ResourceBuilder  # noqa: E402

gta, out, names = sys.argv[1], Path(sys.argv[2]), {n.lower() for n in sys.argv[3:]}
GTA5Keys.LoadFromPath(gta, True, None)
mgr = RpfManager()
errors = []
mgr.Init(gta, True, System.Action[System.String](lambda s: None),
         System.Action[System.String](lambda s: errors.append(s)), False, False)
print(f"rpfs={mgr.AllRpfs.Count} errors={len(errors)}")
for e in errors[:5]:
    print("  err", e)

found = 0
for rpf in mgr.AllRpfs:
    if rpf.AllEntries is None:
        continue
    for entry in rpf.AllEntries:
        if not isinstance(entry, RpfFileEntry) or entry.Name.lower() not in names:
            continue
        data = rpf.ExtractFile(entry)
        if data is None:
            print(f"  could not extract {entry.Path}")
            continue
        if isinstance(entry, RpfResourceFileEntry):
            # ExtractFile returns the decompressed pages; standalone files need the RSC header + deflate
            data = ResourceBuilder.AddResourceHeader(entry, ResourceBuilder.Compress(data))
        dst = out / entry.Path.replace("\\", "/")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(bytes(data))
        found += 1
        print(f"  {entry.Path} ({len(data)} bytes)")
print(f"extracted {found}")
