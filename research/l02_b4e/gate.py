"""Reproduce the archived fields and signed doublet maps. No spectral extraction."""

import json
import sys
import csv
from pathlib import Path
import numpy as np
from scipy.sparse import load_npz
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
data = home / "data"
assert all(t["num_threads"] == 1 for t in threadpool_info())
G = dict(np.load(data / "study/geometry.npz"))
X, R, d, T, planar = (G[k] for k in ("X", "R", "d", "T", "planar"))
L, b, P = 0.3048, 0.02794, 4.4482216152605
E, nu, t = 199947961501.88248, 0.22, 0.008128
names = ("membrane", "bending", "shear", "drilling")


def rows(name):
    return list(csv.DictReader((data / name).read_text().splitlines()))


def read(f):
    return json.loads((data / f).read_bytes())


errors = {}


def check(label, a, target, scale=None):
    if scale is None:
        scale = np.max(np.abs(target))
    err = float(np.max(np.abs(a - target)) / scale)
    errors[label] = err
    assert err <= 1e-8, (label, err, scale)


contract = read("inputs/contract.json")
assert contract == read("sources/b4/contract.json")
phys = contract["physics"]
check("length", 0.0254 * phys["length_in"], L)
check("width", 0.0254 * phys["width_in"], b)
check("thickness", 0.0254 * phys["t_in"], t)
check("E", P / 0.0254**2 * phys["E_psi"], E)
assert phys["nu"] == nu
s, y = np.meshgrid(np.linspace(0, L, 49), np.linspace(-b / 2, b / 2, 5), indexing="ij")
theta = s * np.pi / (2 * L)
ideal = np.stack([s, y * np.cos(theta), y * np.sin(theta)], -1).reshape(245, 3)
check("coordinates", X, ideal, L)
conn = np.array([5 * i + j for i in range(48) for j in range(4)])[:, None] + [0, 5, 6, 1]
dofs = np.arange(1470).reshape(-1, 6)
idx = dofs[conn].reshape(192, 24)
check("proper R", np.linalg.det(R), 1.0)
check("orthogonal R", R @ R.transpose(0, 2, 1), np.eye(3))
check("normal offsets", np.cross(d, R[:, None, 2]), 0, L)
xr = (X[conn] + d) @ R.transpose(0, 2, 1)
check("plane", np.ptp(xr[:, :, 2], axis=1), 0, L)
check("xy", xr[:, :, :2] - xr[:, 0:1, :2], G["xy"] - G["xy"][:, :1], L)
metric = np.tile([1, 1, 1, 1 / L, 1 / L, 1 / L], 4)


def mat(label, a, z):
    check(label, a * metric[None, :] * metric[:, None], z * metric[None, :] * metric[:, None])


def to_physical(q):
    v = np.zeros((245, 6))
    v[5:] = q.reshape(-1, 6)
    v[:, 3:] /= L
    return v


db = data / "figures-doublet"
frames = np.load(db / "doublet.npz")
keys = ["difference2", "bisector2"]
fields = np.array([frames[k] for k in keys])
assert (fields[:, 242, 1] > 0).all() and not fields[:, :5].any()
q = (fields[:, 5:] * [1, 1, 1, L, L, L]).reshape(2, 1440)
check("q gram", q @ q.T, np.eye(2))
check("physical", np.stack([to_physical(v) for v in q]), fields)
tab = {(z["direction"], int(z["operator"])): z for z in rows("figures-doublet/DOUBLET.csv")}
refmap = rows("figures-doublet/DOUBLET_FACETS.csv")
sn, cs = [float(tab[k, 0]["raw_norm"]) / 2 for k in keys]
U, V = [np.load(data / f"spectrum/pairs{i}.npz")["vectors"][:, :2] for i in (0, 1)]


def projector(basis, v):
    return basis @ (basis.T @ v)


def pair(sign):
    a = cs * q[1] - sign * sn * q[0]
    b0 = cs * q[1] + sign * sn * q[0]
    return np.linalg.norm(a - projector(U, a)) + np.linalg.norm(b0 - projector(V, b0)), sign, a, b0


