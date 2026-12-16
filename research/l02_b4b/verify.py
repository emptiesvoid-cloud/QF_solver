"""Primary readback of a saved state, including constituent energies. No system solve."""

from pathlib import Path
import shutil
import sys
import numpy as np
from scipy.sparse import load_npz
from threadpoolctl import threadpool_info
from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
sys.path.insert(0, str(here.parent / "l02_b1"))
from evidence import save, load, inf
from post import process

cell = out.name.split("-")[1]
src = home / "prepare" / cell
folder = home / "states" / cell
c = load(src / "checks.json")
roof = cell == "NR6"
twist = cell in ("FY", "FZ")
flat = not (roof or twist)
api = load(folder / "api.json")
oldapi = load(src / "api.json")
if not (folder / "native.json").exists():
    save(out / "result.json", dict(cell=cell, api=api["state"], passed=False, reason="no native export"))
    sys.exit(0)
assert all(p["num_threads"] == 1 for p in threadpool_info())
p = dict(np.load(folder / "primary.npz"))
old = dict(np.load(src / "primary.npz"))
a = dict(np.load(src / "preflight.npz"))
assert all(np.array_equal(a[k], p[k]) and np.array_equal(old[k], p[k]) for k in ("xyz", "conn", "dofs", "fixed"))
assert all(np.array_equal(p[k], old[k]) for k in ("free", "f"))
K = load_npz(folder / "K.npz")
red = load_npz(folder / "reduced.npz")
K0 = load_npz(src / "K.npz")
x, conn, idx, u, f, r, free, fixed = (p[k] for k in ("xyz", "conn", "dofs", "u", "f", "reactions", "free", "fixed"))
apiok = api["state"] == "RETURNED"
assert np.array_equal(p["rhs"], f[free]) and np.array_equal(p["audit_f"], f)
assert not inf(p["offset"]) and not inf(u[fixed]) and not inf(r[free])
P = 4.4482216152605 if twist else (-c["geometry"]["wrench_target"][2] if roof else c["force_scale"])
L = 0.3048 if twist else (50.0 if roof else 1.0)
lc = 0.3048 if twist else 1.0
scale = np.ones(len(u))
scale[idx[:, 3:]] = 1 / lc


def wrench(g):
    v = g[idx]
    return np.r_[v[:, :3].sum(0), (np.cross(x, v[:, :3]) + v[:, 3:]).sum(0)]


size = inf if flat else np.linalg.norm
ku = K @ u
res = ku - f
support = wrench(r)
applied = wrench(f)
closure = applied + support
work = f @ u
quad = u @ ku
target = a["f" if flat else "consistent"]
loads = dict(nodal=inf(f[idx] - target) / inf(target))
if flat:
    loads.update(c["loads"])
else:
    diff = applied - c["geometry"]["wrench_target"]
    loads.update(force=size(diff[:3]) / P, moment=size(diff[3:]) / (L * P))
balance = dict(
    force=size(closure[:3]) / P,
    moment=size(closure[3:]) / (P * L),
    residual=inf((res * scale)[free]) / max(inf((ku * scale)[free]), inf((f * scale)[free])),
    reaction=inf(((r - res) * scale)[fixed]) / (P if not roof else inf(target)),
    energy=abs(work - quad) / max(abs(work), abs(quad)),
)
current = load(folder / "product.json")
past = load(src / "product.json")
raw = load(folder / "native.json")


def policy(row):
    q = row["qualification"]
    e = row["solver"]["execution"]
    return dict(
        status=row["status"],
        verdict=q["run_verdict"],
        assessment=q["status"],
        errors=q["blocking_errors"],
        method=e["used_method"],
        backend=e["backend_used"],
        fallback=e["fallback_used"],
        guard=e["residual_failure_tolerance"],
    )


def compare(x, y, tol=1e-8):
    gap = inf(x - y)
    base = inf(y)
    return dict(
        absolute=gap,
        scale=base,
        relative=gap / base if base else (0 if not gap else None),
        binary=np.asarray(x).tobytes() == np.asarray(y).tobytes(),
        passed=bool(gap <= tol * base),
    )


def sparse_compare(A, B):
    gap = inf((A - B).data)
    base = inf(B.data)
    return dict(
        absolute=gap,
        scale=base,
        relative=gap / base,
        binary=all(getattr(A, v).tobytes() == getattr(B, v).tobytes() for v in ("data", "indices", "indptr")),
        passed=bool(gap <= 1e-12 * base),
    )


