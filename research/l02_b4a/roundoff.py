"""Supplementary readback only, selected after seeing the raw rigid-mode forces."""

import csv
from fractions import Fraction as Q
import json
from math import hypot
import numpy as np
from threadpoolctl import threadpool_info


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def mul(A, u):
    return [dot(row, u) for row in A]


def rational(A):
    return [list(map(Q, row)) for row in A.tolist()]


def read_roundoff(here):
    # Three factorizations of exactly the same bilinear form. No change to a matrix.
    assert all(p["num_threads"] == 1 for p in threadpool_info())
    data = here / "data"
    frozen = json.loads((here / "witnesses.json").read_bytes())
    geometry = json.loads((data / "geometry.json").read_bytes())
    prop = frozen["material"]
    E, t, nu = map(Q, [prop["E"], prop["t"], prop["nu"]])
    Et = E * t / (1 - nu**2)
    Gt = Q(prop["shear_factor"]) * E * t / (2 * (1 + nu))
    drilling = Q(prop["drilling_scale"]) * E * t

    def constitutive(e):
        a, b, c, d, f, g, i, j, k = e
        return [
            Et * (a + nu * b),
            Et * (b + nu * a),
            Et * (1 - nu) * c / 2,
            Et * t * t * (d + nu * f) / 12,
            Et * t * t * (f + nu * d) / 12,
            Et * t * t * (1 - nu) * g / 24,
            Gt * i,
            Gt * j,
            drilling * k,
        ]

    basis = [[int(j % 6 == a) for j in range(24)] for a in range(3)]

    def metric(F):
        v = list(map(float, F))
        return dict(force_N=v, ratio=hypot(*v) / 4.4482216152605)

    results = []
    with (data / "rigid.csv").open(encoding="utf-8", newline="") as stream:
        for record in csv.DictReader(stream):
            if record["operator"] != "C" or record["points"] != "physical" or float(record["F_P"]) <= 1e-8:
                continue
            key, origin, mode = record["case"], int(record["origin"]), record["mode"]
            w = frozen["records"][key]
            m = frozen["modes"].index(mode)
            u = list(map(Q, w["physical"][origin][m]))
            with np.load(data / (key + ".npz"), allow_pickle=False) as store:
                C, T, Kp = map(lambda name: rational(store[name]), ("C_total", "T", "local_total"))
                gauss = [rational(B) for B in store["strain"][:4]]
                g = store["C_total_action"][0, origin, m]
            tu = mul(T, u)
            col = [mul(T, b) for b in basis]
            direct = metric(mul(basis, mul(C, u)))
            chain = metric(mul(col, mul(Kp, tu)))
            p = [Q(0)] * 3
            for B, sample in zip(gauss, geometry[key]["samples"][:4], strict=True):
                stress = constitutive(mul(B, tu))
                for i, test in enumerate(col):
                    p[i] += Q(sample["det_m2"]) * dot(mul(B, test), stress)
            factored = metric(p)
            results.append(
                dict(
                    case=key,
                    origin=origin,
                    mode=mode,
                    observed=float(record["F_P"]),
                    action_ratio=float(record["action_ratio"]),
                    stored_action_sum=metric(mul(basis, list(map(Q, g.tolist())))),
                    stored_C=direct,
                    stored_T_Kp=chain,
                    gauss_bilinear=factored,
                )
            )
    return dict(selection="post hoc, every C physical row with raw F/P > 1e-8", rows=results)
