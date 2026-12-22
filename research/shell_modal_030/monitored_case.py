"""Prospective WP13 single-level trial, only the registered monitored node may run the solve."""
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import solveur
from solveur.api import solve_model
from solveur.io.model_writer import model_to_dict
from solveur.core.analyses import modal
from solveur.core.errors import ModalResidualValidationError
from solveur.verification.mitc4_modal import Mitc4ModalCantileverStudy

from research.shell_modal_030.equation_partition import digest


ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "qualification/0_2_8/wp13_08_mitc4_modal_diagnostic"
CASE = "MITC4-MODAL-030-16x4-REFINE1"


def verify_operators(k, m):
    evidence = json.loads(next(CAMPAIGN.glob("*evidence.json")).read_text())
    target = next(row for row in evidence["campaign"]["points"] if row["mesh"] == [16, 4])
    for name, matrix in [("reduced_stiffness", k), ("reduced_mass", m)]:
        if digest(matrix) != target["matrix_digests"][name]:
            raise ValueError(f"{name} differs from WP13")


def test_mitc4_modal_refine1():
    # The controller supplies an exclusive, new case directory after reservation.
    if os.environ.get("QF_MONITORED_CASE") != CASE:
        raise RuntimeError("The case requires a dedicated monitored reservation")
    output = Path(os.environ["QF_MONITORED_OUTPUT"])
    output.mkdir(exist_ok=False)
    model, _ = Mitc4ModalCantileverStudy().build_model(16, 4)
    model.analysis.parameters["modal_eigenpair_refinement_iterations"] = 1
    manifest = json.loads((Path(__file__).with_name("trial_manifest.json")).read_text())
    for name, expected in manifest["files_sha256"].items():
        content = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f"source identity mismatch for {name}")
    encoded = json.dumps(model_to_dict(model), sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(encoded.encode()).hexdigest() != manifest["canonical_model_sha256"]:
        raise ValueError("model identity")
    if not Path(solveur.__file__).resolve().is_relative_to(ROOT / "src"):
        raise ValueError("unexpected solveur source")
    original = modal._refine_eigenpairs

    def capture(k, m, values, modes, *, iterations):
        if iterations != 1:
            raise ValueError("refinement identity")
        kr, mr = k.toarray(), m.toarray()
        verify_operators(kr, mr)
        with (output / "before.npz").open("xb") as stream:
            np.savez_compressed(stream, K=kr, M=mr, values=values, modes=modes)
        result = original(k, m, values, modes, iterations=iterations)
        with (output / "after.npz").open("xb") as stream:
            np.savez_compressed(stream, values=result["values"], modes=result["vectors"],
                                performed=result["iterations_performed"])
        return result

    with patch.object(modal, "_refine_eigenpairs", capture):
        try:
            result = solve_model(model)
        except ModalResidualValidationError as exc:
            with (output / "native.json").open("x", encoding="utf-8") as stream:
                json.dump(exc.to_dict(), stream, allow_nan=False)
            raise
        with (output / "native.json").open("x", encoding="utf-8") as stream:
            json.dump(result.to_dict(), stream, allow_nan=False)
