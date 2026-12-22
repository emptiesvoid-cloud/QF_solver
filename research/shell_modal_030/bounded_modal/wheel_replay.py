"""Pass sealed algebraic fixtures through an installed API or CLI, without FEM."""

import argparse
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix

import solveur
from solveur.api import load_model, preflight_model, solve_model
from solveur.cli.main import main as cli
from solveur.core.analyses import mitc4_modal_exact as exact, modal
from solveur.core.analyses import modal_residual_validation as general
from solveur.core.errors import ExitCode, InputValidationError, ModalResidualValidationError
from solveur.io.model_writer import model_to_dict
from solveur.verification.mitc4_modal import Mitc4ModalCantileverStudy

from probe import ZIP_SHA, read_trial, sha


class Fixture:
    def __init__(self, archive, receipt):
        k, m, self.old_values, self.old_modes, self.values, self.modes = read_trial(archive, receipt)
        self.k, self.m = csr_matrix(k), csr_matrix(m)
        self.global_operator = csr_matrix((510, 510))
        self.physical = np.array([i for i in range(30, 510) if i % 6 != 5])
        self.forbid_assembly = False
        self.performed = 1
        self.observed = []

    def install(self, stack):
        stack.enter_context(patch.object(modal.GlobalAssembler, "assemble_stiffness_and_mass",
                                         side_effect=self.inject_assembly))
        stack.enter_context(patch.object(modal.GlobalAssembler, "assemble_stiffness",
                                         side_effect=AssertionError("Unexpected stiffness assembly")))
        stack.enter_context(patch.object(modal.DynamicDofReducer, "from_system", side_effect=self.inject_reduction))
        stack.enter_context(patch.object(modal.ModalAnalysisSolver, "_solve_eigenproblem",
                                         side_effect=self.inject_eigh))
        stack.enter_context(patch.object(modal, "_refine_eigenpairs", side_effect=self.inject_refinement))
        stack.enter_context(patch.object(modal.SolverAudit, "from_state", side_effect=self.audit))
        stack.enter_context(patch.object(modal, "validate_witness", side_effect=self.observe_guard))

    def inject_assembly(self, model, dofs):
        assert not self.forbid_assembly and dofs.ndof == 510
        return self.global_operator, self.global_operator, {}, {}

    def inject_reduction(self, model, dofs, mass, stiffness, fixed):
        np.testing.assert_array_equal(fixed, np.arange(30))

        def expand(vector):
            full = np.zeros(510)
            full[self.physical] = vector
            return full

        return SimpleNamespace(
            stiffness=self.k, mass=self.m, free=np.arange(30, 510), reduced_size=400, diagnostics={},
            expand_state=expand, reduce_state=lambda full: full[self.physical],
        )

    def inject_eigh(self, k, m, modes, method, **kwargs):
        assert k is self.k and m is self.m and modes == 4 and method == "eigh"
        return self.old_values, self.old_modes, method

    def inject_refinement(self, k, m, values, modes, *, iterations):
        assert k is self.k and m is self.m and iterations == 1
        np.testing.assert_array_equal(values, self.old_values)
        np.testing.assert_array_equal(modes, self.old_modes)
        return dict(values=self.values, vectors=self.modes, iterations_performed=self.performed,
                    maximum_residual_before=0., maximum_residual_after=0.)

    def audit(self, *, model, dofs, report, **kwargs):
        return modal.SolverAudit("modal", "eigh", model.node_count, len(model.elements), dofs.ndof, report.status)

    def observe_guard(self, k, m, values, vectors, **kwargs):
        assert k is self.k and m is self.m and values is self.values and vectors is self.modes
        decision = exact.validate_witness(k, m, values, vectors, **kwargs)
        self.observed.append(decision.to_dict())
        return decision


def frozen_input():
    model, _ = Mitc4ModalCantileverStudy().build_model(16, 4)
    model.analysis.parameters.update(modal_eigenpair_refinement_iterations=1, **{exact.OPTION: True})
    return model_to_dict(model)


def changed_inputs(data):
    material = deepcopy(data)
    material["materials"]["skin"]["E"] *= 1.01
    supports = deepcopy(data)
    supports["fixed_dofs"].pop()
    mesh = deepcopy(data)
    mesh["nodes"][-1][0] -= 0.001
    method = deepcopy(data)
    method["analysis"]["method"] = "eigsh"
    analysis = deepcopy(data)
    analysis["analysis"]["type"] = "linear_static"
    analysis["analysis"]["method"] = "spsolve"
    yield from (("mesh", mesh), ("material", material), ("supports", supports), ("method", method),
                ("analysis", analysis))
    for key, value in (("modes", 3), ("modal_eigenpair_refinement_iterations", 0),
                       ("modal_residual_failure_tolerance", 1e-8), (exact.OPTION, "true")):
        changed = deepcopy(data)
        changed["analysis"]["parameters"][key] = value
        yield key, changed


