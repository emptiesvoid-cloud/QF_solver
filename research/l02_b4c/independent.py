"""Second implementation. No imports from the primary analysis or QF. Use only archived arrays and contracts."""

from math import fsum, sqrt
from pathlib import Path
import csv
import json
import sys
import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_info


def read(p):
    return json.loads(p.read_bytes())


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def norm(x):
    return sqrt(fsum(float(a) ** 2 for a in x))


def unit(x):
    return x / norm(x)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return np.array([y * w - z * v, z * u - x * w, x * v - y * u])


def mx(x):
    return np.max(np.abs(x), initial=0)


home, out = map(Path, sys.argv[1:3])
inp = home / "inputs"
primary = home / "study"
spectrum = home / "spectral"
assert all(p["num_threads"] == 1 for p in threadpool_info())
length = 0.3048
scale = np.tile([1, 1, 1, 1 / length, 1 / length, 1 / length], 245)
blocks = ("membrane", "bending", "shear", "drilling")
m = read(inp / "FY/model.json")
pt = np.array(m["nodes"])
faces = np.array([v["nodes"] for v in m["elements"]])
mapping = (faces[:, :, None] * 6 + np.arange(6)).reshape(-1, 24)
mat = m["materials"]["shell"]
E, t, nu = mat["E"], mat["t"], mat["nu"]
base = E / (1 - nu**2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
law = [base * t, base * t**3 / 12, np.eye(2) * (5 / 6) * E * t / (2 + 2 * nu), np.array([[1e-4 * E * t]])]
nodes = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
natural = nodes / sqrt(3)
points = (0.0, 0.5 - 0.5 / sqrt(3), 0.5, 0.5 + 0.5 / sqrt(3), 1.0)


def shapes(s, r):
    a = 1 + nodes[:, 0] * s
    b = 1 + nodes[:, 1] * r
    return a * b * 0.25, nodes[:, 0] * b * 0.25, nodes[:, 1] * a * 0.25


def recover(x):
    # Normal from tangents at the bilinear centre, not the diagonal formula.
    _, gx, gy = shapes(0.0, 0.0)
    n = unit(cross(gx @ x, gy @ x))
    y = unit(cross(n, x[1] - x[0]))
    frame = np.array([cross(y, n), y, n])
    delta = x - x.mean(0)
    d = -np.outer(delta @ n, n)
    coords = delta @ frame[:2].T
    # Value of each of the 24 global unit probes in the facet chart.
    global_unit = np.eye(24).reshape(24, 4, 6)
    angular = global_unit[:, :, 3:] @ frame.T
    disp = global_unit[:, :, :3]
    rot_arm = np.cross(global_unit[:, :, 3:], d)
    K = np.zeros((2, 4, 24, 24))
    vG = []
    weight = []
    for s, r in natural:
        v, ds, dr = shapes(s, r)
        (a, b), (c, h) = ds @ coords, dr @ coords
        jac = a * h - b * c
        assert jac > 0
        weight.append(jac)
        dx = (h * ds - b * dr) / jac
        dy = (a * dr - c * ds) / jac
        p, q, normal = angular.transpose(2, 0, 1)
        local = []
        for op in range(2):
            u, vv, w = ((disp + op * rot_arm) @ frame.T).transpose(2, 0, 1)
            ex = u @ dx
            ey = vv @ dy
            uy = u @ dy
            vx = vv @ dx
            km = np.vstack([ex, ey, uy + vx])
            kb = np.vstack([q @ dx, -p @ dy, q @ dy - p @ dx])
            spin = 0.5 * (vx - uy)
            rz = normal @ v

            def tangent(i, j, index):
                N, xi, eta = shapes(i, j)
                diff = (xi, eta)[index]
                ax, ay = diff @ coords
                return w @ diff + (q @ N) * ax - (p @ N) * ay

            gu = ((1 - r) * tangent(0, -1, 0) + (1 + r) * tangent(0, 1, 0)) / 2
            gv = ((1 - s) * tangent(-1, 0, 1) + (1 + s) * tangent(1, 0, 1)) / 2
            ks = np.vstack([h * gu - b * gv, a * gv - c * gu]) / jac
            for k, probe in enumerate((km, kb, ks, (rz - spin)[None, :])):
                K[op, k] += jac * (probe.T @ (law[k] @ probe))
            local.append([rz, spin])
        vG.append(local)
    return K, d, vG, weight


data = [recover(pt[face]) for face in faces]
K, d, drill, w = map(np.asarray, zip(*data))
K = K.transpose(1, 2, 0, 3, 4)
summary = dict(elements=192, checked=[], sparse=[], edge={}, fit={}, drilling={}, spectral={})
u = {}
en = {}
forces = {}
for key in ("FY", "FZ"):
    for o in range(2):
        folder = inp / key / ("K" + str(o))
        item = np.load(folder / "primary.npz")
        assert np.array_equal(item["dofs"], np.arange(1470).reshape(-1, 6))
        assert np.array_equal(item["f"], forces.setdefault(key, item["f"]))
        q = item["u"]
        u[key, o] = q
        A = sparse.load_npz(folder / "K.npz")
        r = A @ q - forces[key]
        res = mx(r[30:] * scale[30:]) / mx(forces[key] * scale)
        ext = (forces[key] + item["reactions"]).reshape(-1, 6)
        torque = np.array([fsum((cross(x, v[:3]) + v[3:])[i] for x, v in zip(pt, ext)) for i in range(3)])
        moment = norm(torque) / (4.4482216152605 * length)
        assert res < 1e-8 and ((moment < 1e-8) == bool(o))
        vals = np.load(folder / "elements.npz")["K" if o else "Ke"][:192]
        native = K[o].sum(0)
        rel = mx((native - vals) * np.outer(scale[:24], scale[:24])) / mx(vals * np.outer(scale[:24], scale[:24]))
        # CSC accumulation by column in reverse element order.
        index = mapping[::-1]
        dst = sparse.csc_matrix(
            (
                native[::-1].transpose(0, 2, 1).ravel(),
                (np.tile(index, (1, 24)).ravel(), np.repeat(index, 24, axis=1).ravel()),
            ),
            shape=A.shape,
        )
        err = mx((dst - A).data) / mx(A.data)
        assert max(rel, err) < 1e-10
        summary["sparse"].append(dict(load=key, K=o, residual=res, moment=moment, matrix_gap=err, element_gap=rel))
        for op in range(2):
            a = q[mapping]
            en[key, o, op] = 0.5 * np.einsum("ni,knij,nj->kn", a, K[op], a, optimize=True)
    F = forces[key]
    q0, q1 = u[key, 0], u[key, 1]
    direct = fsum((q1 - q0) * F)
    value = np.einsum("ni,knij,nj->kn", q0[mapping], K[0] - K[1], q1[mapping], optimize=True)
    m0, m1 = [sparse.load_npz(inp / key / ("K" + str(i)) / "K.npz") for i in range(2)]
    # Transposed cross form. Its antisymmetric correction differs from that of the first implementation.
    r0 = m0 @ q0 - F
    r1 = m1 @ q1 - F
    correction = fsum(q0 * r1) - fsum(q1 * r0) + fsum(q1 * ((m0 - m0.T) @ q0))
    record = np.load(primary / (key + ".npz"))
    error = max(abs(value.sum() + correction - direct), mx(value - record["attribution"])) / abs(direct)
    ep = max(mx(en[key, a, b] - record["energy"][a, b]) / en[key, a, b].sum() for a in range(2) for b in range(2))
    assert max(error, ep) < 1e-8
    summary["checked"].append(
        dict(
            load=key,
            C_delta=direct,
            contributions=value.sum(1),
            correction_J=correction,
            attribution_gap=error,
            cross_energy_gap=ep,
        )
    )
for rec in rows(primary / "CROSS_ENERGY_MATRIX.csv"):
    values = en[rec["load"], int(rec["displacement"]), int(rec["operator"])]
    assert abs(values.sum() - float(rec["total_J"])) < 1e-8 * values.sum()
    assert mx(values.sum(1) - [float(rec[k]) for k in blocks]) < 1e-8 * values.sum()
print("Reconstruction, sparse matrices, energies and compliance independently verified", flush=True)

# Common-point readback using the exact quadratic polynomial of the lift mismatch.
inc = {}
for j, f in enumerate(faces):
    for k in range(4):
        inc.setdefault(tuple(sorted([int(f[k]), int(f[(k + 1) % 4])])), []).append(j)
pairs = sorted((edge, v) for edge, v in inc.items() if len(v) == 2)
assert len(pairs) == 332
sizes = {}
for key, y in u.items():
    state = y.reshape(-1, 6)
    sizes[key] = max(np.linalg.norm(state[:, :3], axis=1).max(), length * np.linalg.norm(state[:, 3:], axis=1).max())
gaps = []
count = 0
for rec in rows(primary / "EDGE_COMPATIBILITY.csv"):
    (i, j), (e, g) = pairs[int(rec["edge"])]
    key = rec["load"], int(rec["u"])
    field = u[key].reshape(-1, 6)
    op = int(rec["K"])
    s = float(rec["s"])

    def arm(node):
        return d[e, list(faces[e]).index(node)] - d[g, list(faces[g]).index(node)]

    t0, t1 = field[[i, j], 3:]
    a, b = arm(i), arm(j)
    linear = (1 - s) * cross(t0, a) + s * cross(t1, b)
    poly = op * linear - cross((1 - s) * t0 + s * t1, (1 - s) * a + s * b)
    err = (
        max(
            abs(norm(poly) - float(rec["lift_gap_m"])),
            abs(op * norm(linear) - float(rec["projected_gap_m"])),
            float(rec["physical_m"]),
            length * float(rec["rotation_rad"]),
        )
        / sizes[key]
    )
    # Scatter independently from two disjoint element slices.
    vals = [
        (1 - s) * u[key][mapping[f]].reshape(4, 6)[list(faces[f]).index(i)]
        + s * u[key][mapping[f]].reshape(4, 6)[list(faces[f]).index(j)]
        for f in (e, g)
    ]
    assert np.array_equal(vals[0], vals[1])
    gaps.append(err)
    count += 1
assert count == 332 * 8 * 5 and max(gaps) < 1e-10
summary["edge"] = dict(records=count, gap=max(gaps))


# Independent fit via centroid and three angular normal equations.
def patch(kind, i):
    if kind == "pair":
        return pairs[i][1]
    if kind == "facet":
        return [i]
    if kind == "macro":
        e = 4 * (i // 3) + i % 3
        return [e, e + 1, e + 4, e + 5]
    if kind == "lane":
        return list(range(i, 192, 4))
    if kind == "quarter":
        return list(range(48 * (i - 1), 48 * i))
    return list(range(4 * i, 4 * (i + (1 if kind == "band" else 2))))


errors = []
qerrors = []
for rec in rows(primary / "RIGID_DEFORMING_DECOMPOSITION.csv"):
    es = patch(rec["kind"], int(rec["id"]))
    ns = sorted(set(faces[es].ravel()))
    a = int(rec["u"])
    op = int(rec["K"])
    key = rec["load"]
    v = u[key, a].reshape(-1, 6)
    center = pt[ns].mean(0)
    x = pt[ns] - center
    h2 = max(np.sum((x - p) ** 2, axis=1).max() for p in x)
    M = (np.sum(x * x) + len(ns) * h2) * np.eye(3) - x.T @ x
    rhs = np.cross(x, v[ns, :3]).sum(0) + h2 * v[ns, 3:].sum(0)
    axis = np.linalg.solve(M, rhs)
    translation = v[ns, :3].mean(0)
    rig = np.hstack([translation + np.cross(axis, pt - center), np.tile(axis, (len(pt), 1))])
    qerrors.append(
        mx(
            np.r_[translation, axis * length]
            - np.array([float(rec[k]) for k in ("tx", "ty", "tz", "rx", "ry", "rz")])
            * [1, 1, 1, length, length, length]
        )
        / sizes[key, a]
    )
    v0 = rig[faces[es]].reshape(len(es), 24)
    v1 = (v - rig)[faces[es]].reshape(len(es), 24)
    for k, name in enumerate(blocks):
        comp = K[op, k, es]
        left = comp @ v0[..., None]
        right = comp @ v1[..., None]
        check = [0.5 * np.sum(left[:, :, 0] * v0), 0.5 * np.sum(right[:, :, 0] * v1), np.sum(left[:, :, 0] * v1)]
        saved = [float(rec[name + tag]) for tag in ("_rigid_J", "_deforming_J", "_cross_J")]
        errors.append(mx(check - np.array(saved)) / en[key, a, op].sum())
assert len(qerrors) == (192 + 332 + 141 + 48 + 47 + 4 + 4) * 8 and max(max(errors), max(qerrors)) < 1e-8
summary["fit"] = dict(records=len(qerrors), energy_gap=max(errors), kinematic_gap=max(qerrors))
errors = []
gp = []
for rec in rows(primary / "DRILLING_DISTRIBUTION.csv"):
    e, g, a, o = [int(rec[k]) for k in ("e", "gauss", "u", "K")]
    key = rec["load"]
    rz, spin = drill[e, g, o] @ u[key, a][mapping[e]]
    gam = rz - spin
    Edr = 0.5 * law[3][0, 0] * gam * gam * w[e, g]
    errors.append(abs(Edr - float(rec["J"])) / en[key, a, o].sum())
    gp.append(
        max(abs(rz - float(rec["r"])), abs(spin - float(rec["spin"])), abs(gam - float(rec["gap"])))
        * length
        / sizes[key, a]
    )
assert len(gp) == 6144 and max(max(errors), max(gp)) < 1e-8
summary["drilling"] = dict(records=len(gp), energy_gap=max(errors), field_gap=max(gp))
print("Independent edge, neighbourhood and drilling checks complete", flush=True)
vectors = np.load(spectrum / "trials.npz")
errors = []
relative = []
neg = []
for rec in rows(spectrum / "RAYLEIGH.csv"):
    op = int(rec["operator"][-1])
    q = vectors[rec["operator"] + "_" + rec["field"]]
    y = np.zeros(1470)
    y[30:] = q
    a = (scale * y)[mapping]
    result = np.zeros(1470)
    np.add.at(result, mapping, (K[op].sum(0) @ a[..., None])[:, :, 0])
    Sx = (scale * result)[30:]
    denom = float(rec["rayleigh"])
    rho = fsum(Sx * q) / fsum(q * q)
    errors.append(abs(denom - rho) / abs(denom))
    r = np.linalg.norm(Sx - rho * q) / abs(rho) / np.linalg.norm(q)
    relative.append(abs(r - float(rec["residual_relative"])) / max(r, 1.0))
    if rho < 0:
        neg.append(rec["field"])
assert max(errors) < 1e-8 and max(relative) < 1e-8
summary["spectral"] = dict(
    count=len(errors), max_rayleigh_gap=max(errors), max_residual_gap=max(relative), negative=neg
)
summary["passed"] = True
summary["solver_modules"] = [k for k in sys.modules if k.startswith(("solveur", "historical_K"))]
assert not summary["solver_modules"]
(out / "review.json").write_text(
    json.dumps(summary, indent=2, sort_keys=True, allow_nan=False, default=lambda v: v.tolist()) + "\n",
    encoding="utf-8",
    newline="\n",
)
print("Independent read passed", summary["spectral"])
