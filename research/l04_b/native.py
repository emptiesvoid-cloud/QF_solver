"""Verify the frozen installation, invoke the public route once, or read accepted states."""

import hashlib
import json
import platform
from pathlib import Path
import sys
import traceback
from importlib.metadata import version
from zipfile import ZipFile

import numpy as np
import solveur
from scipy.sparse import issparse
from threadpoolctl import threadpool_info
from solveur.api.public import assess_result, load_model, save_result, solve_model
from solveur.core.analyses.geometric_nonlinear_controls import GeometricNonlinearControls
from solveur.core.assembly.geometric import build_total_lagrangian_assembly
from solveur.core.assembly.nonlinear import assemble_internal_tangent, build_nonlinear_assembly_plan
from solveur.core.errors import InputValidationError
from solveur.core.nonlinear.controls import NonlinearSolverOptions, validated_load_path
from solveur.core.qualification import verification_profile
from solveur.io.nonlinear_checkpoint import NpzNonlinearCheckpointStore

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False, sort_keys=True) + "\n", encoding="utf-8")


def origin(root):
    wheel = next((root / "wheel").glob("qf_solver-*.whl"))
    package = Path(solveur.__file__).resolve().parent
    expected = root / "venv/Lib/site-packages/solveur"
    assert package == expected and not Path.cwd().is_relative_to(REPO)
    assert version("qf-solver") == "0.3.0"
    assert sys.flags.isolated and sys.flags.dont_write_bytecode
    inventory = {}
    with ZipFile(wheel) as built, ZipFile(root / "source.zip") as git:
        members = {n for n in built.namelist()
                   if n.startswith(("solveur/", "qf_solver/")) and n.endswith(".py")}
        source = {n[4:] for n in git.namelist()
                  if n.startswith(("src/solveur/", "src/qf_solver/")) and n.endswith(".py")}
        installed = {f.relative_to(package.parent).as_posix()
                     for library in (package, package.parent / "qf_solver") for f in library.rglob("*.py")}
        assert members == source == installed
        assert not any(n.split("/")[-1] in {"c48_assembly.py", "c48_guard.py", "c48_scope.py"} for n in members)
        for name in sorted(members):
            payload = git.read(f"src/{name}")
            assert payload == built.read(name) == (package.parent / name).read_bytes(), name
            inventory[name] = hashlib.sha256(payload).hexdigest()
    pools = threadpool_info()
    assert pools and all(p["num_threads"] == 1 for p in pools)
    return {
        "wheel": wheel.name, "wheel_sha256": sha(wheel), "source_archive_sha256": sha(root / "source.zip"),
        "python": platform.python_version(), "platform": platform.platform(),
        "distribution": version("qf-solver"), "numpy": version("numpy"), "scipy": version("scipy"),
        "threadpools": [{k: p[k] for k in ("internal_api", "num_threads", "version")} for p in pools],
        "import_origin": "isolated venv/Lib/site-packages/solveur/__init__.py",
        "module_sha256_git_wheel_installed": inventory,
    }


