from solveur.verification.mitc4_harmonic import Mitc4HarmonicModalStudy


def test_mitc4_harmonic_matches_modal_closed_form_and_static_limit() -> None:
    import json
    from pathlib import Path

    import numpy as np
    import pytest
    from solveur.api import load_model, solve_model
    from solveur.core.analyses.mitc4_harmonic_exact import witness_requested
    from solveur.core.errors import NumericalConvergenceError

    # A model assembled from freshly extracted modes does not have the signed
    # identity of the qualified sweep. Preserve its strict refusal.
    ratios = (0.0, 0.5, 0.95, 1.0, 1.05, 1.5, 2.0)
    with pytest.raises(NumericalConvergenceError, match="direct_frequency cannot demonstrate") as rejected:
        Mitc4HarmonicModalStudy(frequency_ratios=ratios).run()
    diagnostics = rejected.value.diagnostics
    assert diagnostics["residual_failure_tolerance"] == 1e-7
    assert diagnostics["relative_residual_upper_bound"] > 1e-7
    assert diagnostics["matvec_roundoff_bound"] > 0

    # Positive witness: only the frozen 8x2 model with the pre-existing
    # exact residual guard and its seven signed, complex reference values.
    folder = Path(__file__).resolve().parents[2] / "qualification/studies/mitc4_harmonic_030_8x2"
    model = load_model(folder / "model.json")
    assert witness_requested(model)
    ref = json.loads((folder / "reference-v2-rayleigh.json").read_bytes())
    assert tuple(ref["ratios"]) == ratios and ref["probes"] == [25]
    result = solve_model(model, enforce_policy=False)
    assert result.solver["dynamic_reduction"]["condensed_drilling_dof_count"] > 0
    assert result.solver["max_residual_norm"] <= 1e-7
    assert result.solver["max_relative_residual_norm"] <= 1e-7
    assert result.solver["linear_execution"]["max_linear_relative_residual_norm"] <= 1e-7
    tip = result.dofs.index(25, "UZ")
    values = np.asarray([response[tip] for response in result.responses])
    expected = np.asarray([complex(*z) for z in ref["full_spectral"]])
    assert len(values) == 7 and np.all(np.isfinite(values))
    assert np.max(np.abs(values/expected - 1)) < 1e-6
    assert abs(values[0]/expected[0] - 1) < 1e-9
    assert ratios[np.argmax(np.abs(values))] == 1.0
    assert -15 <= np.angle(values[1], deg=True) <= 0
    assert -180 <= np.angle(values[-2], deg=True) <= -165
    assert max(abs(np.angle(values/expected, deg=True))) <= 1e-4

    # Independent direct solution on free global DOFs, without condensation.
    from solveur.core.assembly.assembler import GlobalAssembler
    assembler = GlobalAssembler()
    dofs = model.dof_manager()
    k, m, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
    free = np.setdiff1d(np.arange(dofs.ndof), assembler.fixed_indices(model, dofs))
    force = assembler.assemble_loads(model, dofs)[free]
    k, m = [a.toarray()[np.ix_(free, free)] for a in (k, m)]
    probe, = np.flatnonzero(free == tip)
    grid = np.asarray(model.analysis.parameters["frequencies_hz"])
    np.testing.assert_array_equal(grid, ref["frequency_hz"])
    alpha = model.analysis.parameters["rayleigh_alpha"]
    assert alpha == ref["alpha"] and model.analysis.parameters["rayleigh_beta"] == 0.
    def direct(omega, coefficient):
        return np.linalg.solve(k + (1j*omega*coefficient - omega**2)*m, force)[probe]
    comparison = np.array([direct(2*np.pi*f, alpha) for f in grid])
    assert max(abs(values/comparison - 1)) < 1e-6
    assert abs(values[0]/np.linalg.solve(k, force)[probe] - 1) < 1e-9
    w = 2*np.pi*grid[3]
    peaks = [abs(direct(w, 2*zeta*w)) for zeta in (.01, .02, .05)]
    assert peaks[0] > peaks[1] > peaks[2]
