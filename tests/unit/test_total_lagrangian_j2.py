from __future__ import annotations

from dataclasses import replace

import pytest
import numpy as np

from solveur.api import solve_model
from solveur.core.errors import InputValidationError, NonlinearFailureReason, NumericalConvergenceError
from solveur.core.geometric_assembly import build_total_lagrangian_assembly
from solveur.core.model import FiniteElementModel
from solveur.core.nonlinear import NonlinearStaticSolver
from solveur.core.nonlinear.state import NonlinearStateTransaction
from solveur.elements.solid.total_lagrangian_j2 import (
    TotalLagrangianJ2Hex20Element,
    TotalLagrangianJ2Hex8Element,
    TotalLagrangianJ2Tet10Element,
    TotalLagrangianJ2Tet4Element,
)
from solveur.materials.solid import SolidMaterial, VonMisesElastoplasticMaterial
from solveur.verification.robustness_nonlinear_solids import (
    _refinement_model,
    run_finite_kinematic_j2_benchmark,
)


@pytest.mark.parametrize("family,point_count", [("TET4", 1), ("HEX8", 8)])
def test_total_lagrangian_j2_uses_common_newton_and_objective_postprocessing(
    family: str, point_count: int
) -> None:
    model = _refinement_model(family, 1)
    model.analysis = replace(
        model.analysis,
        parameters={
            **model.analysis.parameters,
            "kinematics": "total_lagrangian_j2",
            "load_steps": 3,
        },
    )

    result = solve_model(model, enforce_policy=False)

    assert result.status == "PASS"
    assert result.solver["steps"][-1]["relative_residual"] < 1.0e-7
    assert result.solver["kinematics"] == "total_lagrangian_j2"
    assert result.element_results[0]["type"] == f"{family}_TOTAL_LAGRANGIAN_J2"
    assert len(result.element_results[0]["integration_points"]) == point_count
    assert result.element_results[0]["kinematics"] == "green_lagrange_second_piola"
    assert result.element_results[0]["equivalent_plastic_strain"] > 0.0


