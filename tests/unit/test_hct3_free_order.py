"""Ordering, serialization and recovery at a fixed synthetic state; no FE assembly."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
import qf_solver as qf
from scipy import sparse

from solveur.experimental.shells import assembly, constraints, hct3
from solveur.experimental.shells.contracts import Scope
from solveur.experimental.shells.hct3 import dofs, geometry, resources
from test_experimental_shell_native import plate
from test_experimental_shell_schema import document

STRATEGY = "geometric_reverse_v1"


def with_order(model, value=STRATEGY):
    doc = model.to_dict()
    doc["analysis"]["parameters"]["hct3_free_order"] = value
    return qf.experimental_model_from_dict(doc)


def test_order_strategy_is_explicit_closed_and_roundtrips(tmp_path):
    default = plate()
    selected = with_order(default)
    assert selected.request == replace(default.request, hct3_free_order=STRATEGY)
    assert selected.semantic_sha256 != default.semantic_sha256
    assert default.to_dict()["analysis"]["parameters"] == {}
    assert selected.to_dict()["analysis"]["parameters"] == {"hct3_free_order": STRATEGY}
    assert qf.inspect_experimental_model(default).status is qf.ShellAvailability.HCT_NATIVE_CANDIDATE
    assert qf.inspect_experimental_model(selected).status is qf.ShellAvailability.HCT_NATIVE_CANDIDATE
    path = tmp_path / "selected.json"
    qf.save_experimental_model(selected, path)
    saved = qf.load_experimental_model(path)
    assert saved.request == selected.request and saved.semantic_sha256 == selected.semantic_sha256
    assert saved.to_dict()["analysis"]["parameters"] == {"hct3_free_order": STRATEGY}
    tampered = replace(saved, request=replace(saved.request, hct3_free_order=None))
    with pytest.raises(qf.ExperimentalShellError, match="INTEGRITY"):
        qf.inspect_experimental_model(tampered)
    for bad in (None, "", "P3-03", "default", "geometric_reverse_v2", True, 0, [], [0, 1], {}):
        with pytest.raises(qf.ExperimentalShellError, match="ORDER"):
            with_order(default, bad)
    for variant in ("QF-MITC4D-N", "QF-MITC4D-D"):
        shell = document(variant)
        shell["analysis"]["parameters"]["hct3_free_order"] = STRATEGY
        with pytest.raises(qf.ExperimentalShellError, match="UNKNOWN_FIELD"):
            qf.experimental_model_from_dict(shell)


def test_patch_laws_do_not_admit_geometric_order():
    for kind in (geometry.QUADRATIC, geometry.CUBIC):
        default = plate(kind)
        selected = with_order(default)
        assert qf.inspect_experimental_model(default).status is qf.ShellAvailability.HCT_NATIVE_CANDIDATE
        assert qf.inspect_experimental_model(selected).status is qf.ShellAvailability.HCT_DOMAIN_NOT_ADMITTED
        with pytest.raises(ValueError, match="pressure route"):
            dofs.check_free_order(geometry.certify(selected), STRATEGY)


def test_kernel_order_lift_and_recovery_keep_physical_associations():
    models = (plate(), with_order(plate()))
    outputs = []
    for model in models:
        scope = Scope(model.request.selection, model.semantic_sha256, dofs.KERNEL_REVISION,
                      assembly.STORAGE, dofs.RECOVERY_REVISION)
        store = assembly.EvidenceStore(scope)
        port = dofs.Port(scope, store.write, store)
        rule = port.send("Q12", resources.sealed_q12_bytes(), (), "npz", "1")
        kernel = hct3.HCTKernel(port, rule)
        plan = kernel.plan(model)
        contract = kernel.constraints(model, plan)
        order = store.json(contract.permutation)
        affine = dofs.constraints(model.request, kernel._plate, plan.addresses)
        assert sorted(order) == list(range(len(affine.free)))
        assert order == dofs.permutation(plan, kernel._plate, affine, model.request.hct3_free_order)
        # A synthetic raw state checks the actual lift path without assembly or solve.
        y = np.linspace(1e-6, 2e-6, len(order))
        scale = store.array("test-scale", np.ones(len(order)), "SI")
        reduction = SimpleNamespace(assembly=SimpleNamespace(store=store), affine=affine,
                                    order=tuple(order), scale=scale, decimal=False)
        yp, recovered_y, full = constraints.lift(reduction, y[order])
        np.testing.assert_array_equal(recovered_y, y)
        np.testing.assert_array_equal(full[list(affine.free)], y)
        lifted = port.array("lifted", full, "m,1")
        sites = (plan.cells[0].sites[1], plan.cells[len(plan.cells) // 2].sites[1])
        fields = tuple(kernel.sample(model, plan, lifted, sites))
        values = [(f.name, f.site.parent, f.site.kind, f.site.index, f.site.natural,
                   f.site.position, f.site.face, store.bytes(f.value)) for f in fields]
        outputs.append((plan, affine, order, full, values))
    left, right = outputs
    assert left[0].addresses == right[0].addresses
    assert [(x.indices, x.signs) for x in left[0].cells] == [(x.indices, x.signs) for x in right[0].cells]
    assert left[1] == right[1] and left[2] != right[2]
    np.testing.assert_array_equal(left[3], right[3])
    assert left[4] and left[4] == right[4]


def test_synthetic_reduction_permutation_preserves_operands():
    # This is fixed five-by-five algebra, not an FE matrix, assembly or solve.
    model = plate()
    scope = Scope(model.request.selection, model.semantic_sha256, dofs.KERNEL_REVISION,
                  assembly.STORAGE, dofs.RECOVERY_REVISION)
    store = assembly.EvidenceStore(scope)
    dense = np.array([[6., 1., 0., 0., 0.], [1., 7., 2., 0., 0.],
                      [0., 2., 8., 3., 0.], [0., 0., 3., 9., 4.],
                      [0., 0., 0., 4., 10.]])
    load = np.array([11., 12., 13., 14., 15.])
    h = sparse.csc_matrix(dense)
    stored = store.matrix("synthetic-H", h)
    source_load = store.array("synthetic-f", load, "N,Nm")
    a = SimpleNamespace(store=store, stored=stored, load=source_load)
    affine = dofs.Affine.from_rows(5, {0: (0.0, {}), 4: (0.0, {})})
    order = (2, 0, 1)
    kr, fr, kp, fp, scale, scaled, rhs, fronts = constraints._binary_reduction(a, affine, order)
    free = np.asarray(affine.free)
    expected = dense[np.ix_(free, free)]
    np.testing.assert_array_equal(store.unpack(kr).toarray(), expected)
    np.testing.assert_array_equal(store.unpack(kp).toarray(), expected[np.ix_(order, order)])
    np.testing.assert_array_equal(store.values(fr), load[free])
    np.testing.assert_array_equal(store.values(fp), load[free][list(order)])
    d = store.values(scale)
    np.testing.assert_array_equal(store.unpack(scaled).toarray(),
                                  expected[np.ix_(order, order)] * np.outer(d, d))
    np.testing.assert_array_equal(store.values(rhs), d * load[free][list(order)])
    np.testing.assert_array_equal(store.unpack(stored).toarray(), dense)
    np.testing.assert_array_equal(store.values(source_load), load)
    assert fronts is None
