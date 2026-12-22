"""Observe the installed static direct path for one call in an isolated child."""
from contextlib import contextmanager
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
from solveur.core.constraints import ConstraintReduction
from solveur.core.solvers import linear


def digest(path):
    with Path(path).open("rb") as stream:
        return sha256_stream(stream)


def sha256_stream(stream):
    from hashlib import file_digest
    return file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


class Capture:
    def __init__(self):
        self.arrays = {}
        self.record = {"guards": [], "refinement_history": [], "reductions": []}

    def array(self, key, value):
        self.arrays[key] = np.array(value, copy=True)

    def csr(self, prefix, matrix):
        if matrix.format != "csr":
            raise ValueError(f"{prefix} is not CSR")
        for field in ("data", "indices", "indptr", "shape"):
            self.array(f"{prefix}_{field}", getattr(matrix, field))

    @contextmanager
    def observe(self):
        solver = linear.LinearSystemSolver
        original_guard = solver._validated_residual_metrics
        original_reduction = ConstraintReduction.from_system
        original_raw = solver._raw_residual_metrics
        original_backend = linear.select_backend
        self.record["backends"] = []

        def observe_backend(*args, **kwargs):
            result = original_backend(*args, **kwargs)
            self.record["backends"].append(result.selected)
            return result

        def observe_reduction(cls, dofs, stiffness, loads, constraints, fixed):
            result = original_reduction(dofs, stiffness, loads, constraints, fixed)
            self.record["reductions"].append({
                "dofs": sorted((dofs.index(node, name), node, name)
                               for node, names in dofs.node_dofs.items() for name in names),
                "constraints": [asdict(constraint) for constraint in constraints],
                "diagnostics": result.diagnostics,
            })
            self.reduced_matrix = result.matrix
            self.reduced_rhs = result.rhs
            self.csr("K", stiffness)
            self.csr("T", result.transform)
            for key, value in (("force", loads), ("fixed", fixed),
                               ("independent", result.independent), ("offset", result.offset)):
                self.array(key, value)
            return result

        def observe_guard(matrix, rhs, solution, method, parameters, **kwargs):
            self.csr("A", matrix)
            self.array("b", rhs)
            self.array("x", solution)
            self.record["guard_inputs"] = {
                "method": method, "parameters": dict(parameters),
                "threshold": parameters.get("residual_failure_tolerance", 1e-7),
                "steps": parameters.get("experimental_direct_refinement_steps", 0),
                "same_reduction_objects": (matrix is getattr(self, "reduced_matrix", None)
                                           and rhs is getattr(self, "reduced_rhs", None)),
                "csr_order": "as supplied; no sorting, coalescing or conversion",
            }
            previous = kwargs.get("guard_observer")

            def guard_event(event):
                self.record["guards"].append(dict(event))
                if previous is not None:
                    previous(event)

            kwargs["guard_observer"] = guard_event
            return original_guard(matrix, rhs, solution, method, parameters, **kwargs)

        def observe_raw(matrix, rhs, solution):
            residual, ratio = original_raw(matrix, rhs, solution)
            history = self.record["refinement_history"]
            self.array(f"refinement_x_{len(history)}", solution)
            history.append({"corrections": len(history), "norm": residual, "ratio": ratio})
            return residual, ratio

        with (patch.object(ConstraintReduction, "from_system", classmethod(observe_reduction)),
              patch.object(solver, "_validated_residual_metrics", staticmethod(observe_guard)),
              patch.object(solver, "_raw_residual_metrics", staticmethod(observe_raw)),
              patch.object(linear, "select_backend", observe_backend)):
            yield

    def save(self, output, error=None):
        if error is not None:
            self.record["exception"] = {
                "type": f"{type(error).__module__}.{type(error).__qualname__}",
                "message": str(error),
                "diagnostics": getattr(error, "diagnostics", None),
            }
        operands = output / "operands.npz"
        np.savez_compressed(operands, **self.arrays)
        self.record["operands_sha256"] = digest(operands)
        self.record["arrays"] = {name: {"dtype": value.dtype.str, "shape": list(value.shape)}
                                  for name, value in self.arrays.items()}
        write_json(output / "guard.json", self.record)