@pytest.mark.parametrize("family", ["TET10", "HEX20"])
def test_total_lagrangian_j2_supports_high_order_element_families(
    family: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _high_order_model(family)
    model.analysis = replace(
        model.analysis,
        parameters={**model.analysis.parameters, "kinematics": "total_lagrangian_j2", "load_steps": 3},
    )

    if family == "TET10":
        rollback = NonlinearStateTransaction.rollback
        restored_loads: list[float] = []

        def observe_rollback(transaction: NonlinearStateTransaction) -> None:
            accepted = transaction.accepted_digest
            rollback(transaction)
            assert transaction.trial_state is None
            assert transaction.accepted_digest == accepted
            restored_loads.append(transaction.accepted_state.load_factor)

        with monkeypatch.context() as context:
            context.setattr(NonlinearStateTransaction, "rollback", observe_rollback)
            with pytest.raises(NumericalConvergenceError, match="Invalid TET10 Jacobian .*NONPOSITIVE") as exc:
                solve_model(model, enforce_policy=False)
        assert restored_loads == pytest.approx([2.0 / 3.0])
        assert exc.value.reason is NonlinearFailureReason.INVALID_ELEMENT
        assert exc.value.diagnostics["element_index"] == 0
        assert exc.value.diagnostics["element_type"] == "TET10"

        # Exercise the original first two absolute targets (1/3 and 2/3 N)
        # without requiring the inadmissible 1 N path to succeed.
        model = replace(
            model,
            loads=[replace(load, value=load.value * (2.0 / 3.0)) for load in model.loads],
            analysis=replace(model.analysis, parameters={**model.analysis.parameters, "load_steps": 2}),
        )

    result = solve_model(model, enforce_policy=False)

    assert result.status == "PASS"
    assert result.solver["kinematics"] == "total_lagrangian_j2"
    assert result.element_results[0]["type"] == f"{family}_TOTAL_LAGRANGIAN_J2"
    assert result.element_results[0]["equivalent_plastic_strain"] > 0.0
    assert len(result.element_results[0]["integration_points"]) > 1
    if family == "TET10":
        steps = result.solver["steps"]
        assert [step["load_factor"] for step in steps] == [0.5, 1.0]
        assert all(step["relative_residual"] < 1.0e-7 for step in steps)
        assert len(result.material_states[0]) == 4
        assert all(state["equivalent_plastic_strain"] > 0.0 for state in result.material_states[0])
        assert result.audit is not None
        reactions = next(vector for vector in result.audit.vectors if vector["name"] == "reactions")
        nodal = np.zeros_like(result.displacements)
        for entry in reactions["nonzero_entries"]:
            nodal[entry["index"]] = entry["value"]
        balanced = nodal.reshape(-1, 3).sum(axis=0) + np.array([2.0 / 3.0, 0.0, 0.0])
        np.testing.assert_allclose(balanced, 0.0, atol=1.0e-7)


def test_total_lagrangian_j2_tet10_code_aster_quadrature_reaches_postprocessing() -> None:
    model = _high_order_model("TET10")
    model.analysis = replace(
        model.analysis,
        parameters={
            **model.analysis.parameters,
            "kinematics": "total_lagrangian_j2",
            "tet10_nonlinear_quadrature": "code_aster_5",
        },
    )
    material = VonMisesElastoplasticMaterial(E=1000.0, nu=0.25, yield_stress=5.0, hardening_modulus=100.0)
    with pytest.raises(ValueError, match="positive quadrature weights"):
        TotalLagrangianJ2Tet10Element(material, nonlinear_quadrature="code_aster_5")
    model.analysis = replace(model.analysis, parameters={
        **model.analysis.parameters, "tet10_nonlinear_quadrature": "hammer4",
    })
    model = replace(model, loads=[replace(load, value=1.0e-4) for load in model.loads])

    result = solve_model(model, enforce_policy=False)

    assert result.status == "PASS"
    assert len(result.element_results[0]["integration_points"]) == 4
    assert len(result.material_states[0]) == 4


@pytest.mark.parametrize("family,expected_entries", [("TET10", 900), ("HEX20", 3600)])
def test_high_order_geometric_assembly_uses_bounded_sparse_chunks(
    family: str, expected_entries: int
) -> None:
    model = _high_order_model(family)
    model.analysis = replace(
        model.analysis,
        parameters={**model.analysis.parameters, "nonlinear_assembly_chunk_size": 1},
    )
    assembly = build_total_lagrangian_assembly(model)

    internal, tangent = assembly.assemble(np.zeros(assembly.ndof))

    assert tangent is not None
    assert np.allclose(internal, 0.0)
    assert assembly.assembly_diagnostics() == {
        "sparse_chunk_count": 1,
        "sparse_peak_chunk_entries": expected_entries,
        "sparse_peak_chunk_bytes_estimate": expected_entries * 48,
        "sparse_accumulator_levels": 1,
    }


@pytest.mark.parametrize("family", ["TET10", "HEX20"])
def test_total_lagrangian_j2_high_order_tangent_matches_finite_difference(family: str) -> None:
    material = VonMisesElastoplasticMaterial(
        E=1000.0,
        nu=0.3,
        yield_stress=1.0e6,
        hardening_modulus=10.0,
    )
    if family == "TET10":
        element = TotalLagrangianJ2Tet10Element(material)
        coords = np.vstack(
            [
                _tet4_coords(),
                [(_tet4_coords()[first] + _tet4_coords()[second]) / 2.0 for first, second in ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))],
            ]
        )
    else:
        element = TotalLagrangianJ2Hex20Element(material)
        coords = _hex20_coords()
    displacement = np.zeros(3 * element.node_count)
    displacement[0::3] = 0.02 * coords[:, 0]
    displacement[1::3] = -0.01 * coords[:, 1]
    displacement[2::3] = 0.015 * coords[:, 2]
    committed = [material.initial_state()] * element.integration_point_count
    _, tangent, _ = element.internal_force_tangent_state(coords, displacement, committed)
    step = 1.0e-7
    columns = []
    for column in range(displacement.size):
        plus = displacement.copy()
        minus = displacement.copy()
        plus[column] += step
        minus[column] -= step
        force_plus, _, _ = element.internal_force_tangent_state(coords, plus, committed)
        force_minus, _, _ = element.internal_force_tangent_state(coords, minus, committed)
        columns.append((force_plus - force_minus) / (2.0 * step))

    np.testing.assert_allclose(tangent, np.column_stack(columns), rtol=8.0e-6, atol=2.0e-6)


