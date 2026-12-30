"""Independent static equilibrium oracles for affine kinematics, in SI units."""

from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.api.public import save_result, solve_model
from solveur.core.audit import static_equilibrium_summary
from solveur.core.audit_checks import _equilibrium_checks
from solveur.core.constraints import (
    ConstraintReduction,
    ConstraintTerm,
    LinearConstraint,
    recover_constraint_forces,
    validate_constraint_definitions,
)
from solveur.core.dofs import DofManager
from solveur.core.solver import LinearStaticSolver
from solveur.io.json_reader import JsonModelReader

_AXES = ["UX", "UY", "UZ", "RX", "RY", "RZ"]


def _term(node, coefficient, dof="UX"):
    return {"node": node, "dof": dof, "coefficient": coefficient}


def _bars(*, ratio=2.0, offset=1.0e-4, height=0.2, scale=1.0, reverse=False, rotate=False, shift=0.0):
    # The two axial modes are the only unfixed coordinates before condensation.
    axial = "UY" if rotate else "UX"
    points = [[x, y + shift, 0.0] for y in (0.0, height) for x in (0.0, 1.0)]
    if height == 0.0:
        # Distinct collinear spans, without coincident nodes.
        for point in points[2:]:
            point[0] += 2.0
    if rotate:
        points = [[-y, x, z] for x, y, z in points]
    terms = [_term(3, scale, axial), _term(1, -ratio * scale, axial)]
    return JsonModelReader().from_dict({
        "analysis": "linear_static",
        "units": {"system": "SI"},
        "nodes": points,
        "elements": [{"type": "BEAM2", "nodes": [i, i + 1], "material": tag}
                     for i, tag in ((0, "a"), (2, "b"))],
        "materials": {
            tag: {"type": "beam_isotropic", "E": 2.0e11, "nu": 0.3, "A": area,
                  "Iy": 1.0e-10, "Iz": 1.0e-10, "J": 2.0e-10, "reference_vector": [0., 0., 1.]}
            for tag, area in (("a", 1.0e-5), ("b", 1.5e-5))
        },
        "fixed_dofs": [{"node": i, "dofs": [d for d in _AXES if i % 2 == 0 or d != axial]}
                       for i in range(4)],
        "loads": [{"node": 1, "dof": axial, "value": 100.0}, {"node": 3, "dof": axial, "value": 200.0}],
        "multipoint_constraints": [{"terms": terms[::-1] if reverse else terms, "value": scale * offset}],
    })


def _check_balance(result):
    eq = result.audit.equilibrium
    for name in ("force_balance_relative_error", "moment_balance_relative_error",
                 "linear_energy_identity_relative_error", "free_relative_residual"):
        assert eq[name] < 1.0e-11, (name, eq[name])
    assert eq["constraint_forces"]["equilibrium_relative_error"] < 1.0e-11
    checks = {c.name: c.status for c in result.audit.checks}
    for key in ("global_force_balance", "global_moment_balance", "linear_energy_identity",
                "constraint_compatibility", "constraint_force_closure"):
        assert checks["equilibrium:" + key] == "PASS"
    return eq


def test_affine_beams_and_public_json(tmp_path):
    result = LinearStaticSolver().solve(_bars())
    u = [result.displacements[result.dofs.index(i, "UX")] for i in (1, 3)]
    np.testing.assert_allclose(u, [-1 / 140000, 3 / 35000], rtol=0, atol=1e-16)
    eq = _check_balance(result)
    assert eq["reaction_resultant"] == pytest.approx([-1700 / 7, 0, 0], abs=1e-10)
    assert eq["kinematic_resultant"] == pytest.approx([-400 / 7, 0, 0], abs=1e-10)
    assert eq["kinematic_moment_about_origin"] == pytest.approx([0, 0, -80 / 7], abs=1e-10)
    assert eq["external_work_at_final_load"] == pytest.approx(23 / 1400, abs=1e-14)
    assert eq["kinematic_final_product"] == pytest.approx(1 / 175, abs=1e-14)
    assert eq["secant_internal_energy"] == pytest.approx(31 / 2800, abs=1e-14)
    assert eq["total_external_final_product"] == pytest.approx(31 / 1400, abs=1e-14)
    save_result(result, tmp_path / "out.json")
    saved = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    for data in [saved["audit"], *(result.audit.to_dict(detail=d) for d in ("summary", "diagnostic", "values"))]:
        for k in ("kinematic_final_product", "kinematic_resultant", "kinematic_moment_about_origin",
                  "total_external_final_product", "force_imbalance", "moment_imbalance_about_origin"):
            assert data["equilibrium"][k] == eq[k]


