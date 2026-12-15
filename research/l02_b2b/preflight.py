"""Independent faceted geometry and traction. No stiffness or solve."""

import inspect
import math
import shutil
import sys
from pathlib import Path
from collections import Counter

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import BASE, LOT, WHEEL, inf, load, save, sha, mapping, verify_product, utc


HERE = Path(__file__).resolve().parent


def fixtures(original, c):
    n = c["n"]
    stride = 40 // n
    nodes = [original["nodes"][stride * (41 * i + j)] for i in range(n + 1) for j in range(n + 1)]
    support = [
        dict(node=i * (n + 1) + j, dofs=["UY", "UZ"] + (["UX"] if i == j == 0 else []))
        for i in (0, n)
        for j in range(n + 1)
    ]
    cells = []
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j
            b, d = a + n + 1, a + 1
            if c["family"] == "MITC4":
                cells.append([a, b, b + 1, d])
            elif (i + j) % 2 == 0:
                cells.extend([[a, b, b + 1], [a, b + 1, d]])
            else:
                cells.extend([[a, b, d], [b, b + 1, d]])
    elements = [dict(type=c["family"], material="shell", nodes=k) for k in cells]
    tractions = [
        dict(element=e, type="surface_traction", coordinate_system="global", follower=False, value=[0.0, 0.0, -90.0])
        for e in range(len(cells))
    ]
    assert len(cells) == c["elements"]
    return dict(original, nodes=nodes, fixed_dofs=support, elements=elements, distributed_loads=tractions)