def test_tet10_tl_retains_strain_and_force_below_identity_resolution() -> None:
    corners = _tet4_coords()
    edges = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
    coords = np.vstack([corners, [(corners[i] + corners[j]) / 2 for i, j in edges]])
    element = TotalLagrangianJ2Tet10Element(SolidMaterial(E=210e9, nu=0.3))
    epsilon = 2.0**-56
    displacement = np.zeros_like(coords)
    displacement[:, 0] = epsilon * coords[:, 0]
    u = displacement.ravel()
    # A uniform axial stretch has exactly E_xx = epsilon + epsilon²/2.
    expected_strain = np.diag([epsilon + 0.5 * epsilon**2, 0.0, 0.0])
    for result in element.integration_point_results(coords, u):
        np.testing.assert_allclose(
            result["green_lagrange_strain"], expected_strain, rtol=1e-14, atol=1e-30,
        )
    _, zero_tangent = element.internal_force_and_tangent(coords, np.zeros_like(u))
    force, _ = element.internal_force_and_tangent(coords, u)
    # Terms beyond the zero-state linear response are O(epsilon²).
    expected_force = zero_tangent @ u
    assert np.linalg.norm(expected_force) > 0
    np.testing.assert_allclose(force, expected_force, rtol=1e-13, atol=1e-20)


def test_tet10_tl_rigid_translation_preserves_local_strain_force_and_tangent() -> None:
    coords = np.asarray(_high_order_model("TET10").nodes)
    element = TotalLagrangianJ2Tet10Element(SolidMaterial(E=210e9, nu=0.3))
    for axial_gradient, translation in (
        (0.0, [0.25, -0.125, 0.5]),
        (2.0**-56, [0.0, -0.125, 0.5]),
    ):
        local = np.zeros_like(coords)
        local[:, 0] = axial_gradient * coords[:, 0]
        translated = (local + translation).ravel()
        reference = local.ravel()
        force, tangent = element.internal_force_and_tangent(coords, reference)
        moved_force, moved_tangent = element.internal_force_and_tangent(coords, translated)
        np.testing.assert_array_equal(moved_force, force)
        np.testing.assert_array_equal(moved_tangent, tangent)
        for original, moved in zip(
            element.integration_point_results(coords, reference),
            element.integration_point_results(coords, translated),
            strict=True,
        ):
            np.testing.assert_array_equal(moved["green_lagrange_strain"], original["green_lagrange_strain"])


@pytest.mark.parametrize("family", ["TET4", "TET10", "HEX8", "HEX20"])
def test_tl_affine_stretch_and_shear_are_invariant_under_translation(family: str) -> None:
    element_type, coords = {
        "TET4": (TotalLagrangianJ2Tet4Element, _tet4_coords()),
        "TET10": (TotalLagrangianJ2Tet10Element, np.asarray(_high_order_model("TET10").nodes)),
        "HEX8": (TotalLagrangianJ2Hex8Element, _hex20_coords()[:8]),
        "HEX20": (TotalLagrangianJ2Hex20Element, _hex20_coords()),
    }[family]
    element = element_type(SolidMaterial(E=1_000.0, nu=0.3))
    stretch, shear = 1 / 16, 1 / 8
    local = np.zeros_like(coords)
    local[:, 0] = stretch * coords[:, 0] + shear * coords[:, 1]
    moved = (local + [0.5, -0.25, 1.0]).ravel()
    shear_strain = (1 + stretch) * shear / 2
    expected_strain = [
        [stretch + stretch**2 / 2, shear_strain, 0.0],
        [shear_strain, shear**2 / 2, 0.0],
        [0.0, 0.0, 0.0],
    ]
    force, tangent = element.internal_force_and_tangent(coords, local.ravel())
    moved_force, moved_tangent = element.internal_force_and_tangent(coords, moved)
    assert np.linalg.norm(force) > 0.0
    np.testing.assert_array_equal(moved_force, force)
    np.testing.assert_array_equal(moved_tangent, tangent)
    for result in element.integration_point_results(coords, moved):
        np.testing.assert_allclose(result["green_lagrange_strain"], expected_strain, atol=1e-14, rtol=0)
        assert result["det_f"] == pytest.approx(1 + stretch, abs=1e-14, rel=0)


