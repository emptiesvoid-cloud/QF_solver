"""0.3.0 public HCT3 boundary. No FE assembly, factorization or solve."""

from copy import deepcopy

import pytest
import qf_solver as qf

from solveur.api import shells as api_shells
from solveur.experimental import shells
from solveur.experimental.shells import assembly, constraints, preflight, results, solver
from test_experimental_shell_native import plate


def _permuted_and_rotated(document):
    """Change physical frame and all node labels, retaining the pressure input."""
    d = deepcopy(document)
    count = len(d["nodes"])
    def mapping(index):
        return count - 1 - index
    d["nodes"] = [[-y, x, z] for x, y, z in reversed(d["nodes"])]
    for element in d["elements"]:
        element["nodes"] = [mapping(index) for index in element["nodes"]]
    for fixed in d["fixed_dofs"]:
        fixed["node"] = mapping(fixed["node"])
    for equation in d["trace_constraints"]:
        for term in equation["terms"]:
            if "node" in term:
                term["node"] = mapping(term["node"])
            if "edge" in term:
                term["edge"] = sorted(mapping(index) for index in term["edge"])
    d["geometry"]["axes"] = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]
    return d


@pytest.mark.parametrize("variant", ["original", "permuted_rotated", "reverse_order"])
def test_all_public_aliases_refuse_before_assembly_and_preserve_inspection(monkeypatch, tmp_path, variant):
    def forbidden(*args, **kwargs):
        pytest.fail("A public request entered a mechanical path")

    for module, name in ((assembly, "assemble"), (constraints, "reduce_system"),
                         (solver, "solve_reduced"), (results, "execute_native")):
        monkeypatch.setattr(module, name, forbidden)
    data = plate().to_dict()
    if variant == "permuted_rotated":
        data = _permuted_and_rotated(data)
    elif variant == "reverse_order":
        data["analysis"]["parameters"]["hct3_free_order"] = "geometric_reverse_v1"
    model = qf.experimental_model_from_dict(data)
    target = tmp_path / ("renamed-" + variant + ".json")
    qf.save_experimental_model(model, target)
    model = qf.load_experimental_model(target)
    assert model.semantic_sha256 == qf.experimental_model_from_dict(data).semantic_sha256
    inspection = qf.inspect_experimental_model(model)
    assert inspection.status is qf.ShellAvailability.HCT_PUBLIC_EXCLUDED
    assert not inspection.available and not inspection.domain_verified
    assert inspection.qualification == "NONE" and inspection.resolved_id.value == "QF-HCT3"
    assert inspection.maturity == "EXPERIMENTAL"
    assert assembly.preflight_native(model).status is qf.ShellAvailability.HCT_NATIVE_CANDIDATE
    assert qf.solve_experimental_model is api_shells.solve_experimental_model is shells.solve_experimental_model
    for call in (qf.solve_experimental_model, api_shells.solve_experimental_model, shells.solve_experimental_model):
        for authority in ({}, {"campaign_registry": object(), "attestation_id": "anything"}):
            with pytest.raises(qf.ExperimentalShellError) as failure:
                call(model, allow_experimental=True, **authority)
            assert failure.value.code == "HCT_PUBLIC_EXCLUDED" and failure.value.stage == "preflight"
            assert "QF-HCT3" in str(failure.value)


def test_public_solver_stays_closed_even_if_internal_status_is_returned(monkeypatch):
    model = plate()
    monkeypatch.setattr(preflight, "inspect_experimental_model", preflight._inspect_experimental_model)
    monkeypatch.setattr(results, "execute_native", lambda *a, **k: pytest.fail("native entry reached"))
    with pytest.raises(qf.ExperimentalShellError) as failure:
        qf.solve_experimental_model(model, allow_experimental=True)
    assert failure.value.code == "HCT_NATIVE_CANDIDATE" and failure.value.stage == "preflight"


@pytest.mark.parametrize("identity,maturity", [
    ("QF-HCT3", "EXPERIMENTAL"), ("QF-MITC4D-N", "RESEARCH"), ("QF-MITC4D-D", "RESEARCH")
])
def test_catalogue_and_public_inspection_report_owner_maturity(identity, maturity):
    from test_experimental_shell_preflight import example

    model = qf.experimental_model_from_dict(example(identity))
    inspection = qf.inspect_experimental_model(model)
    assert model.request.selection.maturity == inspection.maturity == maturity
    assert inspection.resolved_id.value == identity and inspection.qualification == "NONE"
    assert not inspection.available
