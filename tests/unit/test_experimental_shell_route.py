"""I4 route validation. Only the engine is replaced in the fixed-state test."""

from dataclasses import asdict, replace
from decimal import Decimal, localcontext
import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile

import numpy as np
import pytest

from solveur.experimental.shells import assembly, constraints, results, solver
from solveur.experimental.shells.catalog import ExperimentalShellError
from solveur.experimental.shells.hct3 import dofs, geometry
from test_experimental_shell_native import shell, plate, RESOURCE, n03
from test_experimental_shell_guard import manufactured


def save_evidence(store, label, kind):
    output = os.environ.get("QF_I4_OUT")
    if not output:
        return
    path = Path(output) / (os.environ["QF_I4_ATTEMPT"] + "-" + label + ".zip")
    refs = store.inventory()
    manifest = dict(kind=kind, scope=asdict(store.scope), operands=[asdict(x) for x in refs])
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("inventory.json", json.dumps(manifest, sort_keys=True, allow_nan=False))
        seen = set()
        for ref in refs:
            if ref.sha256 not in seen:
                z.writestr("bytes/" + ref.sha256, b"".join(store.committed_read(ref)))
                seen.add(ref.sha256)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == 1 + len(seen)
        for sha in seen:
            assert hashlib.sha256(z.read("bytes/" + sha)).hexdigest() == sha
    print("READBACK", path.name, len(refs), len(seen), hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)


def test_native_route_n03_and_consent():
    for option in ("N", "D"):
        model = n03(option)
        calls = []
        previous = sys.getprofile()

        def observe(frame, event, arg):
            if event == "call" and (
                frame.f_code
                in (
                    assembly.assemble.__code__,
                    assembly.EvidenceStore.__init__.__code__,
                    solver.solve_reduced.__code__,
                    constraints.reduce_system.__code__,
                )
                or "lot07" in frame.f_code.co_filename.lower()
            ):
                calls.append(frame.f_code.co_name)

        try:
            sys.setprofile(observe)
            for consent, code in ((False, "CONSENT_REQUIRED"), (True, "THIN_ROUTE_NOT_ADMITTED")):
                with pytest.raises(ExperimentalShellError) as err:
                    results.execute_native(model, allow_experimental=consent)
                assert err.value.code == code
        finally:
            sys.setprofile(previous)
        assert not calls
        print(option, err.value, "calls", calls)


def test_fixed_state_route_with_engine_double(monkeypatch):
    # No factorization. A missing factor receipt MUST remain adverse even when
    # every numerical residual from a manufactured field is favorable.
    calls = []

    def imposed_engine(store, matrix, rhs, fronts=None):
        calls.append((matrix, rhs))
        opt = store.record("engine/options", dict(engine="TEST DOUBLE / imposed state", nrhs=0))
        if fronts is None:
            B = store.unpack(matrix)
            f = store.values(rhs)
            m = store.matrix("engine/B", B, "1")
            b = store.array("engine/b", f, "sqrt(J)")
            z = store.array("engine/z", np.cos(0.7 * np.arange(len(f))) * 1e-5, "sqrt(J)")
        else:
            matrix_data = constraints.read_decimal(store, matrix)
            f = constraints.read_decimal(store, rhs)
            m = constraints.decimal_matrix(store, "engine/B", matrix_data, len(f), "1")
            b = constraints.decimal_vector(store, "engine/b", f, "sqrt(J)")
            current = {ref.role: ref for ref in store.staged()}
            map_ = store.json(current["kinematics"])
            scale = constraints.read_decimal(store, current["D"])
            with localcontext(constraints.P0_CONTEXT):
                known = [
                    Decimal.from_float(prescribed[map_["free"][j]]) / d
                    for j, d in zip(map_["permutation"], scale, strict=True)
                ]
            z = constraints.decimal_vector(store, "engine/z", known, "sqrt(J)")
        return solver.Capture(m, b, opt, (), z)

    monkeypatch.setattr(solver, "binary_engine", imposed_engine)
    monkeypatch.setattr(solver, "decimal_engine", imposed_engine)
    for case in ("N", "D", "B1", "P01", "P02"):
        if case in ("N", "D"):
            model, authority = shell(case)
            with pytest.raises(ExperimentalShellError) as refusal:
                results.execute_native(model, allow_experimental=True, authority=authority)
            assert refusal.value.code == "MITC4D_PUBLIC_EXCLUDED" and refusal.value.stage == "preflight"
            assert not calls
            continue
        else:
            kind = dict(B1=geometry.PRESSURE, P01=geometry.QUADRATIC, P02=geometry.CUBIC)[case]
            model = plate(kind)
            inputs = {"q12": RESOURCE}
            if kind != geometry.PRESSURE:
                prescribed = manufactured(geometry.certify(model), dofs.addresses(model.request))
        run = results.execute_native(model, allow_experimental=True, **inputs)
        run.verify()
        a = run.solution.reduction.assembly
        s = a.store
        t = run.result.system
        decisions = {item.check: item.decision for item in run.result.checks}
        assert decisions["factorization"] == "NOT_RUN" and "NO_FACTOR_CAPTURE" in run.result.warnings
        assert run.decision != "PASS" and s.bytes(t.engine_rhs) == s.bytes(calls[-1][1])
        assert t.raw_solution.role == "engine/z"
        assert not run.result.fields and run.result.reactions
        if case.startswith("P0"):
            assert run.decision == "NOT_RUN" and all(v == "PASS" for k, v in decisions.items() if k != "factorization")
            np.testing.assert_allclose(s.values(t.lifted_solution), prescribed, rtol=1e-12, atol=1e-18)
        else:
            assert run.decision == "FAIL" and decisions["engine"] == decisions["assembled"] == "FAIL"
        with pytest.raises(ValueError):
            replace(run, decision="PASS").verify()
        with pytest.raises(ValueError):
            replace(run.solution, trace=replace(t, raw_solution=t.engine_rhs)).verify()
        print("ROUTE", case, run.decision, decisions, run.seal.sha256, flush=True)
        save_evidence(s, case, "TEST DOUBLE / fixed state only / no FEM factorization")
    assert len(calls) == 3


def test_engine_exception_aborts(monkeypatch):
    seen = []

    def fail(store, matrix, rhs):
        seen.append((store, matrix))
        raise ArithmeticError("synthetic engine interruption")

    monkeypatch.setattr(solver, "binary_engine", fail)
    model, auth = shell("D")
    with pytest.raises(ExperimentalShellError, match="MITC4D_PUBLIC_EXCLUDED"):
        results.execute_native(model, authority=auth, allow_experimental=True)
    assert not seen
    # Exercise rollback on the admitted internal fixed-state fixture only.
    with pytest.raises(ArithmeticError, match="interruption"):
        results.execute_native(plate(), q12=RESOURCE, allow_experimental=True)
    assert len(seen) == 1
    store, ref = seen[0]
    with pytest.raises(RuntimeError):
        store.bytes(ref)
    with pytest.raises(RuntimeError):
        store.inventory()