def test_total_lagrangian_j2_reuses_reference_geometry_data() -> None:
    material = VonMisesElastoplasticMaterial(
        E=1000.0,
        nu=0.3,
        yield_stress=1.0e6,
        hardening_modulus=10.0,
    )
    element = TotalLagrangianJ2Hex20Element(material)
    coords = _hex20_coords()
    displacement = np.zeros(3 * element.node_count)
    committed = [material.initial_state()] * element.integration_point_count

    element.internal_force_tangent_state(coords, displacement, committed)
    element.internal_force_tangent_state(coords, displacement, committed)

    assert element.reference_geometry_cache_info() == {"hits": 1, "misses": 1}
    changed_coords = coords.copy()
    changed_coords[6, 0] += 1.0e-3
    element.internal_force_tangent_state(changed_coords, displacement, committed)
    assert element.reference_geometry_cache_info() == {"hits": 1, "misses": 2}


def test_total_lagrangian_j2_rejects_modified_newton() -> None:
    model = _refinement_model("TET4", 1)
    model.analysis = replace(
        model.analysis,
        method="modified_newton",
        parameters={**model.analysis.parameters, "kinematics": "total_lagrangian_j2"},
    )

    with pytest.raises(InputValidationError, match="qualified only with Full Newton"):
        solve_model(model, enforce_policy=False)


@pytest.mark.parametrize("family", ["TET4", "TET10", "HEX8", "HEX20"])
def test_total_lagrangian_j2_arc_length_scope_accepts_supported_families(family: str) -> None:
    model = _high_order_model(family) if family in {"TET10", "HEX20"} else _refinement_model(family, 1)
    parameters = {**model.analysis.parameters, "kinematics": "total_lagrangian_j2"}
    model.analysis = replace(model.analysis, method="arc_length", parameters=parameters)

    NonlinearStaticSolver._validate_kinematics_scope(model, parameters)


def test_total_lagrangian_j2_tangent_matches_finite_difference() -> None:
    material = VonMisesElastoplasticMaterial(E=1000.0, nu=0.3, yield_stress=0.02, hardening_modulus=10.0)
    element = TotalLagrangianJ2Tet4Element(material)
    coords = _tet4_coords()
    displacement = [0.0, 0.0, 0.0, 0.03, 0.001, 0.0, 0.001, 0.02, 0.0, 0.0, 0.0, 0.02]
    committed = [material.initial_state()]
    internal, tangent, _ = element.internal_force_tangent_state(coords, displacement, committed)
    finite_difference = []
    step = 1.0e-7
    for column in range(12):
        plus = list(displacement)
        minus = list(displacement)
        plus[column] += step
        minus[column] -= step
        force_plus, _, _ = element.internal_force_tangent_state(coords, plus, committed)
        force_minus, _, _ = element.internal_force_tangent_state(coords, minus, committed)
        finite_difference.append((force_plus - force_minus) / (2.0 * step))

    finite_difference_matrix = np.column_stack(finite_difference)
    np.testing.assert_allclose(tangent, finite_difference_matrix, rtol=2.0e-6, atol=5.0e-7)
    assert np.all(np.isfinite(internal))


@pytest.mark.parametrize("family", ["TET4", "HEX8"])
def test_total_lagrangian_j2_tangent_vectorization_matches_finite_difference(family: str) -> None:
    material = VonMisesElastoplasticMaterial(E=1000.0, nu=0.3, yield_stress=0.02, hardening_modulus=10.0)
    if family == "TET4":
        element = TotalLagrangianJ2Tet4Element(material)
        coords = _tet4_coords()
        displacement = np.asarray([0.0, 0.0, 0.0, 0.03, 0.001, 0.0, 0.001, 0.02, 0.0, 0.0, 0.0, 0.02])
    else:
        element = TotalLagrangianJ2Hex8Element(material)
        coords = np.asarray(
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0],
             [0.0, 0.0, 1.0], [1.0, 0.0, 1.0], [1.0, 1.0, 1.0], [0.0, 1.0, 1.0]]
        )
        displacement = np.zeros(24)
        displacement[0::3] = 0.02 * coords[:, 0]
        displacement[1::3] = 0.01 * coords[:, 1]
        displacement[2::3] = -0.005 * coords[:, 2]
    _, tangent, _ = element.internal_force_tangent_state(
        coords, displacement, [material.initial_state()] * element.integration_point_count
    )
    step = 1.0e-7
    finite_difference = []
    for column in range(displacement.size):
        plus = displacement.copy()
        minus = displacement.copy()
        plus[column] += step
        minus[column] -= step
        force_plus, _, _ = element.internal_force_tangent_state(
            coords, plus, [material.initial_state()] * element.integration_point_count
        )
        force_minus, _, _ = element.internal_force_tangent_state(
            coords, minus, [material.initial_state()] * element.integration_point_count
        )
        finite_difference.append((force_plus - force_minus) / (2.0 * step))

    np.testing.assert_allclose(tangent, np.column_stack(finite_difference), rtol=3.0e-6, atol=8.0e-7)


