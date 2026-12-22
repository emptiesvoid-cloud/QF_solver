from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from solveur.api import solve_model
from solveur.compatibility import CompatibilityError, check_compatibility, preflight_model
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.errors import InputValidationError, QualificationGateError
from solveur.core.audit_checks import _equilibrium_checks
from solveur.core.model import FiniteElementModel
from solveur.core.solvers.static import LinearStaticSolver
from solveur.io.json_reader import JsonModelReader
from solveur.io.model_writer import model_to_dict
from solveur.loads import Quad8NodalTraction, SurfaceLoad
from solveur.loads.integration import DistributedLoadIntegrator
from solveur.mesh.topology import HEX20_FACES
from solveur.mesh.validation import MeshValidator
from solveur.post.stress import StressPostProcessor


@pytest.fixture
def witness():
    path = Path(__file__).parents[1] / "fixtures/quad8_nodal_traction/witness.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _reference(row):
    return np.array([float(Fraction(value)) for value in row["F_N"]])


def _margin(scale):
    # Engineering estimate for interpolation, geometry and nine weighted terms.
    return 128 * (2.0**-53) * scale


def test_witness_ten_faces_and_assembly(witness):
    reader = JsonModelReader()
    model = reader.from_dict(witness["model"])
    assert reader.from_dict(model_to_dict(model)).distributed_loads == model.distributed_loads
    assert MeshValidator().validate(model).status != "FAIL"
    dofs = model.dof_manager()
    assert [dofs.index(i, name) for i in range(len(model.nodes))
            for name in ("UX", "UY", "UZ")] == list(range(dofs.ndof))
    integrator = DistributedLoadIntegrator()
    rational_nodes = [tuple(map(Fraction, node)) for node in witness["rational_nodes_m"]]
    faces = []
    for index, (load, row) in enumerate(zip(model.distributed_loads, witness["oracle_faces"], strict=True)):
        assert (load.element, load.face) == (row["element"], row["face"])
        expected = _reference(row)
        actual = integrator.integrate(model, dofs, load, index)
        np.testing.assert_allclose(actual.vector, expected, rtol=0, atol=_margin(abs(expected).max()))
        force = expected.reshape(-1, 3)
        face_scale = np.abs(force).sum()
        rational_force = list(map(Fraction, row["F_N"]))
        resultant = [float(sum(rational_force[c::3])) for c in range(3)]
        moment = [float(sum(
            node[j] * rational_force[3*n+k] - node[k] * rational_force[3*n+j]
            for n, node in enumerate(rational_nodes)
        )) for j, k in ((1, 2), (2, 0), (0, 1))]
        np.testing.assert_allclose(actual.details["resultant"], resultant,
                                   rtol=0, atol=_margin(face_scale))
        np.testing.assert_allclose(actual.details["moment_about_origin"], moment,
                                   rtol=0, atol=_margin(face_scale * np.linalg.norm(model.nodes, axis=1).max()))
        faces.append(actual.vector)
    assembled = GlobalAssembler().assemble_loads(model, dofs)
    np.testing.assert_array_equal(assembled, sum(faces))
    rational_sum = np.array([float(sum(map(Fraction, components))) for components in
                             zip(*(row["F_N"] for row in witness["oracle_faces"]), strict=True)])
    scale = sum(np.abs(_reference(row)) for row in witness["oracle_faces"])
    assert np.all(np.abs(assembled - rational_sum) <= _margin(scale.max()))


def test_constant_equivalence_on_all_faces(witness):
    model = JsonModelReader().from_dict(witness["model"])
    integrator = DistributedLoadIntegrator()
    dofs = model.dof_manager()
    vector = (1250.0, -275.0, 83.0)
    for load in model.distributed_loads:
        nodal = Quad8NodalTraction(load.element, load.face, (vector,) * 8)
        constant = SurfaceLoad(load.element, "surface_traction", vector, load.face)
        expected = integrator.integrate(model, dofs, constant, 0).vector
        actual = integrator.integrate(model, dofs, nodal, 0).vector
        np.testing.assert_allclose(actual, expected, rtol=0, atol=_margin(abs(expected).max()))


def test_orientation_and_order_are_distinct(witness, monkeypatch):
    from solveur.loads import integration

    raw = deepcopy(witness["model"])
    model = JsonModelReader().from_dict(raw)
    load = model.distributed_loads[0]
    integrator = DistributedLoadIntegrator()
    dofs = model.dof_manager()
    original = integrator.integrate(model, dofs, load, 0).vector
    reverse = (0, 3, 2, 1, 7, 6, 5, 4)
    loops = list(HEX20_FACES)
    loops[load.face] = tuple(loops[load.face][i] for i in reverse)
    monkeypatch.setattr(integration, "HEX20_FACES", tuple(loops))
    reversed_load = Quad8NodalTraction(load.element, load.face, tuple(load.nodal_values[i] for i in reverse))
    equivalent = integrator.integrate(model, dofs, reversed_load, 0).vector
    np.testing.assert_allclose(equivalent, original, rtol=0, atol=_margin(abs(original).max()))
    wrong = integrator.integrate(model, dofs, load, 0).vector
    assert abs(wrong - original).max() > 1e5


@pytest.mark.parametrize("changes", [
    {"nodal_values": [[0, 0, 0]] * 7},
    {"nodal_values": [[0, 0]] * 8},
    {"nodal_values": [[0, 0, float("nan")]] * 8},
    {"nodal_values": [[0, 0, float("inf")]] * 8},
    {"nodal_values": [[0, 0, True]] * 8},
    {"nodal_values": [[0, 0, "1"]] * 8},
    {"value": [1, 2, 3]},
    {"follower": True},
    {"coordinate_system": "local"},
    {"face": 6},
    {"face": True},
    {"face": 1.5},
])
def test_invalid_nodal_traction_is_refused(witness, changes):
    raw = witness["model"]
    raw["distributed_loads"][0].update(changes)
    with pytest.raises(InputValidationError):
        JsonModelReader().from_dict(raw)
    with pytest.raises(InputValidationError):
        FiniteElementModel.from_raw(**raw)


