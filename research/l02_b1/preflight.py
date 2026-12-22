"""No global assembly or solve. Validate and seal model bytes generated from the B1 contract."""

from pathlib import Path
import sys
import shutil
import inspect
from collections import Counter
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oracle as ref
from evidence import NAMES, BASE, LOT, WITNESS, WHEEL, inf, load, save, sha, mapping, verify_product, utc

HERE = Path(__file__).resolve().parent


def geometry(c):
    nx, ny = c["nx"], c["ny"]
    i, j = np.indices((nx + 1, ny + 1))
    hx, hy = ref.A / nx, ref.B / ny
    x = i * hx
    y = j * hy
    if c["distorted"]:
        interior = (i > 0) & (i < nx) & (j > 0) & (j < ny)
        x = x + 0.1 * hx * interior * (-1.0) ** (i + j)
        y = y + 0.1 * hy * interior * (-1.0) ** i
    xyz = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size)))
    faces = []
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            b, c1, d = a + ny + 1, a + ny + 2, a + 1
            if c["family"] == "MITC4":
                faces.append([a, b, c1, d])
            elif (i + j) % 2 == 0:
                faces.extend([[a, b, c1], [a, c1, d]])
            else:
                faces.extend([[a, b, d], [b, c1, d]])
    return xyz, np.array(faces, dtype=int)


def verify_mesh(xyz, conn, nx, ny):
    xy = xyz[conn, :2]
    tri = conn.shape[1] == 3
    assert xyz.shape == ((nx + 1) * (ny + 1), 3) and np.all(xyz[:, 2] == 0)
    assert len(np.unique(xyz, axis=0)) == len(xyz) and len(conn) == nx * ny * (2 if tri else 1)
    edge = np.roll(xy, -1, axis=1) - xy
    ahead = np.roll(edge, -1, axis=1)
    turn = edge[:, :, 0] * ahead[:, :, 1] - edge[:, :, 1] * ahead[:, :, 0]
    assert turn.min() > 0
    lengths = np.linalg.norm(edge, axis=2)
    angles = np.degrees(
        np.arccos(np.clip(-np.sum(edge * ahead, axis=2) / (lengths * np.roll(lengths, -1, axis=1)), -1.0, 1.0))
    )
    areas = 0.5 * np.sum(xy[:, :, 0] * edge[:, :, 1] - xy[:, :, 1] * edge[:, :, 0], axis=1)
    assert areas.min() > 0 and abs(areas.sum() - ref.A * ref.B) < 1e-13
    # Positive affine triangle maps, or positive affine det(J) at all four Q4
    # corners, plus a shared conforming trace and simple outer boundary imply
    # covering degree one inside the rectangle. Check the undirected graph too.
    directed = Counter(zip(conn.ravel(), np.roll(conn, -1, axis=1).ravel()))
    assert max(directed.values()) == 1
    grid = np.arange(len(xyz)).reshape(nx + 1, ny + 1)
    border = np.r_[grid[:-1, 0], grid[-1, :-1], grid[:0:-1, -1], grid[0, :0:-1]]
    assert {(a, b) for a, b in directed if (b, a) not in directed} == set(zip(border, np.roll(border, -1)))
    assert np.all(
        ((xyz[border, 0] == 0) | (xyz[border, 0] == ref.A) | (xyz[border, 1] == 0) | (xyz[border, 1] == ref.B))
    )
    assert len(xyz) - (len(directed) + len(border)) // 2 + len(conn) == 1
    pts = [(0.0, 0.0)] if tri else [(r, s) for r in [-1, 1] for s in [-1, 1]]
    pts.extend((r, s) for r, s, _ in ref.rule(tri, "operator"))
    if tri:
        h = 1e-4
        pts.extend(
            [
                (1 / 6, 2 / 3),
                (2 / 3, 1 / 6),
                (1 / 6, 1 / 6),
                (1 / 3 + h, 1 / 3 - 2 * h),
                (1 / 3 - 2 * h, 1 / 3 + h),
                (1 / 3 + h, 1 / 3 + h),
            ]
        )
    else:
        pts.extend([(0, -1), (1, 0), (0, 1), (-1, 0), (0, 0)])
    matrices = np.concatenate([ref.shape(tri, r, s)[1].T @ xy for r, s in pts])
    det = np.linalg.det(matrices)
    assert det.min() > 0
    return dict(
        elements=len(conn),
        nodes=len(xyz),
        macro_count=nx * ny,
        internal_condensed=2 * len(conn) if tri else 0,
        oriented_convex=True,
        boundary_edges=len(border),
        coverage_degree=1,
        area=areas.sum(),
        area_min=areas.min(),
        area_max=areas.max(),
        length_min=lengths.min(),
        length_max=lengths.max(),
        angle_range_deg=[angles.min(), angles.max()],
        jacobian_min=det.min(),
        jacobian_max=det.max(),
        max_jacobian_condition=np.linalg.cond(matrices).max(),
        per_element_points=len(pts),
        min_scaled_turn=(turn / (lengths * np.roll(lengths, -1, axis=1))).min(),
    )


