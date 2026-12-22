"""Exercise the future capture and exception paths on archived pairs; physical solve is replaced."""
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix
from solveur.core.errors import ModalResidualValidationError
from research.shell_modal_030 import assess_trial, monitored_case


def exercise(path):
    with np.load(path, allow_pickle=False) as archive, tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "synthetic"
        k, m = csr_matrix(archive["K_r"]), csr_matrix(archive["M_r"])
        values, modes = archive["runtime_eigenvalues"], archive["runtime_modes"]
        expanded = np.zeros((510,4))
        expanded[archive["reduced_global_dof_indices"]] = modes
        diagnostics = {"reason":"dimension_budget"}
        err = ModalResidualValidationError("synthetic stop", validation_status="INCONCLUSIVE", diagnostics=diagnostics,
                 computed_result={"method":"eigh","analysis":"modal","eigenvalues":values,
                                  "frequencies_hz":np.sqrt(values)/(2*np.pi),"modes":expanded})

        def no_refinement(k, m, values, modes, *, iterations):
            return {"values":values, "vectors":modes,"iterations_performed":iterations}

        def no_solve(model):
            monitored_case.modal._refine_eigenpairs(k,m,values,modes,iterations=1)
            raise err

        with patch.dict(os.environ, {"QF_MONITORED_CASE":monitored_case.CASE,"QF_MONITORED_OUTPUT":str(target)}), \
                patch.object(monitored_case, "solve_model", no_solve), \
                patch.object(monitored_case.modal, "_refine_eigenpairs", no_refinement):
            try:
                monitored_case.test_mitc4_modal_refine1()
            except ModalResidualValidationError as caught:
                assert caught is err
            else:
                raise AssertionError("original rejection was swallowed")
        with patch("sys.argv",["assess_trial","--trial-directory",str(target)]):
            assess_trial.main()
            native_path = target / "native.json"
            edited = json.loads(native_path.read_text())
            edited["computed_result"]["modes"][32][0] += 1
            native_path.write_text(json.dumps(edited))
            try:
                assess_trial.main()
            except AssertionError:
                print("Synthetic native mismatch rejected; original stop was propagated.")
            else:
                raise AssertionError("native mismatch was accepted")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operators",type=Path)
    exercise(parser.parse_args().operators)
