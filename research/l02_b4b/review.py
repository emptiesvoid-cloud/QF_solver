"""Second implementation. No solver imports. Read only saved states and B4a scalar tools."""

import json
from math import fsum, hypot, dist
from pathlib import Path
import sys
import numpy as np
from scipy.sparse import load_npz
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
sys.path[:0] = [str(home / "B4a"), str(here.parent / "l02_b1")]
import independent as scalar
from crosscheck import audit_case, inf


def read(path):
    return json.loads(path.read_bytes())


def finish(obj):
    assert "solveur" not in sys.modules and all(p["num_threads"] == 1 for p in threadpool_info())
    (out / "result.json").write_text(
        json.dumps(obj, indent=2, sort_keys=True, allow_nan=False, default=lambda v: v.item()) + "\n"
    )
    print(cell, obj["passed"], flush=True)


cell = out.name.split("-")[1]
src = home / "prepare" / cell
folder = home / "states" / cell
primary = home / ("verify-" + cell)
c = read(src / "checks.json")
api = read(folder / "api.json")["state"]
if not (folder / "native.json").exists():
    finish(dict(cell=cell, api=api, passed=False))
    sys.exit(0)
roof = cell == "NR6"
twist = cell in ("FY", "FZ")
flat = not (roof or twist)
p = dict(np.load(folder / "primary.npz"))
u, f, r, idx, x, connect, free, fixed = (p[k] for k in ("u", "f", "reactions", "dofs", "xyz", "conn", "free", "fixed"))
K = load_npz(folder / "K.npz").tocsr()
z = K @ u
mult = np.ones_like(u)
if twist:
    mult[idx[:, 3:]] = 1 / 0.3048
fs = ((f + r)[idx]).ravel().tolist()
pos = x.tolist()
F = scalar.force(fs)
M = scalar.moments(fs, pos, [0.0, 0.0, 0.0])
P = 4.4482216152605 if twist else (90 * 2500 * 40 * np.sin(np.pi / 180) if roof else c["force_scale"])
L = 0.3048 if twist else (50.0 if roof else 1.0)
size = inf if flat else lambda a: hypot(*a)
work = scalar.dot(f, u)
energy = scalar.dot(z, u) / 2
ratios = dict(
    force=size(F) / P,
    moment=size(M) / P / L,
    residual=inf(((z - f) * mult)[free]) / max(inf((f * mult)[free]), inf((z * mult)[free])),
    energy=abs(2 * energy - work) / max(2 * energy, abs(work)),
)
native = read(folder / "native.json")
a = dict(np.load(src / "preflight.npz"))
assert np.array_equal(
    u[idx], [[row["dofs"][d] for d in ("UX", "UY", "UZ", "RX", "RY", "RZ")] for row in native["displacements"]]
)
local = dict(np.load(primary / "local.npz"))
stored = np.load(folder / "elements.npz")["K"]
gaps = dict(transport=0.0, dual=0.0, work=0.0, virtual=0.0, frame=0.0, nodal=0.0, point_m=0.0)
parents = [[] for _ in x]
sum_energy = []
for j, face in enumerate(connect):
    X = x[face]
    R, d, xp = scalar.frame(X.tolist())
    h = max(dist(X[i], X[i - 1]) for i in range(4))
    v = u[idx[face]].ravel().tolist()
    a0 = scalar.local(v, R, d)
    lv = local["T"][j] @ v
    b0 = scalar.product(local["local_K"][j].tolist(), a0)
    f0 = scalar.dual(b0, R, d)
    fp = scalar.product(stored[j].tolist(), v)
    wt = scalar.dot(v, fp)
    sum_energy.append(wt / 2)
    S = np.tile([1, 1, 1, 1 / h, 1 / h, 1 / h], 4)
    s = np.linalg.norm(stored[j] * np.outer(S, S), 2)
    vn = scalar.qnorm(v, h)
    if vn:
        variation = [(i % 7 - 3) * (h if i % 6 < 3 else 1) for i in range(24)]
        virtual = scalar.dot(variation, fp) - scalar.dot(scalar.local(variation, R, d), b0)
        gaps["transport"] = max(gaps["transport"], scalar.qnorm(scalar.sub(a0, lv), h) / vn)
        gaps["dual"] = max(gaps["dual"], scalar.fnorm(scalar.sub(f0, fp), h) / (s * vn))
        gaps["work"] = max(gaps["work"], abs(scalar.dot(a0, b0) - wt) / (s * vn * vn))
        gaps["virtual"] = max(gaps["virtual"], abs(virtual) / (s * vn * scalar.qnorm(variation, h)))
    item = native["element_results"][j]
    gaps["frame"] = max(gaps["frame"], inf(np.asarray(item["local_frame"]) - R))
    for k, node in enumerate(face):
        row = item["nodal_results"][k]
        assert row["node"] == node
        gaps["point_m"] = max(gaps["point_m"], dist(row["coordinates"], X[k]))
        parents[node].append((j, np.array(R), row))
