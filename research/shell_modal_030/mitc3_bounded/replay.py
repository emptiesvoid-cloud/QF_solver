"""Verify the sealed MITC3 modal R2 operands and replay the installed guard without FEM."""

import argparse
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import site
import sys
from threading import Event, Thread
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import psutil
import scipy
from scipy.sparse import csr_matrix

import solveur
from solveur.api import load_model, preflight_model, solve_model
from solveur.cli.main import main as cli
from solveur.core.analyses import bounded_modal_exact as bounded
from solveur.core.analyses import mitc3_modal_exact as exact
from solveur.core.analyses import modal, modal_residual_validation as native
from solveur.core.errors import InputValidationError, ModalResidualValidationError


ZIP_SHA = "2273a941e54875aa5b0b29dc118f5ec9ef38e127300014ce81008321908087aa"
RECEIPT_SHA = "ddcdfb78ca9632c479e7267883144aed1df1b8535316ad59772ff8233427feb5"
OPERANDS_SHA = "7a70ae7c47142101240234a99e143906428a9c3a20ce33eaa35a016824673941"
ORACLE_SHA = "73a8f68cac75ec756c7be14facf047200a2e9643a6420d48f37e213b5aa670df"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_fixture(archive_path):
    assert sha(archive_path.read_bytes()) == ZIP_SHA
    with ZipFile(archive_path) as archive:
        receipt_bytes = archive.read("receipt.json")
        assert sha(receipt_bytes) == RECEIPT_SHA
        receipt = json.loads(receipt_bytes)
        assert receipt["receipt_id"] == "dev-e96b4a59bec7" and receipt["state"] == "EXECUTED"
        capture = {row["path"]: archive.read("capture/" + row["path"]) for row in receipt["inventory"]}
        for row in receipt["inventory"]:
            raw = capture[row["path"]]
            assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
    operands = capture["qf/modal-operands.npz"]
    assert sha(operands) == OPERANDS_SHA == json.loads(capture["qf/capture-receipt.json"])["operand_sha256"]
    with np.load(BytesIO(operands), allow_pickle=False) as arrays:
        shape = tuple(arrays["shape"])
        k, m = (csr_matrix(tuple(arrays[p + "_" + key] for key in ("data", "indices", "indptr")), shape=shape)
                for p in ("k", "m"))
        values, vectors = arrays["values"], arrays["vectors"]
        assert shape == (840, 840) and vectors.shape == (840, 7) and values.shape == (7,)
        assert float(arrays["tolerance"]) == exact.TOLERANCE
    assert [row["eigenvalue"] for row in json.loads(capture["qf/qf-result.json"])["modes"]] == values.tolist()
    return json.loads(capture["inputs/qf-modal.json"]), (k, m, values, vectors)


