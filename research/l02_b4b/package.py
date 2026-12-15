"""Non-solving supplemental reads and publication steps under the same Windows supervisor."""

from pathlib import Path
import sys
import runpy

home, out = map(Path, sys.argv[1:3])
name = out.name.split("-")[1]
assert name in ("supplement", "figures", "publish", "check", "archive", "replay", "preflight", "gate", "analysis")
runpy.run_path(str(Path(__file__).with_name(name + ".py")), run_name="__main__")
