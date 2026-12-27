"""Multi-element modal, Newmark and harmonic benchmark."""

from __future__ import annotations

import copy
import hashlib
import math
from time import perf_counter

import numpy as np

from solveur.benchmarks.gmsh_factory import BenchmarkMeshFactory
from solveur.benchmarks.support import BenchmarkContext, run_status, upper_check
from solveur.benchmarks.types import BenchmarkRun
from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.errors import NumericalConvergenceError
from solveur.core.qualification import enforce_qualification_policy
from solveur.core.router import AnalysisRouter
from solveur.io.json_writer import JsonResultWriter


def run_dynamic_cantilever(context: BenchmarkContext) -> BenchmarkRun:
    """Exercise three vibration solvers on the same meshed cantilever."""
    length, width, height = 4.0, 0.5, 0.5
    young, poisson, density = 210.0e9, 0.3, 7800.0
    mesh = BenchmarkMeshFactory().box_tetra(
        context.root / "dynamic_cantilever_tet4.msh",
        length=length,
        width=width,
        height=height,
        mesh_size=0.48,
    )
    setup = {
        "schema_version": 1,
        "mesh_scale_to_m": 1.0,
        "units": {"system": "SI"},
        "verification_profile": context.profile,
        "analysis": {"type": "linear_static", "method": "direct"},
        "materials": {"steel": {"type": "isotropic_3d", "E": young, "nu": poisson, "density": density}},
        "groups": [
            {
                "name": "domain",
                "dimension": 3,
                "actions": [{"type": "elements", "element_type": "TET4", "material": "steel"}],
            },
            {
                "name": "x_min",
                "dimension": 2,
                "actions": [{"type": "fixed_dofs", "dofs": ["UX", "UY", "UZ"]}],
            },
            {
                "name": "x_max",
                "dimension": 2,
                "actions": [{"type": "surface_traction", "value": [0.0, 0.0, -4000.0]}],
            },
        ],
    }
    model, static_result, files = context.import_and_solve(mesh, setup, prefix="static")
    modal_model = copy.deepcopy(model)
    modal_model.analysis = AnalysisSettings.from_raw(
        {"type": "modal", "method": "eigsh", "modes": 3, "arpack_tolerance": 1.0e-11}
    )
    modal = enforce_qualification_policy(AnalysisRouter().solve(modal_model), modal_model)
    modal_path = context.root / "modal.json"
    JsonResultWriter().write(modal, modal_path)
    files["modal_result"] = modal_path.name
    modal_data = modal.to_dict()
    frequency = float(modal_data["modes"][0]["frequency_hz"])
    modal_residual = max(float(value) for value in modal_data["solver"]["relative_residuals"])

    dynamic_model = copy.deepcopy(model)
    first_mode = np.asarray(modal.modes[:, 0], dtype=float)
    amplitude = 1.0e-4 / max(float(np.max(np.abs(first_mode))), 1.0e-30)
    period = 1.0 / frequency
    dt = period / 80.0
    dynamic_model.analysis = AnalysisSettings.from_raw(
        {
            "type": "transient_dynamic",
            "method": "newmark",
            "time_step": dt,
            "steps": 240,
            "newmark_beta": 0.25,
            "newmark_gamma": 0.5,
            "load_factors": [0.0],
            "initial_displacements": _initial_entries(dynamic_model, first_mode * amplitude),
        }
    )
    dynamic = enforce_qualification_policy(AnalysisRouter().solve(dynamic_model), dynamic_model)
    dynamic_path = context.root / "newmark.json"
    JsonResultWriter().write(dynamic, dynamic_path)
    files["newmark_result"] = dynamic_path.name
    history = dynamic.to_dict()["solver"]["time_history"]
    energy_drift = max(abs(float(row["relative_energy_drift"])) for row in history)

    harmonic_model = copy.deepcopy(model)
    frequencies = [0.0, 0.5 * frequency, 0.85 * frequency, frequency, 1.15 * frequency, 1.5 * frequency]
    damping_ratio = 0.01
    harmonic_model.analysis = AnalysisSettings.from_raw(
        {
            "type": "harmonic_response",
            "method": "direct_frequency",
            "frequencies_hz": frequencies,
            "rayleigh_alpha": 2.0 * damping_ratio * 2.0 * math.pi * frequency,
            "rayleigh_beta": 0.0,
        }
    )
    harmonic = enforce_qualification_policy(_solve_harmonic(harmonic_model, frequency), harmonic_model)
    harmonic_path = context.root / "harmonic.json"
    JsonResultWriter().write(harmonic, harmonic_path)
    files["harmonic_result"] = harmonic_path.name
    zero_hz_error = float(
        np.linalg.norm(np.asarray(harmonic.responses[0]).real - static_result.displacements)
        / max(np.linalg.norm(static_result.displacements), 1.0e-30)
    )
    tip_node = int(np.argmax(model.nodes[:, 0]))
    tip_dof = harmonic.dofs.index(tip_node, "UZ")
    amplitudes = [abs(response[tip_dof]) for response in harmonic.responses]
    peak_index = int(np.argmax(amplitudes))
    inertia = width * height**3 / 12.0
    area = width * height
    analytical_frequency = 1.875104068711961**2 / (2.0 * math.pi * length**2) * math.sqrt(
        young * inertia / (density * area)
    )
    criteria = context.descriptor.criteria
    checks = [
        upper_check("modal-residual", modal_residual, criteria["modal_residual_max"]),
        upper_check("newmark-energy", energy_drift, criteria["energy_drift_max"]),
        upper_check("harmonic-zero-hz", zero_hz_error, criteria["zero_hz_error_max"]),
    ]
    # Finalize writes the summary before hashing it. Include both paths from the start.
    files.update(summary="benchmark_summary.json", manifest="benchmark_manifest.json")
    return context.finalize(
        BenchmarkRun(
            context.descriptor,
            run_status(checks),
            {
                "first_frequency_hz": frequency,
                "analytical_beam_frequency_hz": analytical_frequency,
                "frequency_relative_error": abs((frequency - analytical_frequency) / analytical_frequency),
                "modal_max_relative_residual": modal_residual,
                "mass_orthogonality_error": modal_data["solver"]["mass_orthogonality_error"],
                "newmark_time_step": dt,
                "newmark_max_energy_drift": energy_drift,
                "harmonic_frequencies_hz": frequencies,
                "harmonic_tip_amplitudes": [float(value) for value in amplitudes],
                "harmonic_peak_frequency_hz": frequencies[peak_index],
                "harmonic_zero_hz_relative_error": zero_hz_error,
            },
            checks,
            files,
        )
    )