def imported_modules(root):
    package = root / "venv/Lib/site-packages"
    modules = {}
    for name, module in sorted(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename is not None and name.split(".")[0] in {"qf_solver", "solveur"}:
            path = Path(filename).resolve()
            modules[name] = path.relative_to(package).as_posix()
    return modules


def preflight(root):
    refused = {}
    try:
        load_model(HERE / "REFUSED_GEOMETRIC_MODEL.json")
    except InputValidationError as error:
        assert "analysis.load_increments must be at least 6" in str(error)
        refused["public_loader"] = str(error)
    try:
        GeometricNonlinearControls(4)
    except ValueError as error:
        assert "load_increments must be at least 6" in str(error)
        refused["native_control"] = str(error)
    assert len(refused) == 2
    model = load_model(HERE / "MODEL.json")
    raw = json.loads((HERE / "MODEL.json").read_bytes())
    report = origin(root)
    dofs = model.dof_manager()
    assert np.array_equal(model.nodes, raw["nodes"])
    assert [list(e.nodes) for e in model.elements] == [e["nodes"] for e in raw["elements"]]
    assert len(model.elements) == 6 and model.node_count == 27 and dofs.ndof == 81
    for node in range(27):
        assert [dofs.index(node, axis) for axis in ("UX", "UY", "UZ")] == list(range(3 * node, 3 * node + 3))
    for condition, source in zip(model.fixed_dofs, raw["fixed_dofs"], strict=True):
        assert condition.node == source["node"] and list(condition.dofs) == source["dofs"]
    assert sum(len(c.dofs) for c in model.fixed_dofs) == 27
    assert len(model.loads) == len(raw["loads"]) == 5
    assert all((ld.node, ld.dof, ld.value) == (r["node"], r["dof"], r["value"])
               for ld, r in zip(model.loads, raw["loads"], strict=True))
    assert not model.distributed_loads and not model.contacts and not model.springs
    assert model.analysis.parameters == raw["analysis"]["parameters"]
    plan = build_nonlinear_assembly_plan(model, dofs)
    assert plan is not None
    options = NonlinearSolverOptions.from_parameters(model.analysis.parameters)
    assert list(validated_load_path(model.analysis.parameters, options.load_steps)) == [0.25, 0.5, 0.75, 1.0]
    assert not options.adaptive_load_steps and options.linear_method == "direct"
    from solveur.elements.solid.tet10 import Tet10Element

    reference = []
    for cell in plan.elements:
        kernel = cell.element
        coords = cell.coordinates
        determinants = Tet10Element.jacobian_determinants(coords)
        assert np.allclose(determinants, 0.001, rtol=0.0, atol=1e-16)
        assert kernel.nonlinear_quadrature == "hammer4"
        assert len(kernel._cached_reference_data(coords)) == 4
        reference.append({"minimum": float(determinants.min()), "maximum": float(determinants.max()),
                          "samples": int(determinants.size)})
    profile = verification_profile(model.verification_profile)
    assert plan.nonlinear_quadrature == "hammer4" and plan.kinematics == "total_lagrangian"
    report.update(reference_jacobians=reference, law=type(kernel.material).__name__,
                  quadrature="hammer4", policy=vars(profile),
                  nonlinear_options=vars(options), refused_geometric_route=refused,
                  imports=imported_modules(root))
    write(root / "PREFLIGHT.json", report)


def solve(root):
    expected = json.loads((root / "PREFLIGHT.json").read_bytes())
    current = origin(root)
    assert all(expected[key] == value for key, value in current.items())
    model = load_model(HERE / "MODEL.json")
    dense = []

    def trace(frame, event, result):
        if event != "call" or frame.f_code.co_name != "toarray":
            return
        matrix = frame.f_locals.get("self")
        if issparse(matrix) and tuple(matrix.shape) in {(81, 81), (54, 54)}:
            caller = frame.f_back
            dense.append({"shape": list(matrix.shape), "caller": caller.f_code.co_name,
                          "module": caller.f_globals.get("__name__")})

    with Path("native/public-call.json").open("x", encoding="utf-8") as file:
        json.dump({"route": "solveur.api.public.solve_model", "ordinal": 1,
                   "model_sha256": sha(HERE / "MODEL.json"), "wheel_sha256": current["wheel_sha256"]}, file)
    try:
        sys.setprofile(trace)
        try:
            result = solve_model(model)
        finally:
            sys.setprofile(None)
        save_result(result, "native/result.json")
        write(Path("native/policy.json"), assess_result(result, model))
    except Exception as error:
        if getattr(error, "result", None) is not None:
            save_result(error.result, "native/refused-result.json")
        write(Path("native/failure.json"), {"type": type(error).__name__, "message": str(error),
                                          "diagnostics": getattr(error, "diagnostics", None),
                                          "summary": getattr(error, "summary", None)})
        traceback.print_exc()
        raise
    finally:
        write(Path("native/runtime.json"), {"dense_global_or_reduced": dense, "imports": imported_modules(root)})


def readback(root):
    model = load_model(HERE / "MODEL.json")
    assembly = build_total_lagrangian_assembly(model)
    dofs = model.dof_manager()
    plan = build_nonlinear_assembly_plan(model, dofs)
    native = Path("native")
    store = NpzNonlinearCheckpointStore()
    records = []
    for checkpoint in sorted(native.glob("accepted.step*.npz")):
        state = store.load(checkpoint, model=model, expected_dofs=81)
        u = state.accepted_state.displacement
        force, matrix, _ = assemble_internal_tangent(model, dofs, u, {}, plan=plan)
        assert issparse(matrix) and tuple(matrix.shape) == (81, 81)
        points = [cell.element.integration_point_results(cell.coordinates, u[cell.global_dofs])
                  for cell in plan.elements]
        energy = assembly.strain_energy(u)
        records.append(dict(step=state.completed_step, p=state.accepted_state.load_factor,
                            checkpoint=checkpoint.name, sha256=sha(checkpoint),
                            displacement=u.tolist(), internal_force=force.tolist(), points=points,
                            energy=energy))
    write(native / "readback.json", records)


if __name__ == "__main__":
    stage, home = sys.argv[1:]
    actions = {"preflight": preflight, "solve": solve, "readback": readback}
    actions[stage](Path(home).resolve(strict=True))
