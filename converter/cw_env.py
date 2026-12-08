"""Load CodeWalker.Core (.NET Framework 4.8) into Python via pythonnet's netfx runtime."""
import sys
from pathlib import Path

CW = Path(__file__).resolve().parents[1] / "tools" / "codewalker"


def load():
    from pythonnet import load as pn_load
    pn_load("netfx")
    sys.path.append(str(CW))
    import clr
    clr.AddReference("CodeWalker.Core")
    return clr