def numerical_checks(operands, oracle_path):
    oracle_bytes = oracle_path.read_bytes()
    assert sha(oracle_bytes) == ORACLE_SHA
    oracle = json.loads(oracle_bytes)
    assert oracle["operands_sha256"] == OPERANDS_SHA and oracle["native_threshold"] == exact.TOLERANCE
    process = psutil.Process()
    durations, rss = [], []
    for _ in range(7):
        samples = [process.memory_info().rss]
        stop = Event()

        def watch():
            while not stop.wait(0.002):
                samples.append(process.memory_info().rss)

        poller = Thread(target=watch)
        poller.start()
        start = perf_counter()
        try:
            result = exact.validate_witness(*operands, method="eigh", iterations=0, tolerance=exact.TOLERANCE)
            durations.append(perf_counter() - start)
        finally:
            stop.set()
            poller.join()
        samples.append(process.memory_info().rss)
        rss.append({"start": samples[0], "peak": max(samples), "delta": max(samples) - samples[0],
                    "samples": len(samples)})
        assert result.status == "PASS_CERTIFIED" and len(result.checks) == 7
        for check, reference in zip(result.checks, oracle["checks"], strict=True):
            assert check.status == "PASS_CERTIFIED" and reference["decision"] == "PASS"
            assert Fraction(check.residual_ratio_squared) == Fraction(reference["ratio_squared"])

    def evaluate(*args, limits=exact.LIMITS, seconds=exact.LIMITS.seconds):
        return bounded.evaluate_bounded(*args, limits=limits, tolerance=exact.TOLERANCE, seconds=seconds)

    tol = exact.TOLERANCE
    k = csr_matrix([[1., 0.], [0., 0.]])
    values, vectors = np.ones(1), np.full((2, 1), 2.**-10)
    boundary = {}
    for name, delta, expected in (
        ("far_below", tol / 2, "PASS_CERTIFIED"),
        ("previous_binary64", np.nextafter(tol, 0), "PASS_CERTIFIED"),
        ("equality", tol, "PASS_CERTIFIED"),
        ("next_binary64", np.nextafter(tol, np.inf), "FAIL"),
        ("far_above", 2 * tol, "FAIL"),
    ):
        m = csr_matrix([[1., -delta], [0., 0.]])
        check = evaluate(k, m, values, vectors)
        general = native.validate_modal_eigenpairs(k, m, values, vectors, tol)
        assert check.status == general.status == expected
        ratio = Fraction(check.checks[0].residual_ratio_squared)
        assert ratio == Fraction(general.checks[0].residual_ratio_squared) == Fraction(float(delta))**2
        boundary[name] = {"binary64": float(delta).hex(), "status": check.status}

    budgets = {}
    for changes, reason in (
        ({"dimension": 839}, "witness_size_budget"),
        ({"pairs": 6}, "witness_size_budget"),
        ({"terms": 120_000}, "witness_term_budget"),
        ({"terms": 130_000}, "witness_work_budget"),
        ({"operations": result.operation_count - 1}, "witness_work_budget"),
        ({"bits": 128}, "witness_integer_budget"),
        ({"estimated_bytes": 1}, "witness_memory_budget"),
        ({"seconds": 0.0}, "witness_time_budget"),
    ):
        stopped = evaluate(*operands, limits=replace(exact.LIMITS, **changes))
        assert (stopped.status, stopped.reason, stopped.checks) == ("INCONCLUSIVE", reason, ())
        budgets[next(iter(changes)) + "_" + str(next(iter(changes.values())))] = stopped.to_dict()
    zero = csr_matrix((2, 2))
    zero_reference = evaluate(zero, zero, values, vectors)
    assert (zero_reference.status, zero_reference.reason, zero_reference.checks) == (
        "INCONCLUSIVE", "witness_zero_reference", (),
    )
    # Also exhaust the deadline after a pair was certified, to check that no partial result escapes.
    clock = [0.]
    pair_check = bounded._pair_check

    def finish_first_pair(*args):
        check = pair_check(*args)
        clock[0] = exact.LIMITS.seconds
        return check

    with patch.object(bounded, "perf_counter", side_effect=lambda: clock[0]), \
            patch.object(bounded, "_pair_check", side_effect=finish_first_pair):
        stopped = evaluate(k, k, np.ones(2), np.ones((2, 2)))
    assert (stopped.status, stopped.reason, stopped.checks) == ("INCONCLUSIVE", "witness_time_budget", ())
    budgets["deadline_after_first_pair"] = stopped.to_dict()
    return {"guard": result.to_dict(), "boundary": boundary, "budgets": budgets,
            "zero_reference": zero_reference.to_dict(),
            "durations_seconds": durations, "rss_bytes": rss,
            "csr_terms": [matrix.nnz for matrix in operands[:2]], "oracle_sha256": ORACLE_SHA}


