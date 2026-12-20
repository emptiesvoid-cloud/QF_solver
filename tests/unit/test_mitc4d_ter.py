"""Fixed-state decision and evidence checks. No global assembly, solve or factorization."""

from dataclasses import asdict
import json
from types import SimpleNamespace

import numpy as np

from solveur.experimental.shells import guards
from solveur.experimental.shells.assembly import EvidenceStore
from solveur.experimental.shells.catalog import resolve_selection
from solveur.experimental.shells.contracts import Scope
from solveur.experimental.shells.exports import recovery_json
from solveur.experimental.shells.mitc4d.loads import load_stream
from solveur.experimental.shells.model_io import experimental_model_from_dict
from solveur.experimental.shells.validation import ComparisonStore


def _store():
    selection = resolve_selection({"formulation": "QF-MITC4D", "stabilization": "N"})
    return EvidenceStore(Scope(selection, "0" * 64, "test", "test", "test"))


def test_native_and_serialized_guard_sets_are_conjunctive():
    for plate, fine in ((False, False), (True, False), (True, True)):
        required = guards.required_names(plate=plate, local192=fine)
        valid = [(name, "PASS") for name in sorted(required)]
        assert guards.combine(valid, required) == "PASS"
        assert guards.combine(valid + [("unexpected", "PASS")], required) != "PASS"
        with np.testing.assert_raises_regex(ValueError, "Duplicate"):
            guards.combine(valid + valid[:1], required)
        for name in required:
            partial = [(k, v) for k, v in valid if k != name]
            assert guards.combine(partial, required) == "NOT_RUN"
            for adverse in ("INCONCLUSIVE", "FAIL", "NOT_RUN"):
                items = partial + [(name, adverse)]
                checks = [SimpleNamespace(check=k, decision=v) for k, v in items]
                assert guards.combine(items, required) == guards.aggregate(checks, required) == adverse


def test_resealed_fixed_load_is_compared_to_physical_rows():
    model = experimental_model_from_dict(dict(
        format="qf.experimental.shell/1",
        formulation="QF-MITC4D",
        stabilization="N",
        analysis=dict(type="linear_static", method="direct", parameters={}),
        units=dict(system="SI"),
        nodes=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
        elements=[dict(type="QF-MITC4D", material="s", sector="a", nodes=[0, 1, 2, 3])],
        materials={"s": dict(type="shell_isotropic", E=61e9, nu=0.27, t=0.1)},
        geometry=dict(
            surface="plane", positive_face="+d", seams=[],
            sectors=[dict(id="a", source="table:test/v1", directors=[[i, 0, 0, 1] for i in range(4)])],
        ),
        fixed_dofs=[],
        loads=[dict(node=1, dof="UZ", value=x) for x in (1e20, 1.0, -1e20)],
        distributed_loads=[],
    ))
    scope = Scope(model.request.selection, model.semantic_sha256, "test", "test", "test")
    for third in (1.0, 0.0, 1.125):
        store = EvidenceStore(scope)
        store.capture("force/1", np.array([0.0, 0.0, third], "<f8").tobytes(), (3,), "binary64-le-C", "N")
        store.commit()
        snapshot = store.inventory()
        compare = ComparisonStore(store)

        def emit(role, x, unit, frame):
            return compare.capture(role, np.array(x, "<f8").tobytes(), (3,), "binary64-le-C", unit, frame)

        if third == 1.0:
            loads = load_stream(model, store.scope, emit)
            assert len(loads) == 1 and loads[0].support.rows == (0, 1, 2)
        else:
            with np.testing.assert_raises_regex(ValueError, "Replayed evidence differs: force/1"):
                load_stream(model, store.scope, emit)
        assert store.inventory() == snapshot


def test_replay_does_not_replace_missing_or_ambiguous_evidence():
    store = _store()
    store.record("mechanics", {"reaction": ["1/2"]})
    view = ComparisonStore(store)
    with np.testing.assert_raises_regex(ValueError, "differs: reaction/1"):
        view.array("reaction/1", np.array([0.5]), "N")
    with np.testing.assert_raises_regex(ValueError, "differs: mechanics"):
        view.record("mechanics", {"reaction": ["-1/2"]})
    assert len(store.staged()) == 1
    store.record("mechanics", {"reaction": ["-1/2"]})
    with np.testing.assert_raises_regex(ValueError, "Duplicate"):
        ComparisonStore(store)


def test_diagnostic_serializer_cannot_grant_a_decision():
    store = _store()
    for claim in ("PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN"):
        state = SimpleNamespace(
            scope=asdict(store.scope),
            refs={"result": {}},
            result={"solution": {}, "decision": claim, "warnings": []},
            lifted_ref={},
        )
        doc = json.loads(recovery_json(state, (), store))
        assert not doc["validated"] and doc["purpose"] == "DIAGNOSTIC_ONLY"
        assert doc["source_decision"] == claim
        assert doc["decision"] == ("NOT_RUN" if claim == "PASS" else claim)
