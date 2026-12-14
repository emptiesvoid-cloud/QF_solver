"""Prepared L01 installed-wheel witnesses; collection does not execute a solver."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import runpy
import sys

import pytest

CASES = {
    "tet10_vertex": ("compare_tet10", "compare"),
    "mitc4_membrane": ("compare_mitc4", "compare"),
    "tet4_modal": ("compare_dynamic", "compare_modal"),
    "tet4_modal_three": ("compare_dynamic", "compare_modal_three"),
    "tet4_newmark": ("compare_dynamic", "compare_transient"),
}


def load_module(here, name):
    spec = importlib.util.spec_from_file_location(name, here / f"{name}.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.skipif(os.environ.get("QF_L01_EXECUTE") != "1", reason="requires the registered L01 supervisor")
@pytest.mark.parametrize("case", CASES)
def test_installed_wheel_witness(case):
    here = Path(__file__).resolve().parent
    checkout = here.parent.parent
    cwd = Path.cwd().resolve()
    if cwd == checkout or checkout in cwd.parents:
        raise RuntimeError("L01 must run outside its source checkout")
    output = Path(os.environ["QF_L01_OUTPUT_DIR"]).resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()):
        raise RuntimeError("L01 output directory must be empty")
    model = here / f"{case}.json"
    result = output / "result.json"
    previous = sys.argv
    try:
        sys.argv = [str(here / "public_case.py"), "--model", str(model), "--result", str(result),
                    "--identity", str(output / "identity.json")]
        runpy.run_path(str(here / "public_case.py"), run_name="__main__")
    finally:
        sys.argv = previous
    data = json.loads(result.read_text(encoding="utf-8"))
    model_data = json.loads(model.read_text(encoding="utf-8"))
    module, function = CASES[case]
    compare = getattr(load_module(here, module), function)
    report = {module: compare(model_data, data) if case == "mitc4_membrane" else compare(data)}
    if case == "tet10_vertex":
        report["compare_balance"] = load_module(here, "compare_balance").compare(model_data, data)
    (output / "comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