def installed_route(arm, directory, data, operands):
    directory.mkdir()
    model_data = deepcopy(data)
    model_data["analysis"]["parameters"][exact.OPTION] = True
    calls = []
    results = {}
    k, m, values, vectors = operands
    trial = SimpleNamespace(stiffness=k, mass=m, values=values, allow_dispatch=True)
    full_size = 1050
    physical = np.array([i for i in range(42, full_size) if i % 6 != 5])
    dummy = csr_matrix((full_size, full_size))

    def assemble(model, dofs):
        assert trial.allow_dispatch and dofs.ndof == full_size
        return dummy, dummy, {}, {}

    def reduce(model, dofs, mass, stiffness, fixed):
        np.testing.assert_array_equal(fixed, np.arange(42))

        def expand(vector):
            full = np.zeros(full_size)
            full[physical] = vector
            return full

        return SimpleNamespace(
            stiffness=trial.stiffness, mass=trial.mass, free=np.arange(42, full_size), reduced_size=840,
            diagnostics={}, expand_state=expand, reduce_state=lambda full: full[physical],
        )

    def pairs(stiffness, mass, count, method, **kwargs):
        assert stiffness is trial.stiffness and mass is trial.mass and count == 7 and method == "eigh"
        return trial.values, vectors, method

    def audit(*, model, dofs, report, **kwargs):
        return modal.SolverAudit("modal", "eigh", model.node_count, len(model.elements), dofs.ndof, report.status)

    validate = exact.validate_witness

    def record(stiffness, mass, eigenvalues, modes, **kwargs):
        assert stiffness is trial.stiffness and mass is trial.mass
        np.testing.assert_array_equal(eigenvalues, trial.values)
        np.testing.assert_array_equal(modes, vectors)
        assert kwargs == {"method": "eigh", "iterations": 0, "tolerance": exact.TOLERANCE}
        decision = validate(stiffness, mass, eigenvalues, modes, **kwargs)
        calls.append(decision.to_dict())
        return decision

    def run(name, payload):
        model_path = directory / (name + ".input.json")
        output = directory / (name + ".output.json")
        model_path.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
        if arm == "api":
            try:
                result = solve_model(load_model(model_path))
            except InputValidationError as exc:
                return {"exit_code": int(exc.exit_code), "details": str(exc)}
            except ModalResidualValidationError as exc:
                return {"exit_code": int(exc.exit_code), "validation": exc.diagnostics}
            return {"exit_code": 0, "validation": result.solver["modal_residual_validation"], "status": result.status}
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = cli(["solve", "--input", str(model_path), "--output", str(output)])
        if code == 0:
            result = json.loads(output.read_bytes())
            return {"exit_code": 0, "validation": result["solver"]["modal_residual_validation"],
                    "status": result["status"]}
        text = stderr.getvalue()
        lines = text.splitlines()
        validation = json.loads(lines[-1])["diagnostics"] if lines and lines[-1].startswith("{") else None
        return {"exit_code": code, "details": text, "validation": validation}

    with ExitStack() as stack:
        stack.enter_context(patch.object(modal.GlobalAssembler, "assemble_stiffness_and_mass", side_effect=assemble))
        stack.enter_context(patch.object(modal.GlobalAssembler, "assemble_stiffness",
                                         side_effect=AssertionError("Unexpected stiffness assembly")))
        stack.enter_context(patch.object(modal.DynamicDofReducer, "from_system", side_effect=reduce))
        stack.enter_context(patch.object(modal.ModalAnalysisSolver, "_solve_eigenproblem", side_effect=pairs))
        stack.enter_context(patch.object(modal.SolverAudit, "from_state", side_effect=audit))
        stack.enter_context(patch.object(exact, "validate_witness", side_effect=record))
        results["frozen"] = run("frozen", model_data)
        assert results["frozen"]["exit_code"] == 0 and results["frozen"]["status"] == "PASS"
        assert results["frozen"]["validation"] == calls[0] and calls[0]["status"] == "PASS_CERTIFIED"
        frozen_path = directory / "frozen.input.json"
        scope = preflight_model(load_model(frozen_path))
        assert scope.status == "EXPERIMENTAL_ROUTE" and scope.qualified_scope is None
        if arm == "cli":
            output = StringIO()
            with redirect_stdout(output):
                assert cli(["qualification-scope", "--input", str(frozen_path)]) == 1
            results["cli_scope"] = json.loads(output.getvalue())
            assert results["cli_scope"]["verdict"] == "NOT_QUALIFIED_BY_SCOPE"

        missing = deepcopy(data)
        results["default"] = run("default", missing)
        missing["analysis"]["parameters"][exact.OPTION] = False
        results["disabled"] = run("disabled", missing)
        for name in ("default", "disabled"):
            assert results[name]["validation"]["reason"] == "dimension_budget"
            assert results[name]["status"] == "INCONCLUSIVE"
        assert len(calls) == 1
        trial.allow_dispatch = False
        for name, alter in (
            ("mesh", lambda d: d["nodes"][-1].__setitem__(0, 0.999)),
            ("material", lambda d: d["materials"]["skin"].__setitem__("density", 2701.)),
            ("supports", lambda d: d["fixed_dofs"].pop()),
            ("analysis", lambda d: d["analysis"].update(
                type="linear_static", method="spsolve", parameters={exact.OPTION: True},
            )),
            ("method", lambda d: d["analysis"].update(method="eigsh")),
            ("modes", lambda d: d["analysis"]["parameters"].update(modes=6)),
            ("threshold", lambda d: d["analysis"]["parameters"].update(modal_residual_failure_tolerance=1e-8)),
            ("refinement", lambda d: d["analysis"]["parameters"].update(modal_eigenpair_refinement_iterations=1)),
            ("non_boolean", lambda d: d["analysis"]["parameters"].update({exact.OPTION: "true"})),
        ):
            changed = deepcopy(model_data)
            alter(changed)
            results[name] = run(name, changed)
            assert results[name]["exit_code"] != 0 and exact.OPTION in results[name]["details"]
        assert len(calls) == 1
        trial.allow_dispatch = True
        trial.stiffness = k.copy()
        trial.stiffness.data[0] += 1.
        results["changed_stiffness"] = run("changed_stiffness", model_data)
        assert results["changed_stiffness"]["validation"]["reason"] == "witness_operator_identity"
        trial.stiffness = k
        with patch.object(exact, "LIMITS", replace(exact.LIMITS, operations=1)):
            results["exhausted_budget"] = run("exhausted_budget", model_data)
        incomplete = results["exhausted_budget"]["validation"]
        assert incomplete["status"] == "INCONCLUSIVE" and incomplete["reason"] == "witness_work_budget"
        assert not incomplete["checks"] and results["exhausted_budget"]["exit_code"] != 0
        trial.values = 1.01 * values
        results["invalid_pairs"] = run("invalid_pairs", model_data)
        assert results["invalid_pairs"]["validation"]["status"] == "FAIL"
        assert len(calls) == 4
    return {"scope": scope.status, "validation_calls": len(calls), "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=("numerical", "api", "cli"), required=True)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--oracle", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    origin = Path(solveur.__file__).resolve()
    assert origin.is_relative_to(Path(sys.prefix).resolve()) and "site-packages" in origin.parts
    assert native.MAX_DIMENSION == 128
    data, operands = load_fixture(args.archive)
    results = (numerical_checks(operands, args.oracle) if args.arm == "numerical"
               else installed_route(args.arm, args.output.with_suffix(""), data, operands))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"arm": args.arm, "archive_sha256": ZIP_SHA, "operands_sha256": OPERANDS_SHA,
                   "physical_attempts": 0, "environment": {
                       "python": sys.version, "executable": sys.executable, "base_executable": sys._base_executable,
                       "user_site": site.getusersitepackages(), "user_site_enabled": site.ENABLE_USER_SITE,
                       "numpy": [np.__version__, np.__file__], "scipy": [scipy.__version__, scipy.__file__],
                       "solveur": str(origin), "guard_sha256": sha(Path(exact.__file__).read_bytes()),
                       "arithmetic_sha256": sha(Path(bounded.__file__).read_bytes()),
                   }, **results}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
