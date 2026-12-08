"""Export Halo Reach `mode` tags to RMF + DDS textures (read-only on the user's install).

usage: python -I converter/export_mode.py <map_file> <out_dir> <tag_path> [tag_path ...]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reclaimer_env  # noqa: E402

reclaimer_env.load()
import System  # noqa: E402
from System.Linq.Expressions import Expression, ParameterExpression  # noqa: E402
from Reclaimer.Blam.Common import CacheFactory  # noqa: E402
from Reclaimer.Blam.Common import ContentFactory  # noqa: E402
from Reclaimer.Geometry import GeometryExtensions  # noqa: E402

map_file, out_dir, tags = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
out_dir.mkdir(parents=True, exist_ok=True)
cache = CacheFactory.ReadCacheFile(str(map_file))


def find(cls, name):
    for t in cache.TagIndex:
        if t is not None and str(t.ClassCode) == cls and str(t.TagName) == name:
            return t
    raise KeyError(f"{cls} {name}")


def _make_dds_writer():
    """(IBitmap, int, string) -> void calling bitmap.ToDds(i).WriteToDisk(path) entirely inside .NET.

    DdsImage has WPF-typed members that pythonnet cannot reflect, so it must never cross into Python.
    """
    asm = System.Reflection.Assembly.Load("Reclaimer.Core")
    ibitmap = asm.GetType("Reclaimer.Drawing.IBitmap")
    dds = asm.GetType("Reclaimer.Drawing.DdsImage")
    b = Expression.Parameter(ibitmap, "b")
    i = Expression.Parameter(System.Int32, "i")
    p = Expression.Parameter(System.String, "p")
    to_dds = Expression.Call(b, ibitmap.GetMethod("ToDds"), i)
    write = Expression.Call(to_dds, dds.GetMethod("WriteToDisk", [System.String]), p)
    params = System.Array[ParameterExpression]([b, i, p])
    return Expression.Lambda(write, params).Compile()


write_dds = _make_dds_writer()

for tag_path in tags:
    item = find("mode", tag_path)
    ok, provider = ContentFactory.TryGetGeometryContent(item, None)
    if not ok:
        raise SystemExit(f"no geometry provider for {tag_path}")
    scene = provider.GetContent()
    stem = tag_path.replace("\\", "/").split("/")[-1]
    rmf = out_dir / f"{stem}.rmf"
    GeometryExtensions.WriteRMF(scene, str(rmf))
    print(f"wrote {rmf}")

    # textures referenced by the scene's materials
    tex_dir = out_dir / "textures"
    tex_dir.mkdir(exist_ok=True)
    seen = set()
    for mat in scene.EnumerateMaterials():
        for tm in mat.TextureMappings:
            tex = tm.Texture
            if tex is None or tex.Id in seen:
                continue
            seen.add(tex.Id)
            try:
                bitmap = tex.ContentProvider.GetContent()
                # keep the tag path so the RMF importer's BITMAP_ROOT lookup finds it
                name = str(tex.Name).replace("\\", "/")
                dst = tex_dir / f"{name}.dds"
                dst.parent.mkdir(parents=True, exist_ok=True)
                write_dds.DynamicInvoke(bitmap, System.Int32(0), str(dst))
                print(f"  tex {name} ({tm.Usage})")
            except Exception as e:  # noqa: BLE001
                print(f"  tex {tex.Name}: failed {str(e).splitlines()[0]}")