def independent_mesh(x, conn, c):
    n = c["n"]
    width = 50 * math.sin(math.radians(40) / n)
    smooth = 50 * 25 * math.radians(80)
    area = 50 * width * n
    ii, jj = np.divmod(np.arange(len(x)), n + 1)
    theta = np.deg2rad(80 * jj / n - 40)
    delta = inf(x - np.column_stack([50 * ii / n, 25 * np.sin(theta), 25 * np.cos(theta)]))
    assert delta < 1e-12
    assert np.array_equal(np.flatnonzero((ii == n // 2) & ((jj == 0) | (jj == n))), c["observations"])
    # The unrolled grid is injective. Positive corner Jacobians + paired interior
    # edges + a simple rectangular boundary certify single coverage.
    xy = np.column_stack([50 * ii / n, width * jj])
    p = xy[conn]
    edge = np.roll(p, -1, axis=1) - p
    prev = np.roll(edge, 1, axis=1)
    turn = prev[:, :, 0] * edge[:, :, 1] - prev[:, :, 1] * edge[:, :, 0]
    assert turn.min() > 0
    lengths = np.linalg.norm(edge, axis=2)
    sines = turn / (lengths * np.roll(lengths, 1, axis=1))
    edges = Counter((int(a), int(b)) for face in conn for a, b in zip(face, np.roll(face, -1)))
    assert max(edges.values()) == 1
    boundary = [(a, b) for a, b in edges if (b, a) not in edges]
    assert len(boundary) == 4 * n and all(
        (ii[a] == ii[b] and ii[a] in (0, n) and abs(jj[a] - jj[b]) == 1)
        or (jj[a] == jj[b] and jj[a] in (0, n) and abs(ii[a] - ii[b]) == 1)
        for a, b in boundary
    )
    pts = x[conn]
    vec = np.cross(pts[:, 1] - pts[:, 0], pts[:, -1] - pts[:, 0])
    jac = np.linalg.norm(vec, axis=1)
    normals = vec / jac[:, None]
    radial = pts.mean(axis=1)
    radial[:, 0] = 0
    radial /= np.linalg.norm(radial, axis=1)[:, None]
    if conn.shape[1] == 4:
        assert inf(normals - radial) < 1e-12
    # For a triangle the centroid is not the middle of its strip.
    strip = np.min(jj[conn], axis=1)
    angle = np.deg2rad(-40 + 80 * (strip + 0.5) / n)
    outward = np.column_stack([np.zeros(len(angle)), np.sin(angle), np.cos(angle)])
    assert inf(normals - outward) < 1e-12
    assert inf(jac[:, None] - turn) < 1e-12
    if conn.shape[1] == 4:
        assert inf(pts[:, 0] + pts[:, 2] - pts[:, 1] - pts[:, 3]) < 1e-12
        jac = jac / 4
        areas = 4 * jac
    else:
        areas = jac / 2
    assert min(jac) > 0 and abs(math.fsum(areas) - area) / area < 1e-13
    # First moments of linear or bilinear shapes on affine facets.
    force = np.zeros((len(x), 6))
    np.add.at(force[:, 2], conn, (-90 * areas / conn.shape[1])[:, None])
    wrench = np.r_[force[:, :3].sum(axis=0), np.cross(x, force[:, :3]).sum(axis=0)]
    target = np.array([0, 0, -90 * area, 0, 25 * 90 * area, 0])
    gap = np.linalg.norm((wrench - target).reshape(2, 3), axis=1) / (90 * area * np.array([1.0, 50.0]))
    assert max(gap) <= 1e-10
    parents = [[] for _ in x]
    for e, face in enumerate(conn):
        for k in face:
            parents[k].append(e)
    valid = []
    for k, indices in enumerate(parents):
        normal = normals[indices[0]]
        same = np.linalg.norm(normals[indices] - normal, axis=1).max() <= 1e-10
        local = pts[indices] - x[k]
        coplane = bool(
            np.all(np.max(abs(local @ normal), axis=1) <= 1e-10 * np.max(np.linalg.norm(local, axis=2), axis=1))
        )
        valid.append(same and coplane)
    assert np.array_equal(valid, (jj == 0) | (jj == n))
    assert sum(valid) == c["defined"] and len(valid) - sum(valid) == c["non_coplanar"]
    g = dict(
        nodes=len(x),
        elements=len(conn),
        max_coordinate_gap_m=delta,
        area_m2=area,
        smooth_area_m2=smooth,
        relative_area_deficit=1 - area / smooth,
        sagitta_m=25 * (1 - math.cos(math.radians(40) / n)),
        strip_angle_deg=80 / n,
        chord_m=width,
        area_min_m2=min(areas),
        area_max_m2=max(areas),
        min_jacobian=min(jac),
        max_jacobian=max(jac),
        min_corner_sine=sines.min(),
        max_edge_ratio=(lengths.max(axis=1) / lengths.min(axis=1)).max(),
        boundary_edges=len(boundary),
        directed_interior_edges=len(edges) - len(boundary),
        max_normal_gap=inf(normals - outward),
        edge_status_counts=[sum(valid), len(valid) - sum(valid)],
        wrench_target=target,
        integrated=wrench,
        integral_gaps=gap,
    )
    return g, force, normals, np.asarray(valid)


def preflight(root, c, original, contract):
    from solveur.api.public import load_model
    from solveur.compatibility.preflight import preflight_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.solvers import mitc4_static_lot07
    from solveur.materials.factory import MaterialFactory
    from qf_solver import qualification_scope

    folder = root / "models" / c["id"]
    folder.mkdir(parents=True)
    path = folder / "model.json"
    n = c["n"]
    definition = fixtures(original, c)
    original_case = c["id"] == "MITC4-40"
    if original_case:
        assert definition == original
        shutil.copyfile(root / "frozen" / LOT / "model.json", path)
    else:
        save(path, definition)
    model = load_model(path)
    xyz = np.asarray(definition["nodes"])
    conn = np.array([e["nodes"] for e in definition["elements"]])
    assert np.array_equal(model.nodes, xyz)
    assert np.array_equal([e.nodes for e in model.elements], conn)
    assert all(e.type == c["family"] and e.material == "shell" for e in model.elements)
    assert model.analysis.parameters == {} and model.verification_profile == "engineering"
    assert (model.analysis.type, model.analysis.method) == ("linear_static", "direct")
    mat = MaterialFactory.create(model.materials["shell"])
    assert (mat.E, mat.nu, mat.t, mat.shear_factor, mat.drilling_scale) == (432e6, 0.0, 0.25, 5 / 6, 0.0001)
    g, f, normals, valid = independent_mesh(xyz, conn, c)
    mgr = model.dof_manager()
    idx = mapping(mgr, len(xyz))
    fixed = GlobalAssembler().fixed_indices(model, mgr)
    mask = np.zeros_like(idx, dtype=bool)
    mask[(xyz[:, 0] == 0) | (xyz[:, 0] == 50), 1:3] = True
    mask[0, 0] = True
    assert np.array_equal(np.sort(idx[mask]), fixed)
    size = idx.size
    free = size - len(fixed)
    assert np.array_equal(np.sort(idx.ravel()), np.arange(size))
    assert (size, len(fixed), free) == {20: (2646, 85, 2561), 40: (10086, 165, 9921)}[n]
    route = preflight_model(model)
    fingerprint = model_sha256(model)
    assert (fingerprint == contract["model"]["loaded_sha256"]) == original_case
    assert not mitc4_static_lot07.applies(model)
    scope = qualification_scope(path)
    assert ("observable_qualification" in scope) == original_case
    np.savez_compressed(
        folder / "preflight.npz",
        xyz=xyz,
        conn=conn,
        dofs=idx,
        fixed=fixed,
        consistent=f,
        normals=normals,
        defined=valid,
    )
    entries = len(conn) * (6 * conn.shape[1]) ** 2
    row = dict(
        **c,
        model_sha256=sha(path),
        loaded_sha256=fingerprint,
        total=size,
        free=free,
        fixed=len(fixed),
        historical_bytes=original_case,
        lot07_eligible=False,
        geometry=g,
        route=route.status,
        scope=scope,
        compatible=route.ok,
        route_descriptions=[r.as_dict() for r in {r.reason: r for r in route.results}.values()],
        native_mesh_quality=route.mesh_quality.classification,
        dense_static_prediction=dict(rank=size <= 180, spd=free <= 256, audit=min(size, free) <= 200),
        raw_triplet_estimate_bytes=24 * entries,
    )
    save(folder / "checks.json", row)
    print(c["id"], route.status, free, g["edge_status_counts"], flush=True)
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
    lot = root / "frozen" / LOT
    owner = load(root / "frozen/src/solveur/compatibility/mitc4_static_scordelis_lo_030_owner_promotion.json")
    assert sha(lot / "model.json") == owner["input_json_sha256"] == contract["model"]["input_sha256"]
    assert (
        sha(lot / "contract40.json") == owner["contract_sha256"]
        and sha(lot / "evaluation40.json") == owner["evaluation_sha256"]
    )
    original = load(lot / "model.json")
    assert original["analysis"] == contract["solver"]["analysis"]
    assert all(
        not original[k]
        for k in ["loads", "springs", "concentrated_masses", "multipoint_constraints", "rbe2", "rbe3", "contacts"]
    )
    cases = [preflight(root, c, original, contract) for c in contract["cases"]]
    pairs = {}
    for n in (20, 40):
        a, b = [np.load(root / "models" / f"{family}-{n}" / "preflight.npz") for family in ("MITC4", "MITC3")]
        assert np.array_equal(a["xyz"], b["xyz"])
        diff = a["consistent"] - b["consistent"]
        pairs[str(n)] = dict(
            vertices_equal=True,
            nodal_peak_gap_N=inf(diff),
            relative_l2_vs_quad=np.linalg.norm(diff) / np.linalg.norm(a["consistent"]),
        )
    save(root / "preflight.json", dict(utc=utc(), cases=cases, global_calls=0, comparisons=pairs))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