def test_homogeneous_nonunit_ratio_and_pure_couple():
    eq = _check_balance(LinearStaticSolver().solve(_bars(offset=0.0)))
    assert eq["kinematic_resultant"][0] == pytest.approx(-100 / 7, abs=1e-10)
    assert eq["kinematic_moment_about_origin"][2] == pytest.approx(-20 / 7, abs=1e-10)
    assert eq["kinematic_final_product"] == 0.0
    couple = _check_balance(LinearStaticSolver().solve(_bars(offset=0.0, ratio=1.0)))
    assert couple["kinematic_resultant"] == pytest.approx([0, 0, 0], abs=1e-11)
    assert couple["kinematic_moment_about_origin"][2] == pytest.approx(4.0, abs=1e-11)


def test_affine_energy_only_and_zero_multiplier():
    eq = _check_balance(LinearStaticSolver().solve(_bars(ratio=1.0, height=0.0)))
    assert eq["kinematic_resultant"] == pytest.approx([0, 0, 0], abs=1e-11)
    assert eq["kinematic_final_product"] == pytest.approx(0.01, abs=1e-14)
    idle = _check_balance(LinearStaticSolver().solve(_bars(offset=-1 / 30000)))
    assert idle["kinematic_final_product"] == pytest.approx(0, abs=1e-14)


def test_signed_row_scaling_and_pivot_exchange():
    for scale, reverse in ((-1.0e-20, False), (1.0e20, True)):
        result = LinearStaticSolver().solve(_bars(scale=scale, reverse=reverse))
        assert result.displacements[result.dofs.index(1, "UX")] == pytest.approx(-1 / 140000, abs=1e-16)
        eq = _check_balance(result)
        assert eq["kinematic_resultant"][0] == pytest.approx(-400 / 7, abs=1e-10)
        assert eq["kinematic_final_product"] == pytest.approx(1 / 175, abs=1e-14)
        # Even with normalized recovery, report multipliers in the original equation units.
        row = next(m for m in eq["constraint_forces"]["largest_multipliers"] if m["kind"] == "kinematic")
        assert scale * row["multiplier"] == pytest.approx(-400 / 7, abs=1e-10)


def test_change_of_origin_and_rotation():
    # A shift by +3 in Y followed by a 90 degree rotation about Z.
    eq = _check_balance(solve_model(_bars(rotate=True, shift=3.0)))
    assert eq["kinematic_resultant"] == pytest.approx([0, -400 / 7, 0], abs=1e-10)
    assert eq["kinematic_moment_about_origin"] == pytest.approx([0, 0, (-80 + 1200) / 7], abs=1e-10)
    assert eq["kinematic_final_product"] == pytest.approx(1 / 175, abs=1e-14)


def test_imposed_offset_on_fixed_master_and_ground_springs():
    # The first relation prescribes u1 = 0.1 via u0 = 0. The independent spring keeps a free DOF.
    model = JsonModelReader().from_dict({
        "nodes": [[0., 0., 0.], [1., 0.2, 0.], [2., 0., 0.]],
        "elements": [], "materials": {},
        "springs": [{"node_a": n, "dofs": ["UX"], "stiffness": k}
                    for n, k in enumerate((10., 2000., 100.))],
        "fixed_dofs": [{"node": 0, "dofs": ["UX"]}],
        "loads": [{"node": n, "dof": "UX", "value": f} for n, f in enumerate((4., 10., 5.))],
        "multipoint_constraints": [{"terms": [_term(1, 1.), _term(0, -1.)], "value": 0.1}],
    })
    result = LinearStaticSolver().solve(model)
    np.testing.assert_allclose(result.displacements, [0., 0.1, 0.05], rtol=0, atol=1e-14)
    eq = _check_balance(result)
    assert eq["reactions"][0]["value"] == pytest.approx(186., abs=1e-10)
    assert eq["kinematic_final_product"] == pytest.approx(19., abs=1e-12)
    assert eq["kinematic_moment_about_origin"][2] == pytest.approx(-38., abs=1e-11)
    assert eq["total_external_final_product"] == pytest.approx(20.25, abs=1e-12)


def test_eccentric_weighted_rbe3_transfers_a_couple():
    model = JsonModelReader().from_dict({
        "nodes": [[0., 1., 0.], [1., 0., 0.], [2., 2., 0.]],
        "elements": [], "materials": {},
        "springs": [{"node_a": n, "dofs": ["UX"], "stiffness": 1000.} for n in (1, 2)],
        "loads": [{"node": 0, "dof": "UX", "value": 30.}],
        "rbe3": [{"reference": 0, "independents": [{"node": 1, "weight": 2.}, {"node": 2, "weight": 1.}],
                  "dofs": ["UX"], "mode": "weighted"}],
    })
    result = LinearStaticSolver().solve(model)
    eq = _check_balance(result)
    assert eq["kinematic_resultant"] == pytest.approx([0, 0, 0], abs=1e-11)
    assert eq["kinematic_moment_about_origin"] == pytest.approx([0, 0, 10.], abs=1e-11)
    assert eq["kinematic_final_product"] == 0.0


