"""Independent static equilibrium oracles for affine kinematics, in SI units."""

from __future__ import annotations

import json

import numpy as np
import pytest

from solveur.api.public import save_result, solve_model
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