def invoke(arm, model_path, output):
    if arm == "api":
        try:
            result = solve_model(load_model(model_path))
        except (ModalResidualValidationError, InputValidationError) as exc:
            return {"exit_code": int(exc.exit_code), "details": str(exc),
                    "validation": exc.diagnostics if isinstance(exc, ModalResidualValidationError) else None}
        return {"exit_code": 0, "validation": result.solver["modal_residual_validation"]}
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = cli(["solve", "--input", str(model_path), "--output", str(output)])
    if code == 0:
        document = json.loads(output.read_bytes())
        return {"exit_code": code, "validation": document["solver"]["modal_residual_validation"]}
    assert not output.exists()
    lines = stderr.getvalue().splitlines()
    validation = json.loads(lines[-1])["diagnostics"] if lines[-1].startswith("{") else None
    return {"exit_code": code, "details": stderr.getvalue(), "validation": validation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=("api", "cli"), required=True)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    origin = Path(solveur.__file__).resolve()
    assert origin.is_relative_to(Path(sys.prefix).resolve()) and "site-packages" in origin.parts
    assert general.MAX_DIMENSION == 128 and general.MAX_STORED_TERMS == 1024
    folder = args.output.parent / args.arm
    folder.mkdir(exist_ok=False)
    data = frozen_input()
    fixture = Fixture(args.archive, args.receipt)

    def run(name, payload):
        model = folder / f"{name}.input.json"
        model.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
        return invoke(args.arm, model, folder / f"{name}.output.json")

    with ExitStack() as stack:
        fixture.install(stack)
        results = {"scoped": run("scoped", data)}
        assert results["scoped"]["exit_code"] == 0
        assert len(fixture.observed) == 1 and fixture.observed[0] == results["scoped"]["validation"]
        assert fixture.observed[0]["status"] == "PASS_CERTIFIED" and len(fixture.observed[0]["checks"]) == 4
        model_path = folder / "scoped.input.json"
        scope = preflight_model(load_model(model_path))
        assert scope.status == "EXPERIMENTAL_ROUTE" and scope.qualified_scope is None
        if args.arm == "cli":
            scope_stdout = StringIO()
            with redirect_stdout(scope_stdout):
                assert cli(["qualification-scope", "--input", str(model_path)]) == 1
            results["cli_scope"] = json.loads(scope_stdout.getvalue())
            assert results["cli_scope"]["verdict"] == "NOT_QUALIFIED_BY_SCOPE"

        disabled = deepcopy(data)
        disabled["analysis"]["parameters"].pop(exact.OPTION)
        results["default"] = run("default", disabled)
        disabled["analysis"]["parameters"][exact.OPTION] = False
        results["explicit_false"] = run("explicit_false", disabled)
        for key in ("default", "explicit_false"):
            assert results[key]["validation"]["reason"] == "dimension_budget"
        assert len(fixture.observed) == 1

        fixture.forbid_assembly = True
        for name, payload in changed_inputs(data):
            results[name] = run(name, payload)
            assert results[name]["exit_code"] == int(ExitCode.INPUT_OR_MESH)
            assert exact.OPTION in results[name]["details"]
        fixture.forbid_assembly = False
        assert len(fixture.observed) == 1

        k = fixture.k
        fixture.k = k.copy()
        fixture.k.data[0] *= 1.001
        results["changed_operator"] = run("changed_operator", data)
        assert results["changed_operator"]["validation"]["reason"] == "witness_operator_identity"
        fixture.k = k
        fixture.performed = 0
        results["missing_refinement"] = run("missing_refinement", data)
        assert results["missing_refinement"]["validation"]["reason"] == "witness_runtime_route"
        fixture.performed = 1
        fixture.values, fixture.modes = fixture.old_values, fixture.old_modes
        results["initial_pairs"] = run("initial_pairs", data)
        assert results["initial_pairs"]["validation"]["status"] == "FAIL"

    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"arm": args.arm, "fixture_archive_sha256": ZIP_SHA,
                   "installed_origin": str(origin), "guard_sha256": sha(Path(exact.__file__).read_bytes()),
                   "physical_attempts": 0, "scope": scope.status, "validation_calls": len(fixture.observed),
                   "results": results}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