def _row(i, j, a, d, scale=1.0):
    return LinearConstraint(
        (ConstraintTerm(i, "UX", scale), ConstraintTerm(j, "UX", -a * scale)),
        value=d * scale,
    )


def test_inconsistent_solution_is_not_masked():
    # Deliberately wrong, yet kinematically admissible. Loads plus supports
    # alone sum to zero. The least-squares MPC action must not bury the error.
    model = _bars()
    dofs = model.dof_manager()
    free = np.array([dofs.index(i, "UX") for i in (1, 3)])
    fixed = np.setdiff1d(np.arange(dofs.ndof), free)
    displacement, loads, internal = np.zeros((3, dofs.ndof))
    displacement[free] = [0., 1e-4]
    loads[free] = [100., 200.]
    internal[[dofs.index(i, "UX") for i in (2, 3)]] = [-300., 300.]
    k = csr_matrix((dofs.ndof, dofs.ndof))
    rows = model.linear_constraints()
    reduction = ConstraintReduction.from_system(dofs, k, loads, rows, fixed)
    forces, supports, summary = recover_constraint_forces(
        k, loads, displacement, dofs, rows, fixed, residual_override=internal - loads
    )
    eq = static_equilibrium_summary(
        model=model, dofs=dofs, loads=loads, internal=internal, displacement=displacement,
        fixed=fixed, free=free, constraint_transform=reduction.transform,
        fixed_constraint_reactions=supports, kinematic=(-forces - supports, summary["kinematic_final_product"]),
    )
    assert eq["external_resultant"][0] + eq["reaction_resultant"][0] == pytest.approx(0., abs=1e-10)
    assert eq["force_imbalance"][0] == pytest.approx(-60., abs=1e-10)
    assert eq["free_residual_norm"] == pytest.approx(100., abs=1e-10)
    assert summary["equilibrium_relative_error"] > 0.1
    checks = {c.name: c.status for c in _equilibrium_checks("linear_static", eq)}
    for key in ("free_relative_residual", "global_force_balance", "global_moment_balance", "linear_energy_identity"):
        assert checks["equilibrium:" + key] == "FAIL"


def test_equivalent_chained_constraints_and_row_order():
    # u0 = 0, u1 = 0.1, u2 = 3*u1 - 0.2. The residual is a known
    # superposition of physical actions (+5, -5, 0), (0, -6, +2) and support +4.
    dofs = DofManager.from_node_requirements({i: {"UX"} for i in range(3)})
    u = np.array([0., .1, .1])
    residual = np.array([9., -11., 2.])
    for rows in ([_row(1, 0, 1, .1), _row(2, 1, 3, -.2)],
                 [_row(2, 1, 3, -.2, -1e-15), _row(1, 0, 1, .1, 1e15)]):
        forces, fixed, report = recover_constraint_forces(
            csr_matrix((3, 3)), -residual, u, dofs, rows, np.array([0])
        )
        np.testing.assert_allclose(forces, -residual, atol=1e-11, rtol=0)
        np.testing.assert_allclose(fixed, [4., 0., 0.], atol=1e-11, rtol=0)
        assert report["kinematic_final_product"] == pytest.approx(-0.9, abs=1e-12)
        assert report["row_normalized_violation_norm"] < 1e-14


def test_invalid_relations_are_rejected():
    dofs = DofManager.from_node_requirements({i: {"UX"} for i in range(3)})
    row = _row(1, 0, 1, .1)
    for equations, reason in (
        ([row, _row(1, 0, 1, .1, -2)], "redundant"),
        ([row, _row(1, 0, 1, .2)], "conflicts"),
        ([row, _row(0, 1, 1, -.1)], "cycle"),
        ([_row(1, 1, 1, 0.)], "repeats"),
        ([_row(1, 0, 1, 0., 0.)], "negligible"),
    ):
        with pytest.raises(ValueError, match=reason):
            validate_constraint_definitions(dofs, equations, np.array([], dtype=int))
    # A tiny input scale must not turn a real incompatibility into a pass.
    _, _, report = recover_constraint_forces(
        csr_matrix((3, 3)), np.zeros(3), np.zeros(3), dofs,
        [_row(1, 0, 1., .1, 1e-20)], np.array([], dtype=int),
    )
    assert report["constraint_violation_norm"] < 1e-20
    eq = {"constraint_forces": report}
    checks = {c.name: c.status for c in _equilibrium_checks("linear_static", eq)}
    assert checks["equilibrium:constraint_compatibility"] == "FAIL"
    # Dividing a violation by the largest row entry would hide this error.
    _, _, long_arm = recover_constraint_forces(
        csr_matrix((3, 3)), np.zeros(3), np.array([0., 1e-4, 0.]), dofs,
        [_row(1, 0, 1.e9, 0.)], np.array([], dtype=int),
    )
    assert long_arm["row_normalized_violation_norm"] == pytest.approx(1e-4, abs=1e-15)


