"""Exercise public dispatch using doubles; no global assembly, factorization or solve."""
import hashlib
import json

import pytest

import qf_solver as qf
from test_experimental_shell_native import n03, plate, shell


class ReachedEngine(Exception):
    pass


@pytest.mark.parametrize("kind", ("B1", "P0"))
def test_hct_public_refuses_and_private_doubles_reach_engine_boundary(tmp_path, monkeypatch, kind):
    from solveur.experimental.shells import assembly, constraints, results, solver
    from solveur.experimental.shells.hct3 import geometry, q12, resources

    source = plate(geometry.PRESSURE if kind == "B1" else geometry.QUADRATIC).to_dict()
    raw = json.dumps(source, indent=2).encode("utf-8")
    path = tmp_path / "plate.json"
    path.write_bytes(raw)
    model = qf.load_experimental_model(path)
    info = qf.inspect_experimental_model(model)
    assert info.status is qf.ShellAvailability.HCT_PUBLIC_EXCLUDED
    assert not info.available and not info.domain_verified and info.qualification == "NONE"
    events = []

    class Store:
        def abort(self):
            events.append("abort")

    class AssemblyDouble:
        store = Store()

    native_assembly = AssemblyDouble()
    native_assembly.model = model

    class ReductionDouble:
        assembly = native_assembly
        decimal = kind == "P0"
        B, b, fronts = object(), object(), object()

        def verify(self):
            events.append("reduction-verify-double")

    reduction = ReductionDouble()

    def intercept_assembly(actual, *, authority, q12, original):
        assert actual is model and authority is None
        assert original == raw and hashlib.sha256(original).hexdigest() == model.source_sha256
        assert hashlib.sha256(q12).hexdigest() == q12_digest
        events.append("assembly-double")
        return native_assembly

    def intercept_reduction(actual):
        assert actual is native_assembly
        events.append("reduction-double")
        return reduction

    def intercept_engine(store, matrix, rhs, *fronts):
        assert store is native_assembly.store and matrix is reduction.B and rhs is reduction.b
        assert len(fronts) == (1 if kind == "P0" else 0)
        events.append("decimal-engine-boundary" if kind == "P0" else "binary-engine-boundary")
        raise ReachedEngine

    q12_digest = q12.RULE_SHA
    monkeypatch.setattr(assembly, "assemble", intercept_assembly)
    monkeypatch.setattr(constraints, "reduce_system", intercept_reduction)
    monkeypatch.setattr(solver, "binary_engine", intercept_engine)
    monkeypatch.setattr(solver, "decimal_engine", intercept_engine)
    with pytest.raises(qf.ExperimentalShellError, match="HCT_PUBLIC_EXCLUDED") as refusal:
        qf.solve_experimental_model(model, allow_experimental=True)
    assert refusal.value.stage == "preflight" and not events
    # Private research integration is exercised only with inert doubles.
    with pytest.raises(ReachedEngine):
        results.execute_native(model, allow_experimental=True, q12=resources.sealed_q12_bytes(), original=raw)
    engine = "decimal-engine-boundary" if kind == "P0" else "binary-engine-boundary"
    assert events == ["assembly-double", "reduction-double", "reduction-verify-double", engine, "abort"]


def test_unadmitted_shells_and_thin_n03_stop_before_assembly(monkeypatch):
    from solveur.experimental.shells import assembly

    monkeypatch.setattr(assembly, "assemble", lambda *a, **k: pytest.fail("assembly entered"))
    for variant in ("N", "D"):
        model, _ = shell(variant)
        info = qf.inspect_experimental_model(model)
        assert info.status is qf.ShellAvailability.MITC4D_PUBLIC_EXCLUDED
        assert not info.available and info.qualification == "NONE"
        with pytest.raises(qf.ExperimentalShellError, match="MITC4D_PUBLIC_EXCLUDED"):
            qf.solve_experimental_model(model, allow_experimental=True)
        with pytest.raises(qf.ExperimentalShellError, match="THIN_ROUTE_NOT_ADMITTED"):
            qf.solve_experimental_model(n03(variant), allow_experimental=True)


@pytest.mark.parametrize("decision", ("FAIL", "NOT_RUN", "INCONCLUSIVE"))
def test_hct_public_refusal_does_not_consume_any_native_result(monkeypatch, decision):
    from solveur.experimental.shells import results

    run = object.__new__(results.NativeRun)
    object.__setattr__(run, "decision", decision)
    monkeypatch.setattr(results.NativeRun, "verify", lambda self: None)
    calls = []
    monkeypatch.setattr(results, "execute_native", lambda *a, **k: calls.append(run) or run)
    with pytest.raises(qf.ExperimentalShellError, match="HCT_PUBLIC_EXCLUDED") as failure:
        qf.solve_experimental_model(plate(), allow_experimental=True)
    assert failure.value.stage == "preflight" and calls == []
    assert not hasattr(failure.value, "native_run")


def test_hct_support_or_q12_failure_refuses_before_assembly(monkeypatch):
    from solveur.experimental.shells import assembly
    from solveur.experimental.shells.hct3 import resources

    monkeypatch.setattr(assembly, "assemble", lambda *a, **k: pytest.fail("assembly entered"))
    document = plate().to_dict()
    document["trace_constraints"] = document["trace_constraints"][:-1]
    bad_support = qf.experimental_model_from_dict(document)
    assert qf.inspect_experimental_model(bad_support).status is qf.ShellAvailability.HCT_DOMAIN_NOT_ADMITTED
    with pytest.raises(qf.ExperimentalShellError, match="HCT_DOMAIN_NOT_ADMITTED"):
        qf.solve_experimental_model(bad_support, allow_experimental=True)
    monkeypatch.setattr(resources, "sealed_q12_bytes", lambda: (_ for _ in ()).throw(ValueError("bad Q12")))
    model = plate()
    assert qf.inspect_experimental_model(model).status is qf.ShellAvailability.Q12_UNAVAILABLE
    with pytest.raises(qf.ExperimentalShellError, match="Q12_UNAVAILABLE"):
        qf.solve_experimental_model(model, allow_experimental=True)


def test_hct_model_outside_frozen_domain_stops_before_assembly(monkeypatch):
    from solveur.experimental.shells import assembly
    from test_experimental_shell_preflight import example

    monkeypatch.setattr(assembly, "assemble", lambda *a, **k: pytest.fail("assembly entered"))
    model = qf.experimental_model_from_dict(example("QF-HCT3"))
    status = qf.inspect_experimental_model(model)
    assert status.status is qf.ShellAvailability.HCT_DOMAIN_NOT_ADMITTED and not status.available
    with pytest.raises(qf.ExperimentalShellError, match="HCT_DOMAIN_NOT_ADMITTED"):
        qf.solve_experimental_model(model, allow_experimental=True)
