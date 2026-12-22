"""B1-faithful E1 preflight and fixed-state measurement. No solve in this module."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "l02_b1"))

import evidence as b1
import oracle as ref
import post as b1_post
import preflight as b1_mesh

CONTRACT = b1.load(HERE / "contract.json")


def package_identity(root):
    import qf_solver
    import scipy
    import scipy.sparse.linalg
    import solveur
    from importlib.metadata import version
    from threadpoolctl import threadpool_info

    wheel = root / "qf_solver-0.3.0-py3-none-any.whl"
    assert b1.sha(wheel) == CONTRACT["wheel_sha256"]
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.optimize == 0
    assert Path(sys.prefix).resolve() == (root / "venv").resolve()
    site = Path(sys.prefix) / "Lib/site-packages"
    assert all(Path(m.__file__).resolve().is_relative_to(site) for m in (np, scipy, solveur, qf_solver))
    versions = {k: version(k) for k in ("qf-solver", "numpy", "scipy", "matplotlib", "psutil", "threadpoolctl", "pytest")}
    assert versions == {"qf-solver": "0.3.0", "numpy": "2.2.6", "scipy": "1.15.2",
                        "matplotlib": "3.10.3", "psutil": "7.0.0", "threadpoolctl": "3.6.0", "pytest": "8.4.1"}
    with zipfile.ZipFile(wheel) as archive:
        members = {n: hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()
                   if n.startswith(("solveur/", "qf_solver/")) and not n.endswith("/")}
    assert len(members) == 569
    actual = {p.relative_to(site).as_posix() for pkg in ("solveur", "qf_solver")
              for p in (site/pkg).rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert set(members) == actual
    assert all(b1.sha(site/n) == dig for n, dig in members.items())
    pools = threadpool_info()
    assert pools and all(p["num_threads"] == 1 for p in pools)
    return dict(wheel_sha256=b1.sha(wheel), modules=members, python=sys.version, packages=versions,
                origin="dedicated venv, wheel bytes compared to installed package members",
                blas=[{key: p[key] for key in ("internal_api", "version", "num_threads", "architecture")
                       if key in p} for p in pools])


def preflight(root):
    from solveur.api.public import load_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.solvers import mitc4_static_lot07
    import inspect

    # Restrict the preflight process to loading, geometry, and the static route report.
    import solveur.api
    import solveur.api.public
    from unittest.mock import patch

    def forbidden(*args, **kwargs):
        raise RuntimeError("global resolution is forbidden in preflight")

    b1.save(root / "wheel-inventory.json", package_identity(root))
    c = CONTRACT["case"]
    root.mkdir(exist_ok=True)
    b1.save(root / "analytical.json", ref.check_oracle(c["t"]))
    historic = root / "i1-b1/campaign/models"
    n2 = b1.load(historic / "MITC4-T20-D/model.json")
    regular = b1.load(historic / "MITC4-T20-N3/model.json")
    with patch.object(solveur.api, "solve_model", forbidden), patch.object(solveur.api.public, "solve_model", forbidden):
        case = b1_mesh.preflight(root, c, {})
    folder = root / "models" / c["id"]
    model_path = folder / "model.json"
    payload = b1.load(model_path)
    for k in ("materials", "analysis", "verification_profile", "fixed_dofs", "elements", "units"):
        assert payload[k] == regular[k], k
    assert np.array_equal(b1_mesh.geometry({**c, "nx": 20, "ny": 16})[0], np.array(n2["nodes"]))
    xyz, conn = np.array(payload["nodes"]), np.array([e["nodes"] for e in payload["elements"]])
    nx, ny = c["nx"], c["ny"]
    i, j = np.indices((nx + 1, ny + 1))
    interior = (i > 0) & (i < nx) & (j > 0) & (j < ny)
    base = np.column_stack((i.ravel() / nx, j.ravel() * (0.8 / ny), np.zeros(i.size)))
    shift = np.column_stack(((0.1/nx * interior * (1-2*((i+j)%2))).ravel(),
                             (0.08/ny * interior * (1-2*(i%2))).ravel(), np.zeros(i.size)))
    displacement_difference = np.max(np.abs(xyz - base - shift))
    assert displacement_difference < 2e-16
    assert np.array_equal(xyz[~interior.ravel()], np.array(regular["nodes"])[~interior.ravel()])
    shape = __import__("crosscheck").shape
    corners_and_rules = set([(r,s) for r in (-1,1) for s in (-1,1)] + [(0,0)])
    for deg in (8,12):
        corners_and_rules.update((r,s) for r,s,_ in ref.rule(False,deg))
    corners_and_rules.update((r,s) for r,s,_ in ref.rule(False,"operator"))
    corners_and_rules.update(((0,-1),(0,1),(-1,0),(1,0)))
    xy = xyz[conn,:2]
    all_det = np.array([np.linalg.det(shape("MITC4",r,s)[1].T @ xy) for r,s in sorted(corners_and_rules)])
    assert np.min(all_det) > CONTRACT["limits"]["geometry_cov_ratio"]
    model = load_model(model_path)
    assert model_sha256(model) == case["loaded_sha256"]
    assert not mitc4_static_lot07.applies(model)
    assert len(inspect.signature(GlobalAssembler.fixed_indices).parameters) == 3
    assert all(k not in {"experimental_factorized_mitc3_action"} for k in model.analysis.parameters)
    assert case["total"] == 8118 and case["free"] == 7823 and case["fixed"] == 295
    assert case["dense"] == dict(rank_reduced=None, spd=None, audit=[], basis="static source analysis, no instrumentation")
    assert case["compatible"] and case["route"] == "EXPERIMENTAL_ROUTE" and case["scope"] is None
    assert case["native_mesh_quality"] == "VALID"
    for src, dst in ((model_path, root/"model.json"), (folder/"preflight.npz", root/"preflight.npz")):
        dst.write_bytes(src.read_bytes())
    b1.save(root / "preflight.json", dict(
        admissible=True, globals_invoked=0, candidate=case, shift_identity_max_abs=displacement_difference,
        internal_shifted_nodes=int(interior.sum()), minimum_jacobian_any_checked=float(all_det.min()),
        parametric_points_per_cell=len(corners_and_rules),
        model_sha256=b1.sha(root/"model.json"), preflight_vectors_sha256=b1.sha(root/"preflight.npz"),
        archived_geometry={k:b1.load(historic/k/"checks.json")["geometry"] for k in CONTRACT["reference"]["comparators"]},
        binary_wheel=CONTRACT["wheel_sha256"],
    ))


def recover_b2a(root, state):
    # Execute only the frozen averaging function on B1's archived/observed data.
    from solveur.api.public import load_model
    spec = importlib.util.spec_from_file_location("q2_b2a_frames", root/"frozen/src/solveur/post/shell_nodal_frames.py")
    frames = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = frames
    spec.loader.exec_module(frames)
    model = load_model(root/"model.json")
    rx = b1.load(state/"native.json")
    data = [[] for _ in model.nodes]
    fields = (*frames.ENGINEERING_FIELDS, frames.SHEAR_FIELD)
    for element in rx["element_results"]:
        geom = frames.ShellRecoveryGeometry.from_element(model, element)
        for row in element["nodal_results"]:
            data[int(row["node"])].append((geom,row))
    old = {int(r["node"]):r for r in rx["nodal_results"]}
    legacy_error = common_error = 0.0
    for i, entries in enumerate(data):
        new = frames.average_shell_contributions(i, model.nodes[i], entries, [])
        assert new["shell_recovery"]["status"] == "defined"
        assert np.allclose(new["shell_recovery"]["axes"], np.eye(3), atol=1e-14, rtol=0)
        for key in fields:
            mean = np.mean([r[key] for _, r in entries], axis=0)
            legacy_error = max(legacy_error, np.max(np.abs(mean-old[i][key])))
            values = []
            for geom,r in entries:
                basis=geom.frame[:2,:2].T
                x=np.array(r[key])
                if key == frames.SHEAR_FIELD:
                    values.append(basis@x)
                else:
                    t=np.array([[x[0], x[2]/2], [x[2]/2,x[1]]])
                    xy=basis@t@basis.T
                    values.append([xy[0,0],xy[1,1],2*xy[0,1]])
            common_error = max(common_error, np.max(np.abs(np.mean(values,axis=0)-new[key])))
    return dict(B1_native="component averages in parent axes", B2a="fixed-state replay, not native B1 output",
                defined=len(data), incompatible=0, legacy_component_gap=legacy_error,
                independent_XY_rotation_abs_gap=common_error,
                B2a_source_sha256=b1.sha(root/"frozen/src/solveur/post/shell_nodal_frames.py"))


def measure(root):
    rs = root/"state"
    if b1.load(rs/"api.json")["state"]!="RETURNED":
        return
    c = b1.load(root/"preflight.json")["candidate"]
    dest = root/"measure"
    dest.mkdir(exist_ok=False)
    m = b1_post.process(root, c, rs, dest)
    precision = {key:dict(value=m["errors"][key],limit=CONTRACT["limits"][key],
                          passed=m["errors"][key] <= CONTRACT["limits"][key])
                 for key in ("center","w","work","M","Q")}
    native_gap = m["native_samples"]
    nodal = recover_b2a(root,rs)
    assert nodal["legacy_component_gap"] < 1e-12 and nodal["independent_XY_rotation_abs_gap"] < 1e-12
    checks = m["checks"]
    point_tol = CONTRACT["limits"]["native_point_match"]
    native_ok = (
        native_gap["point"] == "center" and native_gap["count"] == 1280
        and native_gap["position_max_abs"] <= 1e-12
        and native_gap["export"]["element_results_identical"]
        and native_gap["export"]["nodal_results_identical"]
        and all((native_gap[k]["native_to_independent_rel"] <= point_tol
                 if native_gap[k]["native_to_independent_rel"] is not None
                 else native_gap[k]["native_to_independent_abs"] == 0) for k in ("N","M","Q"))
        and all(native_gap["faces"][key]["relative"] <= point_tol for key in ("top","bottom"))
    )
    mechanical = (all(checks["mechanics"].values()) and checks["loads"] and checks["quadrature"]
                  and checks["energy_reconstruction"] and native_ok)
    comparators = b1.load(root/"i1.json")["archive_states"]
    errors = {key: {
        "new":m["errors"][key],
        "relative_change_vs_distorted_N2":m["errors"][key]/comparators["MITC4-T20-D"]["errors"][key]-1,
        "relative_change_vs_regular_N3":m["errors"][key]/comparators["MITC4-T20-N3"]["errors"][key]-1,
        "delta_vs_distorted_N2":m["errors"][key]-comparators["MITC4-T20-D"]["errors"][key],
        "delta_vs_regular_N3":m["errors"][key]-comparators["MITC4-T20-N3"]["errors"][key],
    } for key in precision}
    b1.save(dest/"decision.json",dict(
        precision=precision,mech_pass=bool(mechanical),criteria=errors,
        nodal=nodal,native_samples=native_gap,native_match_pass=bool(native_ok),distributed_native=CONTRACT["distributed_native"],
        verdict="PASS" if mechanical and all(v["passed"] for v in precision.values()) else "FAIL",
    ))


if __name__ == "__main__":
    phase, value = sys.argv[1:]
    {"preflight":preflight,"measure":measure}[phase](Path(value))