win, other = sorted([pair(sig) for sig in (-1, 1)], key=lambda z: z[0])
gap, sig, left, right = win
assert gap < 1e-8 < other[0]
cosine = cs**2 - sn**2
check("from K0", projector(V, left), cosine * right)
check("from K1", projector(U, right), cosine * left)
check("paired sum", left + right, 2 * cs * q[1])
check("paired difference", right - left, sig * 2 * sn * q[0])
check("principal norms", np.linalg.norm([left, right], axis=1), 1.0)
angle = np.degrees(2 * np.arctan2(sn, cs))
check("angle", angle, float(rows("analysis/ANGLES.csv")[0]["angle2_deg"]))
np.savez_compressed(
    out / "fields.npz",
    D2=fields[0],
    BIS2=fields[1],
    principal0=to_physical(left),
    principal1=to_physical(right),
    qD=q[0],
    qBIS=q[1],
    q0=left,
    q1=right,
    conn=conn,
)
results = read("study/results.json")
works = {}
loadrows = {}
for o in (0, 1):
    op = "K" + str(o)
    blocks = T[o, :, None].transpose(0, 1, 3, 2) @ planar @ T[o, :, None]
    Kloc = blocks.sum(1)
    # Each of the 24 unit columns checks the ordering, sign and axes.
    unit = np.eye(24).reshape(1, 24, 4, 6)
    trans = unit[:, :, :, :3] + o * np.cross(unit[:, :, :, 3:], d[:, None])
    rotations = np.broadcast_to(unit[:, :, :, 3:], trans.shape)
    rot = R.transpose(0, 2, 1)[:, None]
    built = np.concatenate([trans @ rot, rotations @ rot], axis=-1).reshape(192, 24, 24).transpose(0, 2, 1)
    check(op + " map", built, T[o])
    for case in ("FY", "FZ"):
        folder = data / "inputs" / case
        m = json.loads((folder / "model.json").read_bytes())["materials"]["shell"]
        assert (m["E"], m["nu"], m["t"]) == (E, nu, t)
        p = dict(np.load(folder / op / "primary.npz"))
        pf = dict(np.load(folder / "preflight.npz"))
        for k, target in [("xyz", X), ("conn", conn), ("fixed", np.arange(30)), ("dofs", dofs)]:
            assert np.array_equal(p[k], target) and np.array_equal(pf[k], target), k
        assert np.array_equal(p["free"], np.arange(30, 1470))
        force = np.zeros((245, 6))
        force[-5:, 1 if case == "FY" else 2] = P * np.array([1, 2, 2, 2, 1]) / 8
        prefix = op + case
        check(prefix + " load", p["f"], force.ravel(), P)
        old = np.load(folder / "B4a.npz")
        new = np.load(folder / "local.npz")
        check(prefix + " projections", old["xp"], X[conn] + d, L)
        check(prefix + " B4b map", new["T"], T[1])
        check(prefix + " arms", new["arms"], d)
        mat(prefix + " local", new["local_K"], planar.sum(1))
        elements = np.load(folder / op / "elements.npz")
        Ke = elements["K" if o else "Ke"]
        mat(prefix + " elements", Ke, Kloc)
        K, F = [load_npz(folder / op / f).tocsr() for f in ("K.npz", "reduced.npz")]
        assert K.shape == (1470, 1470) and F.shape == (1440, 1440)
        rr = K[30:, 30:]
        check(prefix + " reduction", np.max(abs((rr + rr.T) * 0.5 - F)), 0, np.max(abs(F)))
        for v, k in zip(fields, keys):
            name = prefix + k
            el = v[conn].reshape(192, 24)
            local = (T[o] @ el[..., None])[..., 0]
            values = np.einsum("ei,ebij,ej->eb", local, planar, local, optimize=True)
            ref = tab[k, o]
            rho = float(ref["quotient"])
            expected = np.array(
                [[float(r[j]) for j in names] for r in refmap if r["direction"] == k and int(r["operator"]) == o]
            )
            assert expected.shape == (192, 4)
            for j, block in enumerate(names):
                val = float(ref[block]) * rho
                check(name + " " + block, values[:, j].sum(), val)
                check(name + " map " + block, values[:, j], expected[:, j], val)
            flat = v.ravel()
            check(name + " global", flat @ (K @ flat), rho)
            check(name + " reduced", flat[30:] @ (F @ flat[30:]), rho)
            check(name + " element", np.einsum("ei,eij,ej->", el, Ke, el, optimize=True), rho)
            sumforce = np.bincount(idx.ravel(), weights=(Ke @ el[..., None]).ravel(), minlength=1470)
            check(name + " scatter", sumforce, K @ flat)
            load = p["f"] @ flat
            check(name + " p", load, float(ref["p" + case]))
            comp = load**2 / values.sum()
            check(name + " C", comp, float(ref["C" + case]))
            works[op + "_" + k] = dict(zip(names, values.sum(0))) | dict(total=values.sum())
            loadrows[name] = dict(N=load, J=comp)
shares = {}
for case in ("FY", "FZ"):
    inc = results["directions"][case]["change_J"]
    delta = loadrows["K1" + case + "difference2"]["J"] - loadrows["K0" + case + "difference2"]["J"]
    expected = float(tab[keys[0], 1]["C" + case]) - float(tab[keys[0], 0]["C" + case])
    check("ratio " + case, delta / inc, expected / inc)
    shares[case] = dict(variation_J=delta, full_difference_J=inc, ratio=delta / inc)
report = dict(
    passed=True,
    errors=errors,
    maximum=max(errors.values()),
    blocks=works,
    load=loadrows,
    shares=shares,
    relative_sign=sig,
    angle_deg=angle,
    membership_error=gap,
    other_sign_error=other[0],
    material=m,
    geometry=dict(L=L, b=b, axis="X", twist_deg=90),
    threads=threadpool_info(),
)
(out / "gate.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
print(len(errors), report["maximum"], works, shares)
