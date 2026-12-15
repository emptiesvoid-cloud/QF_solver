"""A separate scalar readback. NumPy only decodes stored arrays. No solver imports."""

import hashlib
import io
import json
import math
from math import fsum
from pathlib import Path
import sys
import zipfile

import numpy as np
from threadpoolctl import threadpool_info

HOME, OUT = map(Path, sys.argv[1:3])
HERE = Path(__file__).resolve().parent
STUDY = OUT.with_name(OUT.name.replace("independent", "study", 1))
P, L = 4.4482216152605, 0.3048
AXES = [[float(i == j) for j in range(3)] for i in range(3)]


def sub(a, b):
    return [x - y for x, y in zip(a, b, strict=True)]


def add(a, b):
    return [x + y for x, y in zip(a, b, strict=True)]


def mul(s, v):
    return [s * x for x in v]


def dot(a, b):
    return fsum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b):
    u, v, w = a
    x, y, z = b
    return [v * z - w * y, w * x - u * z, u * y - v * x]


def unit(a):
    return mul(1 / math.hypot(*a), a)


def product(A, x):
    return [dot(row, x) for row in A]


def frame(x):
    a, b, c, d = x
    tx = add(sub(b, a), sub(c, d))
    ty = add(sub(d, a), sub(c, b))
    n = unit(cross(tx, ty))
    v = unit(cross(n, sub(b, a)))
    F = [unit(cross(v, n)), v, n]
    center = [fsum(column) / 4 for column in zip(*x)]
    offsets = [mul(dot(sub(center, p), n), n) for p in x]
    return F, offsets, [add(p, r) for p, r in zip(x, offsets)]


def local(u, F, offsets):
    v = []
    for i, r in enumerate(offsets):
        j = 6 * i
        w = u[j + 3 : j + 6]
        v += product(F, add(u[j : j + 3], cross(w, r))) + product(F, w)
    return v


def dual(g, F, offsets):
    G = list(zip(*F))
    result = []
    for i, r in enumerate(offsets):
        j = 6 * i
        f = product(G, g[j : j + 3])
        m = add(product(G, g[j + 3 : j + 6]), cross(r, f))
        result += f + m
    return result


def rigid(x, o, a):
    return [t for p in x for t in (cross(a, sub(p, o)) + a)]


def moments(g, x, o):
    return [dot(rigid(x, o, a), g) for a in AXES]


def force(g):
    return [fsum(g[i::6]) for i in range(3)]


def qnorm(v, h):
    return math.hypot(*(t * (h if i % 6 >= 3 else 1.0) for i, t in enumerate(v)))


def fnorm(g, h):
    return math.hypot(*(t / (h if i % 6 >= 3 else 1.0) for i, t in enumerate(g)))


def element(key, w, operators):
    h = w["h"]
    x = w["x"]
    F, d, xp = frame(x)
    zero = [[0.0] * 3 for _ in x]
    gaps = dict(
        frame=max(math.dist(a, b) for a, b in zip(F, w["frame"])),
        point_m=max(math.dist(a, b) for a, b in zip(xp, w["xp"])),
        rigid=0.0,
        transport=0.0,
        dual=0.0,
        work=0.0,
        energy=0.0,
        matrix=0.0,
        actions=0.0,
        wrench=0.0,
        arbitrary=0.0,
    )
    trials = []
    for i, o in enumerate(w["origins"]):
        physical = [(mul(h, a) + [0.0] * 3) * 4 for a in AXES] + [rigid(x, o, a) for a in AXES + [F[2]]]
        projected = physical[:3] + [rigid(xp, o, a) for a in AXES + [F[2]]]
        for j, (u, v) in enumerate(zip(physical, projected)):
            gaps["rigid"] = max(
                gaps["rigid"],
                qnorm(sub(u, w["physical"][i][j]), h) / h,
                qnorm(sub(v, w["projected"][i][j]), h) / h,
            )
            gaps["transport"] = max(gaps["transport"], qnorm(sub(local(u, F, d), local(v, F, zero)), h) / h)
        trials.extend(physical + projected)
    probes = w["probes"]
    with np.load(STUDY / (key + ".npz"), allow_pickle=False) as data:
        g0 = w["dual"]
        g = dual(g0, F, d)
        for o in w["origins"]:
            gaps["arbitrary"] = max(
                gaps["arbitrary"],
                math.dist(force(g), product(list(zip(*F)), force(g0))) / P,
                math.dist(moments(g, x, o), moments(dual(g0, F, zero), xp, o)) / (P * L),
            )
        for u in probes:
            gaps["arbitrary"] = max(
                gaps["arbitrary"], abs(dot(g, u) - dot(g0, local(u, F, d))) / (fnorm(g, h) * qnorm(u, h))
            )
        for part in ("total", "membrane", "bending", "shear", "drilling"):
            k0 = data["local_" + part].tolist()
            for tag, offsets in (("C", d), ("N", zero)):
                A = data[tag + "_" + part].tolist()
                s = max(map(abs, operators[tag][part]["spectral"]["eigenvalues"]))
                for j, col in enumerate(zip(*A)):
                    basis = [float(k == j) for k in range(24)]
                    expected = dual(product(k0, local(basis, F, offsets)), F, offsets)
                    gaps["matrix"] = max(gaps["matrix"], fnorm(sub(expected, col), h) / (s * qnorm(basis, h)))
                for u in trials + probes:
                    v = local(u, F, offsets)
                    f = product(k0, v)
                    direct = dual(f, F, offsets)
                    stored = product(A, u)
                    scale = s * qnorm(u, h)
                    gaps["dual"] = max(gaps["dual"], fnorm(sub(stored, direct), h) / scale)
                    gaps["energy"] = max(gaps["energy"], abs(dot(u, stored) - dot(v, f)) / (scale * qnorm(u, h)))
                    for du in probes:
                        gaps["work"] = max(
                            gaps["work"],
                            abs(dot(du, stored) - dot(local(du, F, offsets), f)) / (scale * qnorm(du, h)),
                        )
                    target = x if tag == "C" else xp
                    for o in w["origins"]:
                        gaps["wrench"] = max(
                            gaps["wrench"],
                            math.hypot(*force(stored)) / scale,
                            math.hypot(*moments(stored, target, o)) / (scale * h),
                        )
                actions = data[tag + "_" + part + "_action"].tolist()
                for a, points in enumerate(("physical", "projected")):
                    for i, group in enumerate(w[points]):
                        for j, u in enumerate(group):
                            gaps["actions"] = max(
                                gaps["actions"], fnorm(sub(product(A, u), actions[a][i][j]), h) / (s * qnorm(u, h))
                            )
    return gaps