keys = ("membrane_strain", "curvature", "shear_strain", "shell_top_von_mises", "shell_bottom_von_mises")
scales, gap = dict.fromkeys(keys, 0.0), dict.fromkeys(keys, 0.0)
counts = {}
for i, row in enumerate(native["nodal_results"]):
    info = row["shell_recovery"]
    assert row["node"] == i and len(parents[i]) == info["contributing_element_count"]
    status = info["status"]
    counts[status] = counts.get(status, 0) + 1
    if not flat and not a["defined"][i]:
        assert status == "non_coplanar" and not set(keys).intersection(row) and "axes" not in info
        assert info["element_indices"] == [j for j, _, _ in parents[i]]
        continue
    assert status == "defined"
    n = min([R[2] for j, R, y in parents[i]], key=tuple)
    axis = np.eye(3)[np.flatnonzero(abs(n) <= min(abs(n)) + 1e-10)[0]]
    t = scalar.unit(scalar.sub(axis, scalar.mul(scalar.dot(axis, n), n)))
    target = np.array([t, scalar.cross(n, t), n])
    gaps["frame"] = max(gaps["frame"], inf(target - info["axes"]))
    for key in keys:
        samples = []
        for j, R, y in parents[i]:
            vals = y[key]
            if key in keys[:2]:
                xx, yy, g = vals
                tensor = R[:2].T @ np.array([[xx, g / 2], [g / 2, yy]]) @ R[:2]
                m = target[:2] @ tensor @ target[:2].T
                vals = [m[0, 0], m[1, 1], 2 * m[0, 1]]
            if key == "shear_strain":
                vals = target[:2] @ (R[:2].T @ vals)
            samples.append(vals)
        scales[key] = max(scales[key], inf(np.array(samples)))
        gap[key] = max(gap[key], inf(np.mean(samples, axis=0) - np.array(row[key])))
for k in keys:
    assert scales[k] or gap[k] == 0
    if scales[k]:
        gaps["nodal"] = max(gaps["nodal"], gap[k] / scales[k])
independent_accuracy = {}
extra = True
if flat:
    report = audit_case(folder, c)
    (out / "crosscheck.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False, default=lambda v: v.item()) + "\n"
    )
    l2 = report["fields"]["relative_L2"]
    if c["kind"] == "plate":
        independent_accuracy = dict(
            center=report["center_relative"], w=l2["w"], work=report["work_relative"], M=l2["M"], Q=l2["Q"]
        )
        limits = [0.01, 0.01, 0.02, 0.05, 0.1]
    else:
        independent_accuracy = dict(
            displacement=report["patch_u_relative"], N=l2["N"], energy=abs(energy / report["patch_exact_energy"] - 1)
        )
        limits = [1e-8] * 3
    extra = (
        report["support_match"]
        and report["load_relative_inf"] <= 1e-12
        and max(report["fields"]["native_sample_relative"].values()) <= 1e-8
    )
elif roof:
    for i, node in enumerate((820, 860)):
        zmm = 1000 * u[idx[node, 2]]
        independent_accuracy[str(i)] = abs(zmm - min(max(zmm, -302.04), -302.00)) / 302.02
    limits = [0.01, 0.01]
else:
    ref = read(home / "prepare/references.json")["bands_in"][cell]
    disp = u[idx[242, 1 if cell == "FY" else 2]] / 0.0254
    independent_accuracy["0"] = abs(disp - min(max(disp, ref[0]), ref[1])) * 2 / sum(ref)
    limits = [0.01]
precise = all(e <= lim for e, lim in zip(independent_accuracy.values(), limits, strict=True))
prior = read(primary / "result.json")
decision_delta = max(abs(v - prior["accuracy"][k]) for k, v in independent_accuracy.items())
historical = dict(np.load(src / "primary.npz"))
agreement = None
if not twist:
    agreement = all(inf(p[key] - historical[key]) <= 1e-8 * inf(historical[key]) for key in ("u", "reactions", "f"))
    before = load_npz(src / "K.npz")
    agreement = agreement and inf((K - before).data) <= 1e-12 * inf(before.data)
    old = read(src / "product.json")
    new = read(folder / "product.json")
    agreement = agreement and all(old["qualification"][k] == new["qualification"][k] for k in ("run_verdict", "status"))
partition = abs(fsum(sum_energy) - energy) / energy
mechanics = max(ratios.values()) <= 1e-8 and energy > 0 and partition <= 1e-8 and not inf(u[fixed]) and not inf(r[free])
recovery = max(gaps.values()) <= 1e-10 and gaps["point_m"] <= 1e-14 and sum(counts.values()) == len(x)
passed = bool(api == "RETURNED" and mechanics and recovery and extra and precise and (twist or agreement))
same_decision = (
    passed == prior["passed"]
    and precise == prior["precise"]
    and mechanics == prior["mechanics"]
    and decision_delta <= 1e-8
)
finish(
    dict(
        cell=cell,
        api=api,
        ratios=ratios,
        partition_gap=partition,
        accuracy=independent_accuracy,
        precise=precise,
        gaps=gaps,
        counts=counts,
        extra=extra,
        mechanics=mechanics,
        recovery=recovery,
        comparable=agreement,
        independent_pass=passed,
        agrees=same_decision,
        accuracy_delta=decision_delta,
        passed=passed and same_decision,
    )
)
