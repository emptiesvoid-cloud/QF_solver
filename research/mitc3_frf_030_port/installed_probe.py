"""Probe the installed API and console entry point without assembling or solving FEM."""
import argparse
from copy import deepcopy
from importlib.metadata import distribution
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from scipy.sparse import csr_matrix
import solveur
from solveur.api import load_model, solve_model
from solveur.compatibility import preflight_model
from solveur.core.analyses.harmonic import HarmonicResponseSolver
from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.errors import InputValidationError, NumericalConvergenceError
from solveur.core.results import HarmonicResult
from solveur.core.solvers import linear
from solveur.elements.registry import ElementRegistry
from solveur.elements.shell.mitc3 import Mitc3ShellElement
from solveur.mesh.validation import MeshReport

OPTION = "experimental_exact_mitc3_guard"
TIP = tuple(range(168, 175))
GRID = [0.8225, 2.0563, 4.1126, 6.1689]


class ProbeStop(Exception):
    """Stop before the sparse solve."""


def extract_tip(data):
    assert data["status"] == "PASS" and data["method"] == "direct_frequency"
    assert (data["node_count"], data["element_count"]) == (175, 288)
    rows = data["frequency_response"]
    assert [row["frequency_hz"] for row in rows] == GRID
    means = []
    for row in rows:
        signed_tip = {}
        for nodal in row["displacements"]:
            node = nodal["node"]
            if node in TIP:
                assert node not in signed_tip
                uz = nodal["dofs"]["UZ"]
                signed_tip[node] = complex(uz["real"], uz["imag"])
        assert set(signed_tip) == set(TIP)
        mean = complex(np.mean([signed_tip[n] for n in TIP]))
        assert np.isfinite(mean)
        means.append([mean.real, mean.imag])
    return means


def probe_route(frozen):
    entry = next(ep for ep in distribution("qf-solver").entry_points if ep.name == "qf-solver").load()
    observed = []
    original = HarmonicResponseSolver.solve

    def track(solver, model):
        observed.append((model.analysis.method, solver.experimental_exact_mitc3_guard))
        return original(solver, model)

    def inputs():
        yield "absent", None, {}, None, False
        yield "off", False, {}, None, False
        yield "on", True, {}, None, True
        yield "string", "true", {}, None, "must be a boolean"
        yield "integer", 1, {}, None, "must be a boolean"
        for method in ("harmonic_direct", "modal_superposition"):
            yield method, True, {"method": method}, None, "requires harmonic_response/direct_frequency"
        for key in ("residual_failure_tolerance", "harmonic_residual_failure_tolerance"):
            yield key, True, {"parameters": {key: 1e-6}}, None, "requires MITC3 direct_frequency at 1e-7"
        yield "other_element", True, {}, {"type": "MITC4", "nodes": [0, 7, 8, 1], "material": "skin"}, "requires MITC3 direct_frequency at 1e-7"

    checked = {}
    stiffness, mass = csr_matrix([[1.0]]), csr_matrix((1, 1))
    load = np.ones(1)
    reducer = SimpleNamespace(stiffness=stiffness, mass=mass, free=[0], reduce_load=lambda values: values)
    with tempfile.TemporaryDirectory() as work:
        source, output = (Path(work) / name for name in ("model.json", "result.json"))
        for name, flag, changes, element, expect in inputs():
            data = deepcopy(frozen)
            if "method" in changes:
                data["analysis"]["method"] = changes["method"]
            data["analysis"]["parameters"].update(changes.get("parameters", {}))
            if flag is not None:
                data["analysis"]["parameters"][OPTION] = flag
            if element is not None:
                data["elements"][0] = element
            source.write_text(json.dumps(data), encoding="utf-8")
            # Exercise the in-memory API as well as a fresh JSON load by the CLI.
            model = load_model(source)
            if name == "on":
                report = preflight_model(model)
                assert {r.status for r in report.results} == {"EXPERIMENTAL_ROUTE"}
                assert {e.type for e in model.elements} == {"MITC3"}
                assert ElementRegistry.get("MITC3").factory is Mitc3ShellElement
            argv = ["--debug", "solve", "--input", str(source), "--output", str(output)]
            for call in (lambda: solve_model(model), lambda: entry(argv)):
                with patch.object(HarmonicResponseSolver, "solve", track), patch.object(
                    GlobalAssembler, "assemble_stiffness_and_mass", return_value=(stiffness, mass, {}, {})
                ) as assembly, patch.object(GlobalAssembler, "assemble_loads", return_value=load), patch.object(
                    DynamicDofReducer, "from_system", return_value=reducer
                ), patch.object(linear.LinearSystemSolver, "solve_complex", side_effect=ProbeStop) as solve:
                    try:
                        call()
                    except ProbeStop:
                        assert type(expect) is bool and observed[-1] == ("direct_frequency", expect)
                        assert assembly.call_count == 1
                        assert solve.call_count == 1
                        assert solve.call_args.kwargs.get("experimental_exact_residual", False) is expect
                    except InputValidationError as exc:
                        assert isinstance(expect, str) and expect in str(exc)
                        assert not assembly.called and not solve.called
                    else:
                        raise AssertionError(f"Unexpected completion for {name}")
                assert not output.exists()
            checked[name] = expect
        source.write_text(json.dumps(frozen), encoding="utf-8")
        dofs = load_model(source).dof_manager()
        assert frozen["analysis"]["parameters"]["frequencies_hz"] == GRID
        vector = np.zeros(dofs.ndof, dtype=complex)
        values = [-n + (n % 3) * 1j for n in TIP]
        vector[[dofs.index(node, "UZ") for node in TIP]] = values
        fixture_result = HarmonicResult("PASS", np.array(GRID), [vector] * 4, dofs, MeshReport("PASS"), 175, 288)
        mean = np.mean(values)
        assert extract_tip(fixture_result.to_dict()) == [[mean.real, mean.imag]] * 4
    return checked