comparisons = {
    k: compare(p[k], old[k], 1e-12 if k == "f" else 1e-8)
    for k in ("u", "reactions", "f", "native_internal", "native_residual")
}
comparisons.update(
    K=sparse_compare(K, K0),
    reduced=sparse_compare(red, load_npz(src / "reduced.npz")),
    energy=compare(0.5 * quad, 0.5 * (old["u"] @ (K0 @ old["u"]))),
)
oldraw = load(src / "native.json")


def fields(rows):
    v = rows["element_results"]
    b = {
        k: np.array([row[k] for row in v])
        for k in (
            "membrane_force",
            "bending_moment",
            "shear_force",
            "membrane_strain",
            "curvature",
            "shear_strain",
            "local_frame",
        )
    }
    b["stress"] = np.array([[face["stress"] for face in row["shell_faces"]] for row in v])
    b["centers"] = np.array([row["integration_points"][0]["coordinates"] for row in v])
    return b


now, then = fields(raw), fields(oldraw)
comparisons.update({k: compare(now[k], then[k]) for k in now})
nodal_diff = {}
for key in ("membrane_strain", "curvature", "shear_strain", "shell_top_von_mises", "shell_bottom_von_mises"):

    def get(row):
        return np.array([v[key] for v in row["nodal_results"] if key in v])

    va, vb = get(raw), get(oldraw)
    if va.size and va.shape == vb.shape:
        nodal_diff[key] = compare(va, vb)
        if "shell_recovery" in oldraw["nodal_results"][0]:
            comparisons["nodal_" + key] = nodal_diff[key]
del oldraw
spec = load(src / "model.json")["materials"]["shell"]
assert spec.pop("type") == "shell_isotropic"
mat = ShellMaterial(**spec)
el = MITC4Element(mat)
captured = np.load(folder / "elements.npz")["K"]
assert len(captured) >= len(conn) and len(captured) % len(conn) == 0
blocks = ("membrane", "bending", "shear", "drilling")
local = []
maxima = dict(shifts=0.0, center=0.0, component=0.0, coupling=0.0, dual=0.0, transport=0.0, work=0.0, coords=0.0)
series = {
    k: []
    for k in ("T", "local_K", "projected_forces", "physical_forces", "energy", "energy_A_fixed_u", "height", "arms")
}
for j, face in enumerate(conn):
    points = x[face]
    v = u[idx[face]].ravel()
    R, xy, T = el.calculation_map(points)
    A = el.transform_dofs(R)
    b = el.stiffness_local_components(xy)
    plan = sum(b.values())
    ke = captured[j]
    assert all(np.array_equal(ke, matrix) for matrix in captured[j :: len(conn)])
    assert np.array_equal(ke, T.T @ plan @ T)
    vp = T @ v
    va = A @ v
    fl = plan @ vp
    fp = ke @ v
    E = np.array([0.5 * vp @ b[k] @ vp for k in blocks])
    E0 = np.array([0.5 * va @ b[k] @ va for k in blocks])
    B = el.strain_matrices_local(xy, 0, 0, el.shear_tying_vectors(xy))
    e, k, g = B.Bm @ vp, B.Bb @ vp, B.Bs @ vp
    gap = max(
        inf(now["membrane_strain"][j] - e),
        inf(now["curvature"][j] - k) * mat.t,
        inf(now["shear_strain"][j] - g),
        inf(now["membrane_force"][j] - mat.membrane_matrix @ e) / (mat.E * mat.t),
        inf(now["bending_moment"][j] - mat.bending_matrix @ k) / (mat.E * mat.t**2),
        inf(now["shear_force"][j] - mat.shear_matrix @ g) / (mat.E * mat.t),
        max(
            inf(now["stress"][j, i] - mat.membrane_matrix @ (e + z * k) / mat.t) / mat.E
            for i, z in enumerate([-0.5 * mat.t, 0.5 * mat.t])
        ),
    )
    assert np.array_equal(R, now["local_frame"][j])
    h = max(np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1))
    D = np.tile([1, 1, 1, 1 / h, 1 / h, 1 / h], 4)
    d = points.mean(0) + xy @ R[:2] - points
    delta = (ke - A.T @ plan @ A) * np.outer(D, D)
    trans = np.arange(24) % 6 < 3
    scale_k = np.linalg.norm(ke * np.outer(D, D), 2)
    vn = np.linalg.norm(v / D)
    vscale = scale_k * vn
    maxima["coupling"] = max(maxima["coupling"], np.linalg.norm(delta[trans][:, ~trans], 2) / scale_k)
    maxima["shifts"] = max(maxima["shifts"], inf(d))
    maxima["center"] = max(maxima["center"], gap)
    maxima["coords"] = max(maxima["coords"], inf(now["centers"][j] - points.mean(0)))
    if vn:
        maxima["dual"] = max(maxima["dual"], np.linalg.norm((fp - T.T @ fl) * D) / vscale)
        maxima["work"] = max(maxima["work"], abs(v @ fp - vp @ fl) / (vscale * vn))
        maxima["component"] = max(maxima["component"], abs(E.sum() - 0.5 * v @ fp) / (vscale * vn))
    maxima["transport"] = max(maxima["transport"], inf((T - A) * D[None, :] / D[:, None]))
    for key, val in zip(series, (T, plan, fl, fp, E, E0, (points - points.mean(0)) @ R[2], d)):
        series[key].append(val)
