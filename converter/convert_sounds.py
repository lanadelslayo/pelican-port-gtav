"""Pelican sounds from the user's own Halo Reach (MCC) install -> loop-ready WAVs for HaloPelican.asi.

usage: python -I converter/convert_sounds.py <mcc_dir> <vgmstream-cli.exe> <out_dir>

MCC keeps Reach's audio in FMOD banks (haloreach/fmod/pc/sfx.fsb, FSB5 Vorbis) with a name table; the Pelican's
entries are found by name and decoded with vgmstream. Loops get their tail cross-faded into their head so they repeat
without a click; Halo's random loop variations (hover1r..3r, pel_bank1r..3r) are chained into one long loop each.
Output stays on this machine (installed next to the game) and is never published.
"""
import array
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

mcc, vgm, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
FSB = mcc / "haloreach" / "fmod" / "pc" / "sfx.fsb"
XFADE = 0.25  # seconds

# output name -> (source entries, loop?)
SOUNDS = {
    "engine": (["pelican_engine1r"], True),
    "engine_far": (["pelican_engine_lod"], True),
    "hover": (["pelican_hover1r", "pelican_hover2r", "pelican_hover3r"], True),
    "bank": (["pel_bank1r", "pel_bank2r", "pel_bank3r"], True),
    "hatch_open": (["pelican_hatch_open"], False),
    "hatch_close": (["pelican_hatch_close"], False),
    "start": (["pelican2_start"], False),
    "crash": (["pelican1_crash"], False),
}


def fsb_names(path):
    with open(path, "rb") as f:
        h = f.read(64)
        assert h[:4] == b"FSB5", h[:4]
        ver, n, shdr, names = struct.unpack_from("<IIII", h, 4)
        f.seek((60 if ver == 1 else 64) + shdr)
        nt = f.read(names)
    offs = struct.unpack_from("<%dI" % n, nt, 0)
    return [nt[o:nt.index(b"\0", o)].decode("utf-8", "replace") for o in offs]


def read(path):
    with wave.open(str(path)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, path
        a = array.array("h", w.readframes(w.getnframes()))
        return a, w.getframerate()


def crossfade_join(a, b, n):
    """a then b, overlapping a's last n samples with b's first n (equal-gain)."""
    outp = array.array("h", a[:len(a) - n])
    for i in range(n):
        t = i / n
        outp.append(int(max(-32768, min(32767, a[len(a) - n + i] * (1 - t) + b[i] * t))))
    outp.extend(b[n:])
    return outp


def make_loop(a, n):
    """Fade the tail into the head: the result ends where it starts, so it loops seamlessly."""
    body = array.array("h", a[n:len(a) - n])
    head, tail = a[:n], a[len(a) - n:]
    for i in range(n):
        t = i / n
        body.append(int(max(-32768, min(32767, tail[i] * (1 - t) + head[i] * t))))
    return body


names = fsb_names(FSB)
index = {}
for i, nm in enumerate(names):
    index.setdefault(nm, i + 1)  # vgmstream subsongs are 1-based
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    for name, (sources, loop) in SOUNDS.items():
        parts, sr = [], 48000
        for src in sources:
            if src not in index:
                sys.exit(f"{src} not found in {FSB}")
            wav = Path(tmp) / f"{src}.wav"
            subprocess.run([vgm, "-s", str(index[src]), "-o", str(wav), str(FSB)], check=True,
                           stdout=subprocess.DEVNULL)
            a, sr = read(wav)
            parts.append(a)
        n = int(XFADE * sr)
        data = parts[0]
        for p in parts[1:]:
            data = crossfade_join(data, p, n)
        if loop:
            data = make_loop(data, n)
        with wave.open(str(out / f"{name}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes(data.tobytes())
        print(f"  {name:12s} {len(data) / sr:5.2f}s {'loop' if loop else 'once'} <- {', '.join(sources)}")
