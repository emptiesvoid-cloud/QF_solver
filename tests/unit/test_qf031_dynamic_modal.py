"""Bounded development witnesses for the 0.3.1 dynamic and modal routes."""
import numpy as np
import pytest

from solveur.api.public import load_model, save_model
from solveur.core.analyses.dynamic import NewmarkDynamicSolver
from solveur.core.analyses.dynamic_controls import component_load_factors, validate_per_load_factors
from solveur.core.analyses.modal import ModalAnalysisSolver
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.io.json_reader import JsonModelReader


def tet4_data():
    return dict(
        nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
        elements=[dict(type="TET4", nodes=[0, 1, 2, 3], material="m")],
        materials={"m": dict(type="isotropic_3d", E=1000, nu=0.25, density=10)},
        fixed_dofs=[dict(node=i, dofs=["UY", "UZ"] if i == 1 else ["UX", "UY", "UZ"])
                    for i in range(4)],
        loads=[dict(node=1, dof="UX", value=1)],
        analysis=dict(type="transient_dynamic", method="newmark", steps=4, time_step=0.01,
                      load_factors_by_load={0: [0] * 5}),
    )


def test_tet4_zero_history_before_and_after_json(tmp_path):
    model = FiniteElementModel.from_raw(**tet4_data())
    path = tmp_path / "tet4.json"
    save_model(model, path)
    results = [NewmarkDynamicSolver().solve(m) for m in (model, load_model(path))]
    ux = [r.displacements[r.dofs.index(1, "UX")] for r in results]
    assert [r.status for r in results] == ["PASS", "PASS"]
    print("Final UX", ux)
    assert ux == [0.0, 0.0]
    for result in results:
        assert [row["max_displacement"] for row in result.solver["time_history"]] == [0.0] * 4


def test_beam2_nearest_spectral_target():
    def solve(count, **options):
        model = FiniteElementModel.from_raw(
            nodes=[[0, 0, 0], [2, 0, 0]],
            elements=[dict(type="BEAM2", nodes=[0, 1], material="m")],
            materials={"m": dict(type="beam_isotropic", E=210e9, nu=0.3, density=7800,
                                 A=0.01, Iy=2e-6, Iz=3e-6, J=1e-6)},
            fixed_dofs=[dict(node=0, dofs=["UX", "UY", "UZ", "RX", "RY", "RZ"])],
            analysis=dict(type="modal", method="eigsh", modes=count, **options),
        )
        return ModalAnalysisSolver().solve(model)

    full = solve(6)
    sigma = (2 * np.pi * 700) ** 2
    nearest = np.argsort(abs(full.eigenvalues - sigma))
    # Axial vibration with tip stiffness EA/L and consistent tip mass rho AL/3.
    axial = np.sqrt(3 * 210e9 / (7800 * 2**2)) / (2 * np.pi)
    assert full.frequencies_hz[nearest[0]] == pytest.approx(axial)
    results = [solve(1, modal_shift_hz=700), solve(1, modal_shift_hz=700, prefer_dense_modal=True),
               solve(5, modal_shift_hz=700)]
    print("Frequencies (Hz)", [r.frequencies_hz.tolist() for r in [full, *results]])
    assert [r.method for r in results] == ["eigsh", "eigh", "eigh"]
    for result in [full, *results]:
        assert result.solver["modal_validation_status"] == "PASS_CERTIFIED"
        assert result.solver["spectral_completeness"] == "NOT_VERIFIED"
    assert [max(r.frequencies_hz) for r in results] == pytest.approx([axial] * 3)
    np.testing.assert_allclose(results[-1].eigenvalues, np.sort(full.eigenvalues[nearest[:5]]))
    assert results[0].solver["arpack"]["which"] == "LM"
    assert results[0].solver["arpack"]["requested_which"] == "SM"
    assert results[1].solver["arpack"]["which"] is None


@pytest.mark.parametrize("keys", [(0, 1), ("0", "1"), (0, "1")])
def test_distinct_load_histories_resolve_to_the_same_force_after_json(keys, tmp_path):
    data = tet4_data()
    data["loads"].append(dict(node=1, dof="UX", value=-2))
    first = [0, 2, -1, 0.25, 4]
    second = [3, 0, 1, -2, 0.5]
    histories = {keys[0]: first, keys[1]: second}
    data["analysis"]["load_factors_by_load"] = histories
    model = FiniteElementModel.from_raw(**data)
    path = tmp_path / "loads.json"
    save_model(model, path)
    solver = NewmarkDynamicSolver()
    for candidate in (model, load_model(path)):
        for i in range(5):
            force = solver._dynamic_load(
                candidate.analysis.parameters, i, 0.01 * i, 4, 0.01,
                np.array([-1.0]), [np.array([1.0]), np.array([-2.0])],
            )
            assert force[0] == first[i] - 2 * second[i]
            assert component_load_factors(histories, 2, i, 1) == [first[i], second[i]]
    assert tuple(histories) == keys


@pytest.mark.parametrize("key", [-1, "-1", 1, "1", "00", " 0", "x", False, 0.0, None])
def test_invalid_history_indices_are_rejected(key):
    for operation in (validate_per_load_factors, lambda h, n: component_load_factors(h, n, 0, 1)):
        with pytest.raises(InputValidationError, match="load_factors_by_load"):
            operation({key: [1]}, 1)


def test_conflicting_load_keys_are_rejected_before_serialization(tmp_path):
    data = tet4_data()
    histories = {0: [1], "0": [0]}
    edited = FiniteElementModel.from_raw(**data)
    edited.analysis.parameters["load_factors_by_load"] = histories
    with pytest.raises(InputValidationError, match="Duplicate"):
        save_model(edited, tmp_path / "conflict.json")
    data["analysis"]["load_factors_by_load"] = histories
    with pytest.raises(InputValidationError, match="Duplicate"):
        FiniteElementModel.from_raw(**data)
    with pytest.raises(InputValidationError, match="Duplicate"):
        validate_per_load_factors(histories, 1)
    with pytest.raises(InputValidationError, match="Duplicate"):
        component_load_factors(histories, 1, 0, 1)


@pytest.mark.parametrize("field,value", [("value", 0.001), ("value", 0), ("values", [0.001])])
def test_fixed_dofs_only_accept_homogeneous_constraints(field, value):
    data = tet4_data()
    data["fixed_dofs"][0][field] = value
    with pytest.raises(InputValidationError, match="fixed_dofs"):
        JsonModelReader().from_dict(data)
    with pytest.raises(InputValidationError, match="zero displacement only"):
        FiniteElementModel.from_raw(**data)
