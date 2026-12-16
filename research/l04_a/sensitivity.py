"""Exhaustive mask XOR and 70-digit audit of every classification difference."""

import csv
import sys
import json
from pathlib import Path
import numpy as np
from mpmath import mp

home, out = map(Path, sys.argv[1:])


def load(name):
    return dict(np.load(home / "inputs" / (name + ".npz")))


z = load("witness")
conn = z["cells"]
X = z["x"][conn]
b = z["basix"]
pairs = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
D = np.vstack((-np.ones(3), np.eye(3)))


def T(x):
    return x.swapaxes(-1, -2)


def det(x):
    return np.sum(np.cross(x[..., 0, :], x[..., 1, :]) * x[..., 2, :], axis=-1)


def gradients(primary):
    g = np.zeros((14, 10, 3))
    g[:, :4] = (4 * b[..., None] - 1) * D if primary else D
    for n, (i, j) in enumerate(pairs, 4):
        g[:, n] = 4 * (b[:, i, None] * D[j] + b[:, j, None] * D[i])
        if not primary:
            g[:, i] -= 0.5 * g[:, n]
            g[:, j] -= 0.5 * g[:, n]
    x = X - X[:, :1]
    if primary:
        return g @ T(np.linalg.inv(T(g) @ x[:, None]))
    A = np.einsum("qnr,enc->eqrc", g, x)
    return g @ (np.cross(np.roll(A, -1, axis=-2), np.roll(A, -2, axis=-2)) / det(A)[..., None, None])


def sigma(u, lo, G, primary):
    a = u[conn]
    base = a[:, :1]
    m = a - base
    if lo is not None:
        r = m - a
        m += ((a - (m - r)) + (-base - r)) + (lo[conn] - lo[conn[:, :1]])
    if primary:
        h = T(m)[:, None] @ G
        f = np.eye(3) + h
        e = 0.5 * (h + T(h) + T(h) @ h)
        value = (f @ (2.1e9 * e)) @ T(f) / np.linalg.det(f)[..., None, None]
    else:
        h = np.einsum("eni,eqnj->eqij", m, G)
        f = h + np.eye(3)
        e = 0.5 * (np.einsum("...ki,...kj->...ij", h, h) + T(h) + h)
        value = (f @ ((e * 2.1e9) @ T(f))) / det(f)[..., None, None]
    return 0.5 * (value + T(value))


mp.dps = 70


def extended(k, q, i, j):
    def convert(arr):
        return mp.matrix(arr.tolist())

    deriv = convert(D)
    beta = [mp.mpf(float(x)) for x in b[q]]
    N = mp.matrix(10, 3)
    for index in range(4):
        N[index, :] = (4 * beta[index] - 1) * deriv[index, :]
    for n, (r, s) in enumerate(pairs, 4):
        N[n, :] = 4 * (beta[r] * deriv[s, :] + beta[s] * deriv[r, :])

    def relative(x):
        return x - mp.ones(10, 1) * x[0, :]

    dx = relative(convert(X[k]))
    G = N * ((N.T * dx) ** -1).T

    def component(u):
        F = mp.eye(3) + relative(u).T * G
        return ((F * (F.T * F - mp.eye(3)) * F.T)[i, j] * 1050000000) / mp.det(F)

    qf = component(convert(state["hi"][conn[k]]) + convert(state["lo"][conn[k]]))
    aster = component(convert(state["u"][conn[k]]))
    return abs(qf - aster) - (mp.mpf("0.0001") + mp.mpf("1e-10") * abs(aster))


operators = [gradients(x) for x in (True, False)]
details = []
counts = []
review = json.loads((home / "review/review.json").read_bytes())
with (home / "history/STRESS_PATHS.csv").open() as fp:
    historical = list(csv.DictReader(fp))
for ix, step in enumerate(z["levels"]):
    state = load(f"level{step}")
    margins = []
    for primary, G in zip([True, False], operators, strict=True):
        a = sigma(state["u"], None, G, primary)
        q = sigma(state["hi"], state["lo"], G, primary)
        margins.append(abs(q - a) - (1e-4 + 1e-10 * abs(a)))
    first, second = margins
    conflict = np.argwhere((first > 0) != (second > 0))
    counts.append(
        dict(level=int(step), primary=int((first > 0).sum()), second=int((second > 0).sum()), different=len(conflict))
    )
    assert (
        counts[-1]["primary"] == int(historical[ix]["count"])
        and counts[-1]["second"] == review["trajectory"][ix]["count"]
    )
    for loc in conflict:
        k, q, i, j = map(int, loc)
        value = extended(k, q, i, j)
        details.append(
            dict(
                step=step,
                cell0=k,
                point0=q,
                component="XYZ"[i] + "XYZ"[j],
                primary_margin_Pa=first[tuple(loc)],
                second_margin_Pa=second[tuple(loc)],
                extended_margin_Pa=mp.nstr(value, 35),
                extended_status="FAIL" if value > 0 else "PASS",
            )
        )
with (out / "ROUNDING.csv").open("w", newline="") as fp:
    wr = csv.DictWriter(fp, fieldnames=list(details[0]), lineterminator="\n")
    wr.writeheader()
    wr.writerows(details)
summary = dict(
    counts=counts,
    affected=len(details),
    extended_outside=sum(z["extended_status"] == "FAIL" for z in details),
    review_preserved=(not review["passed"] and review["agree"] == 91 and len(details) > 0),
)
(out / "sensitivity.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
print(summary)
