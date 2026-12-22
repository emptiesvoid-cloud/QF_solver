"""Installed public loader must reject bad mechanical connectivity."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import pytest


@pytest.mark.skipif(os.environ.get("QF_L01_EXECUTE") != "1", reason="requires the registered L01 supervisor")
def test_rejects_bad_connectivity():
    import qf_solver
    import solveur
    from solveur.core.errors import InputValidationError

    here = Path(__file__).resolve().parent
    checkout = here.parent.parent
    cwd = Path.cwd().resolve()
    prefix = Path(sys.prefix).resolve()
    if cwd == checkout or checkout in cwd.parents or sys.prefix == sys.base_prefix:
        raise RuntimeError("L01 must use an isolated environment outside the checkout")
    origins = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    if not all(Path(path).is_relative_to(prefix) for path in origins.values()):
        raise RuntimeError("solver imports must come from the virtual environment")
    output = Path(os.environ["QF_L01_OUTPUT_DIR"]).resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()):
        raise RuntimeError("L01 output directory must be empty")
    model = json.loads((here / "tet4_uniaxial.json").read_text(encoding="utf-8"))
    model["elements"][0]["nodes"][3] = 99
    path = output / "invalid-model.json"
    path.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(InputValidationError) as caught:
        qf_solver.load_model(path)
    message = str(caught.value)
    if "elements[0].nodes[3]" not in message or "99" not in message:
        raise ValueError(f"unexpected public loader rejection: {message}")
    report = {"state": "EXPECTED_REJECTION", "exception": type(caught.value).__name__,
              "message": message, "solve_called": False, "origins": origins}
    (output / "rejection.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