def supports(c):
    nx, ny = c["nx"], c["ny"]
    mask = np.zeros(((nx + 1) * (ny + 1), 6), dtype=bool)
    mask[0, :2] = True
    mask[nx * (ny + 1), 1] = True
    for i in range(nx + 1):
        for j in range(ny + 1):
            idx = i * (ny + 1) + j
            sx = i in (0, nx)
            sy = j in (0, ny)
            mask[idx, 2:5] = [sx or sy, sx, sy] if c["kind"] == "plate" else [True] * 3
    return mask


def payload(c, xyz, conn, mask, f):
    material = dict(type="shell_isotropic", E=ref.E, nu=ref.NU, t=c["t"], density=1.0, shear_factor=ref.K)
    return dict(
        schema_version=1,
        units={"system": "SI"},
        verification_profile="engineering",
        analysis=dict(type="linear_static", method="direct", parameters={}),
        materials={"shell": material},
        nodes=xyz.tolist(),
        elements=[dict(type=c["family"], material="shell", nodes=e.tolist()) for e in conn],
        loads=[dict(node=int(i), dof=NAMES[k], value=f[i, k]) for i, k in zip(*np.nonzero(f))],
        fixed_dofs=[
            dict(node=i, dofs=[NAMES[k] for k in np.flatnonzero(row)]) for i, row in enumerate(mask) if row.any()
        ],
        distributed_loads=[],
        springs=[],
        concentrated_masses=[],
        multipoint_constraints=[],
        rbe2=[],
        rbe3=[],
        contacts=[],
    )