def _initial_entries(model: object, values: np.ndarray) -> list[dict[str, object]]:
    dofs = model.dof_manager()
    entries: list[dict[str, object]] = []
    for node, names in dofs.node_dofs.items():
        for name in names:
            value = float(values[dofs.index(node, name)])
            if abs(value) > 1.0e-18:
                entries.append({"node": node, "dof": name, "value": value})
    return entries


class _CantileverSweep:
    """Second evaluation of the guard on the six prescribed TET4 systems only."""

    def __init__(self, model, frequency):
        from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
        from solveur.core.assembly.assembler import GlobalAssembler
        from solveur.core.solvers.linear import LinearSystemSolver

        self.grid = frequency * np.array([0., .5, .85, 1., 1.15, 1.5])
        self.alpha = 2. * .01 * 2. * math.pi * frequency
        if (not math.isclose(frequency, 38.31072444077672, rel_tol=1e-9)
                or (model.analysis.type, model.analysis.method) != ("harmonic_response", "direct_frequency")
                or set(model.analysis.parameters) != {"frequencies_hz", "rayleigh_alpha", "rayleigh_beta"}
                or model.analysis.parameters.get("rayleigh_beta") != 0.
                or model.analysis.parameters.get("rayleigh_alpha") != self.alpha
                or not np.array_equal(model.analysis.parameters.get("frequencies_hz"), self.grid)):
            raise NumericalConvergenceError("Unexpected cantilever excitation or damping.")
        assembler = GlobalAssembler()
        dofs = model.dof_manager()
        fixed = assembler.fixed_indices(model, dofs)
        k, m, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
        reducer = DynamicDofReducer.from_system(model, dofs, m, k, fixed)
        self.k, self.m = reducer.stiffness, reducer.mass
        # Entries that cancel to zero need not have identical storage on two
        # BLAS builds. Bind this evaluation to the actual clamped systems.
        free = np.setdiff1d(np.arange(dofs.ndof), fixed)
        self.operators = {}
        for label, operator, full, limit in (("K", self.k, k, 9 * 750), ("M", self.m, m, 3 * 750)):
            if (operator.shape != (240, 240) or operator.nnz > limit or operator.dtype != np.float64
                    or not np.isfinite(operator.data).all() or reducer.massless.size
                    or (operator != full[free][:, free]).nnz):
                raise NumericalConvergenceError("Inconsistent TET4 cantilever reduction.")
            dense = operator.toarray()
            if np.linalg.norm(dense - dense.T) > 1e-12 * np.linalg.norm(dense):
                raise NumericalConvergenceError("Asymmetric TET4 cantilever operator.")
            try:
                np.linalg.cholesky((dense + dense.T) * .5)
            except np.linalg.LinAlgError as error:
                raise NumericalConvergenceError("Nonpositive clamped cantilever operator.") from error
            self.operators[label] = dict(nnz=int(operator.nnz), sha256=hashlib.sha256(dense.tobytes()).hexdigest())
        self.load = reducer.reduce_load(assembler.assemble_loads(model, dofs))
        # Verify the prescribed uniform traction independently on the end triangles.
        expected_load = np.zeros(dofs.ndof)
        for element in model.elements:
            face = [node for node in element.nodes if model.nodes[node, 0] == 4.]
            if len(face) == 3:
                a, b, c = model.nodes[face]
                area = np.linalg.norm(np.cross(b - a, c - a)) / 2.
                for node in face:
                    expected_load[dofs.index(node, "UZ")] -= 4000. * area / 3.
        if (not math.isclose(float(expected_load.sum()), -1000., rel_tol=1e-13)
                or not np.allclose(self.load, reducer.reduce_load(expected_load), atol=0., rtol=1e-13)):
            raise NumericalConvergenceError("Unexpected TET4 cantilever load.")
        self.solver = LinearSystemSolver()
        self.guards = []

    def solve_complex(self, matrix, rhs, *, parameters):
        from solveur.core.solvers.exact_residual import exact_complex_residual

        index = len(self.guards)
        if index >= len(self.grid):
            raise NumericalConvergenceError("Cantilever sweep budget exhausted.")
        omega = 2. * math.pi * self.grid[index]
        expected = self.k + (1j * omega) * (self.alpha * self.m) - omega**2 * self.m
        if (matrix.shape != (240, 240) or matrix.nnz > 12 * 750 or (matrix != expected).nnz
                or not np.array_equal(rhs, self.load)):
            raise NumericalConvergenceError("Unexpected cantilever dynamic system.")

        def check(a, b, x, limit):
            if limit != 1e-7:
                raise ValueError("Unexpected cantilever residual tolerance")
            return exact_complex_residual(a, b, x, limit, deadline=perf_counter() + 5.)

        return self.solver.solve_complex(
            matrix, rhs, parameters=parameters, exact_residual_check=check, guard_observer=self.guards.append,
        )


def _solve_harmonic(model, frequency):
    from solveur.core.analyses.harmonic import HarmonicResponseSolver

    try:
        return AnalysisRouter().solve(model)
    except NumericalConvergenceError as error:
        # Only a conservative upper bound may trigger a second evaluation.
        prior = error.diagnostics
        if not (prior.get("residual_failure_tolerance") == 1e-7
                and 0 <= prior.get("relative_residual", math.inf) <= 1e-7
                and 1e-7 < prior.get("relative_residual_upper_bound", 0.) < math.inf):
            raise
    sweep = _CantileverSweep(model, frequency)
    solver = HarmonicResponseSolver()
    solver.linear_solver = sweep
    result = solver.solve(model)
    if len(sweep.guards) != 6:
        raise NumericalConvergenceError("Incomplete cantilever sweep.")
    result.solver["cantilever_residual_checks"] = dict(
        initial=prior, operators=sweep.operators, points=sweep.guards,
    )
    return result
