"""Load the verified historical source paths before importing a frozen reader."""
import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import common

if __name__ == "__main__":
    script, *args = sys.argv[1:]
    assert script in {"history.py", "propagate.py", "readback.py"}
    sys.argv[:] = [str(here / script), *args]
    common.no_product()
    runpy.run_path(sys.argv[0], run_name="__main__")