def historical(z, key, ref):
    root = "campaign/" + key + "/"

    def unpack(name):
        with np.load(io.BytesIO(z.read(root + name + ".npz")), allow_pickle=False) as stream:
            return {k: stream[k].tolist() for k in stream.files}

    p = unpack("primary")
    Ks = unpack("elements")["Ke"]
    world = p["xyz"]
    idx = p["dofs"]
    origin = [0.0] * 3
    sums = [[], [], []]
    for K, face in zip(Ks, p["conn"], strict=True):
        x = [world[i] for i in face]
        _, d, _ = frame(x)
        ue = [p["u"][j] for i in face for j in idx[i]]
        g = product(K, ue)
        for j, axis in enumerate(AXES):
            for i, r in enumerate(d):
                sums[j].append(dot(cross(r, axis), g[6 * i : 6 * i + 3]))
    prediction = [fsum(values) for values in sums]
    fixed = set(p["fixed"])
    free = [0.0 if j in fixed else v - p["f"][j] for j, v in enumerate(p["native_internal"])]

    def torque(g):
        return moments([g[j] for ids in idx for j in ids], world, origin)

    ext = add(torque(p["f"]), torque(p["reactions"]))
    gap = sub(add(ext, torque(free)), prediction)
    return dict(
        delta_Nm=prediction,
        external_Nm=ext,
        free_Nm=torque(free),
        gap_Nm=gap,
        closure=math.hypot(*gap) / (P * L),
        ratio=math.hypot(*ext) / (P * L),
        primary_gap=max(
            math.dist(prediction, ref["delta_Nm"]),
            math.dist(ext, ref["external"][3:]),
            math.dist(torque(free), ref["free"][3:]),
        )
        / (P * L),
    )


def main():
    pools = threadpool_info()
    assert pools and all(p["num_threads"] == 1 for p in pools)
    assert "solveur" not in sys.modules and sys.flags.isolated and __debug__
    source = HOME / "L02-B4-public.zip"
    config = json.loads((HERE / "execution.json").read_bytes())
    assert hashlib.sha256(source.read_bytes()).hexdigest() == config["archives"][source.name]
    witnesses = json.loads((HERE / "witnesses.json").read_bytes())["records"]
    op = json.loads((STUDY / "operators.json").read_bytes())
    assert set(op) == set(witnesses) and len(op) == 12
    errors = {k: element(k, w, op[k]) for k, w in witnesses.items()}
    old = json.loads((STUDY / "history.json").read_bytes())
    assert len(old) == 4
    with zipfile.ZipFile(source) as z:
        past = {k: historical(z, k, v) for k, v in old.items()}
    passed = all(max(v.values()) <= 1e-10 and v["point_m"] <= 1e-14 for v in errors.values())
    passed = passed and all(max(v["closure"], v["primary_gap"]) <= 1e-8 for v in past.values())
    report = dict(
        passed=passed,
        errors=errors,
        history=past,
        threads=[p["num_threads"] for p in pools],
        solver_imported="solveur" in sys.modules,
    )
    with (OUT / "independent.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    print("Scalar readback", passed)
    assert passed and not report["solver_imported"]


if __name__ == "__main__":
    main()
