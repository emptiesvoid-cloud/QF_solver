"""No assembly or solve. Validate and seal the only eight candidate models."""

import inspect
import sys
import re
import subprocess
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as geo
from evidence import BASE, WHEEL, inf, load, save, sha, mapping, verify_product, utc

HERE = Path(__file__).resolve().parent


def bibliography(root):
    ref = load(HERE / "references.json")
    path = root.parent / "bibliography"
    checks = {}
    for name, key in [("article.pdf", "publisher"), ("library.pdf", "library"), ("fig3.png", "figure")]:
        original = path / name
        assert sha(original) == ref[key + "_sha256"]
        checks[key] = dict(sha256=sha(original))
        if name.endswith(".pdf"):
            page = subprocess.check_output(["pdftotext", "-layout", "-f", "9", "-l", "9", str(original), "-"]).decode(
                "utf-8"
            )
            values = {
                row[0]: row[1:5]
                for line in page.splitlines()
                if re.match(r"^(S4|S3|S4R5|STRI3)\s+1\.", line)
                for row in [line.split()]
            }
            assert values == ref["table10"]
            checks[key]["page_309"] = values
    for j, d in enumerate(["FY", "FZ"]):
        assert sorted(float(ref["table10"][k][j]) for k in ("S3", "S4")) == ref["bands_in"][d]
    return checks


def preflight(root, c):
    from solveur.api.public import load_model
    from solveur.compatibility.preflight import preflight_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.solvers import mitc4_static_lot07
    from solveur.materials.factory import MaterialFactory
    from solveur.mesh.validation import MeshValidator
    from solveur.mesh.quality import MeshQuality
    from solveur.elements.shell.mitc3 import Mitc3ShellElement, EXPANDED_DOF_COUNT, RETAINED_DOF_COUNT
    from solveur.elements.shell.mitc4 import MITC4Element
    from qf_solver import qualification_scope

    folder = root / "models" / c["id"]
    folder.mkdir(parents=True)
    path = folder / "model.json"
    x, conn, quads = geo.mesh(c)
    assert len(x) == c["nodes"] and len(conn) == c["elements"]
    assert np.array_equal(x[c["tip"]], [geo.L, 0.0, 0.0])
    definition = geo.create(c, x, conn)
    save(path, definition)
    model = load_model(path)
    assert np.array_equal(model.nodes, x) and np.array_equal([e.nodes for e in model.elements], conn)
    assert all(e.type == c["family"] and e.material == "shell" for e in model.elements)
    assert (model.analysis.type, model.analysis.method, model.analysis.parameters, model.verification_profile) == (
        "linear_static",
        "direct",
        {},
        "engineering",
    )
    mat = MaterialFactory.create(model.materials["shell"])
    assert (mat.E, mat.nu, mat.t, mat.shear_factor, mat.drilling_scale) == (geo.E, 0.22, geo.T, 5 / 6, 0.0001)
    mgr = model.dof_manager()
    idx = mapping(mgr, len(x))
    fixed = GlobalAssembler().fixed_indices(model, mgr)
    assert np.array_equal(np.sort(idx[x[:, 0] == 0].ravel()), fixed)
    size = idx.size
    free = size - len(fixed)
    assert mgr.ndof == size == c["total"] > 180 and free == c["free"] > 256
    assert np.array_equal(np.sort(idx.ravel()), np.arange(size))
    tri = c["family"] == "MITC3"
    assert (len(conn) * (EXPANDED_DOF_COUNT - RETAINED_DOF_COUNT) if tri else 0) == c["condensed_rotations"]
    assert (EXPANDED_DOF_COUNT, RETAINED_DOF_COUNT) == (20, 18)
    frames, defined, tri_j = geo.inspect(x, conn, c)
    checks = [geo.quality(e, x[q], c["ny"], c["nx"]) for e, q in enumerate(quads)]
    geo.table(folder / "warping.csv", checks)
    flat = Mitc3ShellElement(mat) if tri else MITC4Element(mat)
    native = []
    for e, face in enumerate(conn):
        F, local = flat.project_to_local_midplane(x[face])
        assert inf(F - frames[e]) <= 1e-10
        if not tri:
            flat._check_jacobian(local)
            metrics = MeshQuality.quad_metrics(x[face])
            assert abs(metrics["warpage_degrees"] - checks[e]["AC_deg"]) < 1e-9
            assert abs(metrics["planarity_ratio"] - checks[e]["native_planarity_ratio"]) < 1e-14
        native.append(F)
    summary = {
        k: [min(r[k] for r in checks), max(r[k] for r in checks)] for k in checks[0] if k not in ("quad", "i", "j")
    }
    f, wrench = geo.force_oracle(c, x)
    route = preflight_model(model)
    validation = MeshValidator().validate(model)
    save(folder / "native-mesh.json", validation.to_dict())
    assert not validation.details["mechanical_rank"]["checked"]
    assert not mitc4_static_lot07.applies(model)
    scope = qualification_scope(path)
    assert scope["route_status"] == route.status
    geo.table(
        folder / "nodes.csv",
        [
            dict(
                node=i,
                x_m=a,
                y_m=b,
                z_m=d,
                defined_expected=int(defined[i]),
                Fx_N=f[i, 0],
                Fy_N=f[i, 1],
                Fz_N=f[i, 2],
                clamped=int(a == 0),
                **{k: j for k, j in zip(geo.NAMES, idx[i])},
            )
            for i, (a, b, d) in enumerate(x)
        ],
    )
    geo.table(
        folder / "elements.csv",
        [
            dict(
                element=i,
                **{f"node{j}": k for j, k in enumerate(face)},
                nx=frames[i, 2, 0],
                ny=frames[i, 2, 1],
                nz=frames[i, 2, 2],
            )
            for i, face in enumerate(conn)
        ],
    )
    np.savez_compressed(
        folder / "preflight.npz",
        xyz=x,
        conn=conn,
        dofs=idx,
        fixed=fixed,
        consistent=f,
        normals=frames[:, 2],
        frames=frames,
        native_frames=native,
        defined=defined,
    )
    row = dict(
        **c,
        model_sha256=sha(path),
        loaded_sha256=model_sha256(model),
        fixed=len(fixed),
        lot07_eligible=False,
        geometry=dict(
            quad_ranges=summary,
            triangle_min_jacobian=tri_j,
            wrench_target=wrench,
            defined=int(sum(defined)),
            non_coplanar=int(sum(~defined)),
        ),
        route=route.status,
        scope=scope,
        compatible=bool(route.ok and not validation.errors),
        route_descriptions=[r.as_dict() for r in {r.reason: r for r in route.results}.values()]
        + list(validation.errors),
        mesh_status=validation.status,
        warnings=len(validation.warnings),
        native_mesh_quality=route.mesh_quality.classification,
        dense_static_prediction=dict(rank=size <= 180, spd=free <= 256, audit=min(size, free) <= 200),
    )
    save(folder / "checks.json", row)
    print(c["id"], route.status, free, validation.status, len(validation.warnings), "defined", sum(defined), flush=True)
    return row


