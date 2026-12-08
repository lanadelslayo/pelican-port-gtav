"""Load Reclaimer (.NET 9) into Python via pythonnet.

Only Microsoft.NETCore.App is named in the runtimeconfig: naming WindowsDesktop pulls in its own
System.Drawing.Common 9.0, which clashes with the 10.0 copy Reclaimer ships.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECLAIMER = ROOT / "tools" / "reclaimer" / "CommApp" / "Gravemind2401" / "Reclaimer"


def load():
    from pythonnet import load as pn_load

    cfg = Path(tempfile.gettempdir()) / "halopelican_runtimeconfig.json"
    cfg.write_text(json.dumps({"runtimeOptions": {
        "tfm": "net9.0",
        "framework": {"name": "Microsoft.NETCore.App", "version": "9.0.0"},
    }}))
    pn_load("coreclr", runtime_config=str(cfg))
    sys.path.append(str(RECLAIMER))
    sys.path.append(str(RECLAIMER / "runtimes" / "win" / "lib" / "net9.0"))
    os.environ["PATH"] = str(RECLAIMER) + os.pathsep + os.environ["PATH"]

    import clr
    clr.AddReference("Reclaimer.Core")
    clr.AddReference("Reclaimer.Blam")
    return clr
