"""Local exact-case HEX20 R4 experiment using one reusable sparse LU.

The entry point is used by the registered R4 harness. Other static entries
keep their existing displacement and reaction representations.
"""

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
from math import sqrt

import numpy as np

from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.model import FiniteElementModel
from solveur.core.solvers.linear import LinearSystemSolver
from solveur.core.solvers.static import LinearStaticSolver
from solveur.experimental.r4_hex20_stiffness import form_r4_stiffness

MODEL = "45733a5c66da4b3a90b91a21e930568f26d7cf44f83f609ff1461040b72d9db3"
LOAD = "522d3e566c79c6ea6a74f83aa03c98cb54a7c95654cf8e443b736d6be63b7298"
FIXED = (0, 1, 2, 9, 10, 11, 12, 13, 14, 21, 22, 23, 27, 28, 29, 30, 31, 32, 45, 46, 47, 51, 52, 53)
FREE = tuple(i for i in range(60) if i not in FIXED)


def checked_array(values, shape, digest):
    array = np.array(values, dtype="<f8", copy=True)
    if array.shape != shape or sha256(array.tobytes()).hexdigest() != digest:
        raise ValueError("R4 frozen operator digest mismatch")
    array.flags.writeable = False
    return array


def qs(values):
    return [Fraction(float(value)) for value in values]


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def norm(values):
    return sqrt(float(dot(values, values)))


def split(values):
    high = [float(value) for value in values]
    low = [float(value - Fraction(word)) for value, word in zip(values, high, strict=True)]
    return {"high": high, "low": low}


def join(parts):
    return [a + b for a, b in zip(qs(parts["high"]), qs(parts["low"]), strict=True)]


def resultant_and_moment(nodes, vector):
    force = [sum(vector[axis::3]) for axis in range(3)]
    mx = my = mz = Fraction()
    for i, (x, y, z) in enumerate(nodes):
        fx, fy, fz = vector[3*i:3*i+3]
        mx += y*fz - z*fy
        my += z*fx - x*fz
        mz += x*fy - y*fx
    return force, [mx, my, mz]


def balance(nodes, forces, reactions):
    external_force, external_moment = resultant_and_moment(nodes, forces)
    support_force, support_moment = resultant_and_moment(nodes, reactions)
    force = [a + b for a, b in zip(external_force, support_force, strict=True)]
    moment = [a + b for a, b in zip(external_moment, support_moment, strict=True)]
    return {
        "external_resultant": list(map(float, external_force)),
        "reaction_resultant": list(map(float, support_force)),
        "force_imbalance": list(map(float, force)),
        "force_balance_relative_error": norm(force) / max(norm(external_force), norm(support_force), 1.0),
        "external_moment_about_origin": list(map(float, external_moment)),
        "reaction_moment_about_origin": list(map(float, support_moment)),
        "moment_imbalance_about_origin": list(map(float, moment)),
        "moment_balance_relative_error": norm(moment) / max(norm(external_moment), norm(support_moment), 1.0),
    }


