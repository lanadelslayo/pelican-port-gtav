"""List tags in Halo Reach MCC cache files whose path matches a pattern.

usage: python -I converter/list_tags.py <maps_dir> <pattern> [map ...]
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reclaimer_env  # noqa: E402

reclaimer_env.load()
from Reclaimer.Blam.Common import CacheFactory  # noqa: E402

maps_dir = Path(sys.argv[1])
pat = re.compile(sys.argv[2], re.I)
names = sys.argv[3:] or sorted(p.stem for p in maps_dir.glob("*.map"))

for name in names:
    path = maps_dir / f"{name}.map"
    try:
        cache = CacheFactory.ReadCacheFile(str(path))
    except Exception as e:  # noqa: BLE001
        print(f"{name}: open failed: {e}")
        continue
    hits = [(t.ClassCode, t.TagName) for t in cache.TagIndex if t is not None and pat.search(str(t.TagName))]
    print(f"== {name} ({cache.CacheType}) {len(hits)} hits")
    for cls, tag in sorted(set((str(c), str(n)) for c, n in hits)):
        print(f"  {cls:5} {tag}")