def test_all_rows_contribute_beyond_display_limit():
    dofs = DofManager.from_node_requirements({i: {"UX"} for i in range(22)})
    rows = [_row(i, 0, 1., float(i == 1)) for i in range(1, 22)]
    u = np.zeros(22)
    u[1] = 1.
    loads = np.arange(22, dtype=float)
    loads[0] = -np.sum(loads)
    _, _, report = recover_constraint_forces(csr_matrix((22, 22)), loads, u, dofs, rows, np.array([], dtype=int))
    assert len(report["largest_multipliers"]) == 20
    assert all(m["index"] != 0 for m in report["largest_multipliers"])
    assert report["kinematic_final_product"] == pytest.approx(-1., abs=1e-11)


def test_mpc_free_legacy_balance():
    model = JsonModelReader().from_dict({
        "nodes": [[0., 0., 0.], [1., 0., 0.]], "elements": [], "materials": {},
        "springs": [{"node_a": n, "dofs": ["UX"], "stiffness": 100.} for n in (0, 1)],
    })
    eq = static_equilibrium_summary(
        model=model, dofs=model.dof_manager(), loads=np.array([0., 10.]), internal=np.array([0., 10.]),
        displacement=np.array([0., .1]), fixed=np.array([], dtype=int), free=np.array([0, 1]),
        ground_spring_reactions=np.array([0., -10.]),
    )
    assert eq["force_imbalance"] == [0., 0., 0.]
    assert eq["linear_energy_identity_relative_error"] == 0.
    assert "kinematic_final_product" not in eq

def test_affine_compatibility_before_row_scaling():
    # The row and state are exactly representable. Independent rounding
    # of 333333360/A and (A + 333333360)/A used to create a false FAIL.
    dofs = DofManager.from_node_requirements({i: {"UX"} for i in range(3)})
    fixed = np.array([], dtype=int)
    k = csr_matrix(np.eye(3))
    a, b = 1000000007, 333333360
    for scale in (1., -(2.**-40), 2.**40):
        terms = tuple(ConstraintTerm(i, "UX", scale * c) for i, c in enumerate((1, a, b)))
        row = LinearConstraint(terms, scale * (a + b))
        for error, expected in ((0., "PASS"), (1e-10, "PASS"), (1e-8, "WARNING"),
                                (np.nextafter(1e-8, np.inf), "FAIL")):
            u = np.array([error, 1., 1.])
            force, support, summary = recover_constraint_forces(k, u, u, dofs, [row], fixed)
            assert not force.any() and not support.any()
            assert summary["kinematic_final_product"] == 0.
            assert summary["row_normalized_violation_norm"] == error
            assert summary["constraint_violation_norm"] == abs(scale) * error
            assert summary["largest_multipliers"][0]["violation"] == scale * error
            eq = {"constraint_forces": json.loads(json.dumps(summary, allow_nan=False))}
            checks = {c.name: c.status for c in _equilibrium_checks("linear_static", eq)}
            assert checks["equilibrium:constraint_compatibility"] == expected


def test_compatibility_keeps_small_terms_and_exact_products():
    dofs = DofManager.from_node_requirements({i: {"UX"} for i in range(3)})
    # A small addend before cancellation, then (1+x)(1-x)-1 = -x**2
    # where the rounded product is exactly one. Both violations exceed 1e-8.
    for coefficients, values, expected in (
        ((1., 2.**30, -(2.**30)), (2.**-25, 1., 1.), 2.**-25),
        ((2.**-32, 1. + 2.**-27, -1.), (0., 1. - 2.**-27, 1.), 2.**-22),
    ):
        row = LinearConstraint(tuple(ConstraintTerm(i, "UX", c) for i, c in enumerate(coefficients)), 0.)
        _, _, summary = recover_constraint_forces(
            csr_matrix((3, 3)), np.zeros(3), np.array(values), dofs, [row], np.array([], dtype=int)
        )
        assert summary["row_normalized_violation_norm"] == expected
        checks = _equilibrium_checks("linear_static", {"constraint_forces": summary})
        assert next(c.status for c in checks if c.name == "equilibrium:constraint_compatibility") == "FAIL"
