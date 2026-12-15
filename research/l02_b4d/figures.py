"""Supervised postprocessing on archived vectors. No factorization of a global matrix."""

from pathlib import Path
import runpy
import sys

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
sys.path.insert(0, str(here))
stage = out.name.split("-")[1] if "-" in out.name else "plots"
assert stage in ("localize", "proof", "doublet", "plots")
runpy.run_path(str(here / (stage + ".py")), run_name="__main__")