np.savez_compressed(out / "local.npz", **series)
sums = np.sum(series["energy"], axis=0)
prior = np.sum(series["energy_A_fixed_u"], axis=0)
partition = abs(sums.sum() - 0.5 * quad) / (0.5 * quad)
diag = red.diagonal()
condition = dict(
    diagonal_spread=diag.max() / diag.min(),
    loaded_lower_bound=inf(np.asarray(abs(red).sum(axis=1)).ravel()) * inf(u[free]) / inf(f[free]),
    positive_diagonal=bool(np.all(diag > 0)),
    dofs=len(free),
)
accuracy = {}
if flat:
    cache = out / "models" / c["id"]
    cache.mkdir(parents=True)
    shutil.copyfile(src / "preflight.npz", cache / "preflight.npz")
    m = process(out, c, folder, out)
    limits = load(here.parent / "l02_b1/contract.json")["limits"]
    tol = limits["n3"] if c["kind"] == "plate" else dict.fromkeys(("displacement", "N", "energy"), limits["patch"])
    accuracy = {k: m["errors"][k] for k in tol}
    precise = all(accuracy[k] <= tol[k] for k in tol)
    checks = m["checks"]
    oracle_ok = (
        all(checks["mechanics"].values())
        and checks["loads"]
        and checks["quadrature"]
        and checks["energy_reconstruction"]
    )
    observation = m["diagnostics"].get("center")
    baseline = None
else:
    oracle_ok = True
    if roof:
        bounds = [-302.04, -302.0]
        observation = u[idx[c["observations"], 2]] * 1000
        baseline = old["u"][idx[c["observations"], 2]] * 1000
    else:
        bounds = np.array(load(home / "prepare/models.json")[cell]["band_m"]) * 1e6
        dof = idx[c["tip"], 1 if cell == "FY" else 2]
        observation = np.array([u[dof] * 1e6])
        baseline = np.array([old["u"][dof] * 1e6])
    accuracy = {
        str(i): max(bounds[0] - v, v - bounds[1], 0.0) / abs(np.mean(bounds)) for i, v in enumerate(observation)
    }
    precise = max(accuracy.values()) <= 0.01
export = load(folder / "export.json")
recovered = (
    export["element_results_identical"]
    and export["nodal_results_identical"]
    and maxima["center"] <= 1e-10
    and maxima["coords"] <= 1e-14
)
same = all(v["passed"] for v in comparisons.values()) and policy(current) == policy(past)
mechanics = (
    max(balance.values()) <= 1e-8
    and quad > 0
    and partition <= 1e-8
    and max(loads.values()) <= (1e-12 if flat else 1e-10)
    and max(maxima[k] for k in ("dual", "work", "component")) <= 1e-10
)
passed = bool(apiok and recovered and mechanics and precise and oracle_ok and (twist or same))
result = dict(
    cell=cell,
    api=api["state"],
    api_s=api["elapsed_s"],
    historical_api_s=oldapi["elapsed_s"],
    historical_api=oldapi["state"],
    policy=policy(current),
    historical_policy=policy(past),
    solver=current["solver"]["execution"],
    balance=balance,
    mechanics=mechanics,
    force_scale=P,
    arm=L,
    applied=applied,
    support=support,
    closure=closure,
    load_check=loads,
    work_J=work,
    quadratic_J=quad,
    partition_gap=partition,
    energies_J=dict(zip(blocks, sums)),
    same_u_axes_only_J=dict(zip(blocks, prior)),
    drill_share=sums[-1] / sums.sum(),
    condition=condition,
    local=maxima,
    comparisons=comparisons,
    nodal_diff=nodal_diff,
    comparable=same if not twist else None,
    elemental_assembly_passes=len(captured) // len(conn),
    observations=observation,
    historical_observations=baseline,
    accuracy=accuracy,
    precise=precise,
    oracle=oracle_ok,
    recovered=recovered,
    passed=passed,
)
save(out / "result.json", result)
print(cell, api["state"], accuracy, mechanics, precise, recovered, oracle_ok, same, passed, flush=True)