def guard(matrix, rhs, solution, enabled, decision):
    events = []
    with patch.object(linear, "spsolve", return_value=solution) as solve:
        try:
            actual, _ = linear.LinearSystemSolver().solve_complex(
                matrix, rhs, experimental_exact_residual=enabled, guard_observer=events.append
            )
        except NumericalConvergenceError:
            assert decision.startswith("REJECT")
        else:
            assert decision.startswith("ACCEPT") and np.array_equal(actual, solution)
        assert solve.call_count == 1
    assert len(events) == 1 and events[0]["decision"] == decision
    return events[0]


def probe_guard(capture):
    from hashlib import sha256

    assert sha256(capture.read_bytes()).hexdigest() == "2034f523bfde992babb0737723dd495094f1f8c61da2aeafb47ce297296074ac"
    with np.load(capture, allow_pickle=False) as data:
        a = csr_matrix((data["A_data"], data["A_indices"], data["A_indptr"]), shape=tuple(data["A_shape"]))
        operands = a, data["rhs"], data["solution"]
        historical = guard(*operands, False, "REJECT_BOUND")
        exact = guard(*operands, True, "ACCEPT_EXACT")
    large = 2.0**53
    a = csr_matrix([[large * 1j, 0.5 + 0.5j, -large * 1j], [0, 1, 0], [0, 0, 1]])
    x = np.full(3, 1 + 1j)
    b = np.array([0, 1 + 1j, 1 + 1j])
    hidden = guard(a, b, x, True, "REJECT_EXACT")
    assert historical["upper_bound"] == exact["upper_bound"] == 6.118283075959763e-7
    assert float(exact["precise_relative"]) == 2.3409196175380627e-10
    assert hidden["relative"] == 0 and np.isclose(float(hidden["precise_relative"]), 1 / np.sqrt(5))
    return dict(historical=historical, exact=exact, hidden_complex=hidden)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    origin = Path(solveur.__file__).resolve()
    assert origin.is_relative_to(Path(sys.prefix).resolve()) and "site-packages" in origin.parts
    with ZipFile(args.archive) as z:
        frozen = json.loads(z.read("native/model.json"))
    executable = Path(sys.executable).with_name("qf-solver.exe")
    version = subprocess.check_output([executable, "--version"], text=True).strip()
    print(json.dumps(dict(package_origin=str(origin), cli_version=version, routes=probe_route(frozen),
                          guard=probe_guard(args.capture), synthetic_serialization="PASS"), indent=2))