def test_total_lagrangian_j2_rigid_rotation_has_no_spurious_stress() -> None:
    material = VonMisesElastoplasticMaterial(E=1000.0, nu=0.3, yield_stress=0.02, hardening_modulus=10.0)
    element = TotalLagrangianJ2Tet4Element(material)
    coords = _tet4_coords()
    angle = 0.7
    rotation = np.asarray(
        [[np.cos(angle), -np.sin(angle), 0.0], [np.sin(angle), np.cos(angle), 0.0], [0.0, 0.0, 1.0]]
    )
    displacement = ((rotation @ coords.T).T - coords).ravel()
    internal, _, states = element.internal_force_tangent_state(coords, displacement, [material.initial_state()])

    assert np.linalg.norm(internal) < 1.0e-10
    assert np.max(np.abs(states[0]["stress"])) < 1.0e-10
    assert states[0]["equivalent_plastic_strain"] == 0.0


@pytest.mark.parametrize("families", [("TET4", "HEX8"), ("TET10", "HEX20")])
def test_finite_kinematic_j2_campaign_records_bounded_research_evidence(
    families: tuple[str, ...],
) -> None:
    evidence = run_finite_kinematic_j2_benchmark(families)

    assert evidence["status"] == "PASS_INTERNAL_RESEARCH"
    assert {row["element"] for row in evidence["rows"]} == set(families)
    assert all(row["maximum_relative_residual"] < 1.0e-7 for row in evidence["rows"])
    assert all(row["rigid_rotation_internal_force_norm"] < 1.0e-9 for row in evidence["rows"])
    assert all(row["final_peeq"] > 0.0 for row in evidence["rows"])


def _tet4_coords():
    return np.asarray([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])


def _high_order_model(family: str):
    if family == "TET10":
        corners = _tet4_coords()
        nodes = np.vstack([corners, [(corners[first] + corners[second]) / 2.0 for first, second in ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))]])
        connectivity = list(range(10))
    else:
        nodes = _hex20_coords()
        connectivity = list(range(20))
    fixed = [index for index, node in enumerate(nodes) if np.isclose(node[0], 0.0)]
    loaded = [index for index, node in enumerate(nodes) if np.isclose(node[0], 1.0)]
    return FiniteElementModel.from_raw(
        nodes=nodes.tolist(),
        elements=[{"type": family, "nodes": connectivity, "material": "j2"}],
        materials={"j2": {"type": "von_mises_elastoplastic_3d", "E": 1000.0, "nu": 0.3, "yield_stress": 0.02, "hardening_modulus": 10.0}},
        fixed_dofs=[{"node": index, "dofs": ["UX", "UY", "UZ"]} for index in fixed],
        loads=[{"node": index, "dof": "UX", "value": 1.0 / len(loaded)} for index in loaded],
        analysis={"type": "nonlinear_static", "method": "newton_raphson", "load_steps": 3, "max_iterations": 40, "tolerance": 1.0e-7},
    )


def _hex20_coords() -> np.ndarray:
    corners = np.asarray(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0],
         [0.0, 0.0, 1.0], [1.0, 0.0, 1.0], [1.0, 1.0, 1.0], [0.0, 1.0, 1.0]],
        dtype=float,
    )
    edges = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7))
    return np.vstack([corners, [(corners[first] + corners[second]) / 2.0 for first, second in edges]])