def test_other_face_families_are_refused(witness):
    raw = witness["model"]
    raw["elements"][0]["type"] = "HEX8"
    raw["elements"][0]["nodes"] = raw["elements"][0]["nodes"][:8]
    with pytest.raises(InputValidationError, match="requires a HEX20"):
        JsonModelReader().from_dict(raw)
    model = FiniteElementModel.from_raw(**raw)
    assert any("requires a HEX20" in error for error in MeshValidator().validate(model).errors)
    with pytest.raises(InputValidationError, match="requires a HEX20"):
        DistributedLoadIntegrator().integrate_sparse(model, model.dof_manager(), model.distributed_loads[0], 0)


def test_public_dispatch_with_nodal_traction_and_untargeted_hex8(witness, monkeypatch):
    raw = witness["model"]
    hex8_nodes = raw["elements"][0]["nodes"][:8]
    offset = len(raw["nodes"])
    raw["nodes"].extend([[x + 4, y, z] for x, y, z in [raw["nodes"][i] for i in hex8_nodes]])
    raw["elements"].append(dict(raw["elements"][0], type="HEX8", nodes=list(range(offset, offset + 8))))
    expected = JsonModelReader().from_dict(raw)
    expected_loads = GlobalAssembler().assemble_loads(expected, expected.dof_manager())
    raw["distributed_loads"].append({"type": "surface_traction", "element": 2, "face": 0, "value": [1, 2, 3]})
    model = JsonModelReader().from_dict(raw)
    sentinel = object()

    def observe_dispatch(self, observed, **kwargs):
        assert observed is model
        dofs = observed.dof_manager()
        constant = DistributedLoadIntegrator().integrate(observed, dofs, observed.distributed_loads[-1], 10)
        np.testing.assert_array_equal(self.assembler.assemble_loads(observed, dofs), expected_loads + constant.vector)
        return sentinel

    monkeypatch.setattr(LinearStaticSolver, "solve", observe_dispatch)
    assert solve_model(model, enforce_policy=False) is sentinel
    result = check_compatibility("HEX8", "linear_static", "isotropic_3d",
                                 load_categories=("surface_traction_nodal",))
    assert result.reason == "LOAD_NOT_SUPPORTED"


def test_public_qualification_rejection_propagates_with_nodal_traction(witness, monkeypatch):
    """The public policy rejects failed balances even after a successful solver result."""
    from solveur.api import public

    model = JsonModelReader().from_dict(witness["model"])
    equilibrium = {"free_relative_residual": 0.0, "linear_energy_identity_relative_error": 0.0,
                   "force_balance_relative_error": 3.313156334272424e-8,
                   "moment_balance_relative_error": 3.366840597043583e-8}
    checks = _equilibrium_checks("linear_static", equilibrium)
    assert {row.name for row in checks if row.status == "FAIL"} == {
        "equilibrium:global_force_balance", "equilibrium:global_moment_balance"}

    class Audit:
        def to_dict(self):
            return {"checks": [{"name": row.name, "status": row.status} for row in checks]}

    result = SimpleNamespace(status="PASS", audit=Audit())
    monkeypatch.setattr(public.AnalysisRouter, "solve", lambda self, observed, **kwargs: result)
    with pytest.raises(QualificationGateError) as caught:
        solve_model(model)
    assert caught.value.result is result
    assert caught.value.summary["status"] == "FAIL"
    assert "2 audit check(s) failed." in caught.value.summary["blocking_errors"]


@pytest.mark.parametrize("analysis", ["modal", "transient_dynamic", "harmonic_response", "nonlinear_static"])
def test_nodal_traction_rejects_unreviewed_analyses(witness, analysis):
    raw = dict(witness["model"], analysis=analysis)
    model = FiniteElementModel.from_raw(**raw)
    assert any("surface_traction_nodal requires linear_static" in result.message
               for result in preflight_model(model).results if not result.ok)
    assert any("surface_traction_nodal requires linear_static" in error
               for error in MeshValidator().validate(model).errors)
    with pytest.raises(CompatibilityError, match="surface_traction_nodal requires linear_static"):
        solve_model(model, enforce_policy=False)
    with pytest.raises(InputValidationError, match="surface_traction_nodal requires linear_static"):
        DistributedLoadIntegrator().integrate_sparse(model, model.dof_manager(), model.distributed_loads[0], 0)


def test_gauss_capture_route_with_manufactured_displacement(witness):
    model = JsonModelReader().from_dict(witness["model"])
    u = np.array([float(Fraction(value)) for value in witness["oracle_u_m"]])
    result = StressPostProcessor().element_results(model, model.dof_manager(), u)
    c = 210e9 / 2.6 * 1e-4
    for element, row in enumerate(result):
        points = row["integration_points"]
        assert len(points) == len({tuple(point["natural_coordinates"]) for point in points}) == 27
        assert abs(sum(point["weight"] for point in points) - 1) <= _margin(1)
        for point in points:
            r, s, t = point["natural_coordinates"]
            x, y, z = (element + (r + 1)/2) * (1 + s/10), s/2, t/2
            np.testing.assert_allclose(point["coordinates"], (x, y, z), rtol=0, atol=_margin(2.2))
            np.testing.assert_allclose(point["stress"], (0, 0, 0, 0, c*x, c*(y+0.5)),
                                       rtol=0, atol=_margin(2.2*c))
