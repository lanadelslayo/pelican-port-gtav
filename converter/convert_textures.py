"""Turn Reclaimer's DDS dumps into PNGs Blender/Sollumz can use.

Two quirks of Reclaimer's ToDds(0) output on MCC Reach:
- the header keeps the source mip count but only the top mip is written -> set mip count to 1;
- normal maps ("zbump") come out with an 'XBOX' FourCC; the payload is BC5 *signed* (Halo DXN).
  Rewrite as DX10 BC5_SNORM and let texconv bias to unsigned and rebuild Z.

usage: python -I converter/convert_textures.py <textures_dir> <texconv.exe>
"""
import struct
import subprocess
import sys
from pathlib import Path

DDSD_MIPMAPCOUNT = 0x20000
DDSCAPS_MIPMAP = 0x400000
DXGI_BC5_SNORM = 84


def fix(p: Path) -> bool:
    """Patch in place; returns True if the texture is a signed normal map."""
    b = bytearray(p.read_bytes())
    if b[:4] != b"DDS ":
        raise ValueError(f"not a DDS: {p}")
    is_normal = False
    if bytes(b[84:88]) == b"XBOX":
        # 4 magic + 124 header + 36-byte XBOX header -> DX10 header (20 bytes)
        b[84:88] = b"DX10"
        b = b[:128] + struct.pack("<IIIII", DXGI_BC5_SNORM, 3, 0, 1, 0) + b[164:]
        is_normal = True
    elif bytes(b[84:88]) == b"DX10" and struct.unpack_from("<I", b, 128)[0] == DXGI_BC5_SNORM:
        is_normal = True  # already patched by an earlier run
    if struct.unpack_from("<I", b, 28)[0] > 1:
        struct.pack_into("<I", b, 8, struct.unpack_from("<I", b, 8)[0] & ~DDSD_MIPMAPCOUNT)
        struct.pack_into("<I", b, 28, 1)
        struct.pack_into("<I", b, 108, struct.unpack_from("<I", b, 108)[0] & ~DDSCAPS_MIPMAP)
    p.write_bytes(b)
    return is_normal


def main():
    root, texconv = Path(sys.argv[1]), str(Path(sys.argv[2]).resolve())
    ok = failed = 0
    for p in sorted(root.rglob("*.dds")):
        normal = fix(p)
        cmd = [texconv, "-nologo", "-y", "-ft", "png", "-f", "R8G8B8A8_UNORM", "-o", str(p.parent), str(p)]
        if normal:
            cmd[1:1] = ["-x2bias", "-reconstructz"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            ok += 1
        else:
            failed += 1
            print(f"FAIL {p}: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr}")
    print(f"converted {ok}, failed {failed}")


if __name__ == "__main__":
    main()