def main(root):
    from solveur.api.public import solve_model
    from solveur.core.constraints import ConstraintReduction
    from solveur.core.audit import SolverAudit

    assert "enforce_policy" in inspect.signature(solve_model).parameters
    assert list(inspect.signature(ConstraintReduction.from_system).parameters) == [
        "dofs",
        "stiffness",
        "loads",
        "constraints",
        "fixed",
    ]
    assert {"vectors", "matrices", "fixed", "free"} <= set(inspect.signature(SolverAudit.from_state).parameters)
    save(root / "inventory.json", verify_product(root, full=True))
    contract = load(HERE / "contract.json")
    assert contract["baseline"] == BASE and contract["wheel_sha256"] == WHEEL
    refs = bibliography(root)
    cases = [preflight(root, c) for c in contract["cases"]]
    for g in ("M1", "M2"):
        for direction in ("FY", "FZ"):
            a, b = [
                dict(np.load(root / "models" / f"{family}-{g}-{direction}" / "preflight.npz"))
                for family in ("MITC4", "MITC3")
            ]
            assert all(np.array_equal(a[k], b[k]) for k in ("xyz", "dofs", "fixed", "consistent"))
    save(
        root / "preflight.json",
        dict(
            utc=utc(),
            cases=cases,
            global_calls=0,
            same_family_inputs=True,
            source_checks=refs,
            SI=dict(E=geo.E, L=geo.L, B=geo.B, t=geo.T, P=geo.P, traction=geo.P / geo.B),
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
