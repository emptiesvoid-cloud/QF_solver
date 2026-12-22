"""One L01 wheel witness; collection does not import or run the solver."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import runpy
import sys

import pytest


@pytest.mark.skipif(os.environ.get("QF_L01_EXECUTE") != "1", reason="requires the registered L01 supervisor")
def test_installed_wheel_tet4():
    here = Path(__file__).resolve().parent
    checkout = here.parent.parent
    cwd = Path.cwd().resolve()
    if cwd == checkout or checkout in cwd.parents:
        raise RuntimeError("L01 must run outside its source checkout")
    output = Path(os.environ["QF_L01_OUTPUT_DIR"]).resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()):
        raise RuntimeError("L01 output directory must be empty")
    model = here / "tet4_uniaxial.json"
    result = output / "result.json"
    identity = output / "identity.json"
    # public_case checks the virtual environment and installed module origins.
    previous = sys.argv
    try:
        sys.argv = [str(here / "public_case.py"), "--model", str(model), "--result", str(result),
                    "--identity", str(identity)]
        runpy.run_path(str(here / "public_case.py"), run_name="__main__")
    finally:
        sys.argv = previous
    data = json.loads(result.read_text(encoding="utf-8"))
    model_data = json.loads(model.read_text(encoding="utf-8"))
    reports = {}
    for name in ("compare_tet4", "compare_balance"):
        spec = importlib.util.spec_from_file_location(name, here / f"{name}.py")
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load {name}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        reports[name] = module.compare(data) if name == "compare_tet4" else module.compare(model_data, data)
    (output / "comparison.json").write_text(json.dumps(reports, indent=2, allow_nan=False) + "\n", encoding="utf-8")