class _R4Assembler(GlobalAssembler):
    """Use exact formation at the local kernel of the normal sparse assembly."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.local_stiffness = None
        self.global_stiffness = None
        self.loads = None

    def _element_stiffness(self, element, entry):
        if self.local_stiffness is not None or entry.global_dofs.tolist() != list(range(60)):
            raise ValueError("Unexpected R4 local stiffness evaluation or DOF mapping")
        self.local_stiffness = form_r4_stiffness(element, entry.coordinates)
        return self.local_stiffness

    def assemble_stiffness(self, model, dofs, *, plan=None):
        if model is not self.model or self.global_stiffness is not None:
            raise ValueError("Unexpected R4 stiffness assembly")
        matrix = super().assemble_stiffness(model, dofs, plan=plan)
        dense = matrix.toarray()
        if (self.local_stiffness is None or dense.shape != (60, 60)
                or dense.tobytes() != self.local_stiffness.tobytes()):
            raise ValueError("R4 global stiffness differs from the generated block")
        dense.flags.writeable = False
        self.global_stiffness = dense
        return matrix

    def assemble_loads(self, model, dofs):
        if model is not self.model or self.loads is not None:
            raise ValueError("Unexpected R4 load assembly")
        loads = super().assemble_loads(model, dofs)
        self.loads = checked_array(loads, (60,), LOAD)
        return loads

    def fixed_indices(self, model, dofs):
        fixed = super().fixed_indices(model, dofs)
        if model is not self.model or tuple(fixed) != FIXED:
            raise ValueError("Unexpected R4 supports")
        return fixed


class _CorrectedLinearSolver(LinearSystemSolver):
    def __init__(self, assembler):
        self.assembler = assembler
        self.state = None

    def solve(self, matrix, rhs, *, method, parameters=None):
        if self.assembler.global_stiffness is None or self.assembler.loads is None:
            raise ValueError("R4 refinement requires the assembled stiffness and loads")
        expected = self.assembler.global_stiffness[np.ix_(FREE, FREE)]
        if (self.state is not None or not isinstance(method, str) or method.lower() != "direct"
                or parameters or matrix.shape != (36, 36) or matrix.nnz != 1200
                or not np.array_equal(matrix.toarray(), expected)
                or not np.array_equal(rhs, self.assembler.loads[list(FREE)])):
            raise ValueError("Unexpected reduced R4 solve")
        factors = self.factorize(matrix, parameters=parameters)
        initial, _ = factors.solve(rhs)
        exact_initial = qs(initial)
        residual = [force - dot(qs(row), exact_initial)
                    for row, force in zip(expected, qs(rhs), strict=True)]
        correction_rhs = np.asarray(list(map(float, residual)))
        correction, info = factors.solve(correction_rhs)
        if factors.factorization_count != 1 or factors.solve_count != 2:
            raise RuntimeError("Unexpected R4 factorization or substitution count")
        corrected = [a + b for a, b in zip(exact_initial, qs(correction), strict=True)]
        full = [Fraction()] * 60
        for index, value in zip(FREE, corrected, strict=True):
            full[index] = value
        self.state = {
            "schema": "qf-r4-two-word-v1",
            "factorization_count": factors.factorization_count,
            "correction_steps": factors.solve_count - 1,
            "initial_free_m": initial.tolist(),
            "correction_rhs_N": correction_rhs.tolist(),
            "correction_free_m": correction.tolist(),
            "U_m": split(full),
        }
        returned = np.asarray(self.state["U_m"]["high"])[list(FREE)]
        rounded_residual, relative = self._validated_residual_metrics(
            matrix, rhs, returned, "splu_reuse", parameters or {},
        )
        info = replace(
            info, residual_norm=rounded_residual, relative_residual_norm=relative,
            residual_history=[rounded_residual], initial_residual_norm=norm(qs(rhs)),
            direct_refinement_iterations=1,
        )
        return returned, info


def summarize(stiffness, loads, nodes, state, binary64_equilibrium):
    """Build the public equilibrium from the serializable displacement and reaction words."""
    forces = qs(loads)
    u = join(state["U_m"])
    internal = [dot(qs(row), u) for row in stiffness]
    residual = [value - force for value, force in zip(internal, forces, strict=True)]
    exact_reactions = [value if index in FIXED else Fraction() for index, value in enumerate(residual)]
    reactions = split(exact_reactions)
    expanded_reactions = join(reactions)
    free_residual = norm([residual[i] for i in FREE])
    energy = dot(u, internal) / 2
    work = dot(u, forces)
    summary = {
        "sign_convention": binary64_equilibrium["sign_convention"],
        "load_factor": binary64_equilibrium["load_factor"],
        "free_residual_norm": free_residual,
        "free_relative_residual": free_residual / max(norm([forces[i] for i in FREE]), 1.0),
        "fixed_reaction_norm": norm(expanded_reactions),
        "ground_spring_reaction_norm": 0.0,
        "external_load_norm": norm(forces),
        "internal_force_norm": norm(internal),
        "displacement_norm": norm(u),
        "external_work_at_final_load": float(work),
        "secant_internal_energy": float(energy),
        "linear_energy_identity_relative_error": float(abs(work - 2*energy) / max(abs(work), 1)),
        **balance(nodes, forces, expanded_reactions),
        "reactions": [{**row, "value": reactions["high"][row["index"]]}
                      for row in binary64_equilibrium["reactions"]],
        "precision": "binary64_high_plus_low",
    }
    one_word_u = qs(state["U_m"]["high"])
    rounded_reactions = [dot(qs(stiffness[i]), one_word_u) - forces[i] if i in FIXED else Fraction()
                         for i in range(60)]
    return {
        **state,
        "R_N": reactions,
        "equilibrium": summary,
        "binary64_equilibrium": deepcopy(binary64_equilibrium),
        "rounded_u_operator_balance": balance(nodes, forces, rounded_reactions),
        "rounded_reaction_balance": balance(nodes, forces, qs(reactions["high"])),
    }


class R4TwoWordSolver(LinearStaticSolver):
    """Build a solver and model bound to the exact frozen R4 input and operators."""

    def __init__(self, inputs):
        canonical = json.dumps(inputs, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
        if sha256(canonical).hexdigest() != MODEL:
            raise ValueError("R4 model or support digest mismatch")
        super().__init__()
        self.model = FiniteElementModel.from_raw(**inputs)
        self._nodes = [qs(node) for node in inputs["nodes"]]
        self.assembler = _R4Assembler(self.model)
        self.linear_solver = _CorrectedLinearSolver(self.assembler)

    def solve(self, model, *, detail_level="full", telemetry=None):
        if model is not self.model or detail_level != "full" or self.linear_solver.state is not None:
            raise ValueError("The refinement candidate expects one exact detailed R4 call")
        result = super().solve(model, detail_level=detail_level, telemetry=telemetry)
        state = self.linear_solver.state
        if state is None or result.displacements.tolist() != state["U_m"]["high"]:
            raise RuntimeError("The R4 returned displacement differs from the corrected state")
        record = summarize(
            self.assembler.global_stiffness, self.assembler.loads, self._nodes, state, result.audit.equilibrium,
        )
        result.audit.equilibrium.clear()
        result.audit.equilibrium.update(record["equilibrium"])
        result.solver["r4_two_word"] = record
        return result