def preflight(root, c, checksums):
    from solveur.api.public import load_model
    from solveur.compatibility.preflight import preflight_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.solvers import mitc4_static_lot07
    from solveur.core.qualification import model_maturity

    folder = root / "models" / c["id"]
    folder.mkdir(parents=True)
    path = folder / "model.json"
    xyz, conn = geometry(c)
    nx, ny, t = c["nx"], c["ny"], c["t"]
    plate = c["kind"] == "plate"
    mask = supports(c)
    fixture = None
    if plate and not c["distorted"] and c["family"] == "MITC4" and t in (0.002, 0.02):
        fixture = f"fixtures/inputs/plate{round(1000 * t)}mm_{nx}x{ny}/model.json"
        source = root / "frozen" / LOT / fixture
        assert sha(source) == checksums[fixture]
        shutil.copyfile(source, path)
        historical = load(path)
        assert inf(xyz - np.array(historical["nodes"])) < 2e-15
        xyz = np.array(historical["nodes"])
    geometry_stats = verify_mesh(xyz, conn, nx, ny)
    checks = {}
    if plate:
        f8, e8 = ref.plate_loads(xyz, conn, 8)
        f12, e12 = ref.plate_loads(xyz, conn, 12)
        checks["element_q8_q12"] = inf(e8 - e12) / inf(e12)
    else:
        f8 = ref.edge_loads(xyz, nx, ny, t, 8)
        f12 = ref.edge_loads(xyz, nx, ny, t, 12)
    checks["nodal_q8_q12"] = inf(f8 - f12) / inf(f12)
    expected = payload(c, xyz, conn, mask, f12)
    if not fixture:
        save(path, expected)
    raw = load(path)
    assert set(raw) == set(expected), (c["id"], sorted(raw), sorted(expected))
    for k in expected.keys() - {"fixed_dofs", "loads"}:
        assert raw[k] == expected[k], (c["id"], k)
    actual = np.zeros_like(f12)
    for row in raw["loads"]:
        actual[row["node"], NAMES.index(row["dof"])] += row["value"]
    checks["model_vs_q12"] = inf(actual - f12) / inf(f12)
    scale = abs(ref.FZ) if plate else np.linalg.norm(actual[:, :3], axis=1).sum()
    assert scale > 0
    wrenches = {}
    for key, forces in (("input", actual), ("q8", f8), ("q12", f12)):
        wrench = ref.wrench(xyz, forces)
        wrenches[key] = wrench
        err = wrench - (ref.WRENCH if plate else 0.0)
        checks[key + "_resultant"] = inf(err[:3]) / scale
        checks[key + "_moment"] = inf(err[3:]) / (scale * ref.LC)
    assert max(checks.values()) <= 1e-12, (c["id"], checks)
    model = load_model(path)
    assert np.array_equal(model.nodes, xyz)
    assert model.analysis.parameters == {} and model.verification_profile == "engineering"
    dofs = model.dof_manager()
    indices = mapping(dofs, len(xyz))
    assert np.array_equal(np.sort(indices.ravel()), np.arange(6 * len(xyz)))
    fixed = GlobalAssembler().fixed_indices(model, dofs)
    assert np.array_equal(np.sort(indices[mask]), fixed)
    size = 6 * len(xyz)
    free = size - len(fixed)
    assert (size, free) == ({10: (594, 515), 20: (2142, 1991), 40: (8118, 7823)}[nx] if plate else (150, 72))
    route = preflight_model(model)
    fingerprint = model_sha256(model)
    witness = mitc4_static_lot07.applies(model)
    assert witness == (c["id"] == "MITC4-T2-N3") == (fingerprint == WITNESS)
    # A model large enough to exceed the limit does not pass through the three small diagnostics.
    dense = dict(
        rank_reduced=free if size <= 180 else None,
        spd=free if free <= 256 else None,
        audit=[d for d in [size, free] if d <= 200],
        basis="static source analysis, no instrumentation",
    )
    entries = len(conn) * (6 * conn.shape[1]) ** 2
    np.savez_compressed(
        folder / "preflight.npz", xyz=xyz, conn=conn, dofs=indices, fixed=fixed, f8=f8, f12=f12, f=actual, mask=mask
    )
    result = dict(
        **c,
        model_sha256=sha(path),
        loaded_sha256=fingerprint,
        historical=fixture,
        lot07_eligible=witness,
        geometry=geometry_stats,
        total=size,
        fixed=len(fixed),
        free=free,
        loads=checks,
        force_scale=scale,
        wrenches=wrenches,
        dense=dense,
        route=route.status,
        scope=route.qualified_scope,
        compatible=route.ok,
        route_descriptions=[json for json in {r.reason: r.as_dict() for r in route.results}.values()],
        native_mesh_quality=route.mesh_quality.classification,
        maturity=model_maturity(model),
        memory_estimate=dict(
            raw_element_coo_bytes=entries * 24,
            csr_no_merging_bytes=entries * 12 + (size + 1) * 4,
            rationale="Conservative triplet storage at 24 B per entry, CSR at 12 B. No bound on LU fill, native audit, Python or exports. Job commit is the hard limit.",
        ),
    )
    save(folder / "checks.json", result)
    print(c["id"], route.status, size, free, "largest load gap", max(checks.values()), flush=True)
    return result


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
    rows = contract["cases"]
    assert len(rows) == len({x["nodeid"] for x in rows}) == 24
    refs = {str(t): ref.check_oracle(t) for t in (0.002, 0.02, 0.2)}
    refs["patch"] = ref.patch(0.02)
    save(root / "analytical.json", refs)
    lot = load(root / "frozen" / LOT / "selected-fixtures-manifest.json")
    checksums = {item["path"]: item["sha256"] for item in lot["files"]}
    cases = [preflight(root, c, checksums) for c in rows]
    assert sum(c["historical"] is not None for c in cases) == 6
    save(
        root / "preflight.json",
        dict(
            utc=utc(),
            cases=cases,
            global_calls=0,
            capture_signatures=[
                str(inspect.signature(f))
                for f in (solve_model, ConstraintReduction.from_system, SolverAudit.from_state)
            ],
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
