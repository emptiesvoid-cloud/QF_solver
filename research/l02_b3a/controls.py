"""Cross-facet neighbors and extra quadrature for the directional split."""

import numpy as np
from mechanics import a, b, dot, s, sq


def adjacency(key, con, xy, elems):
    pairs = {"diagonal": [], "horizontal": [], "vertical": []}
    seen = {}
    for e, face in enumerate(con):
        for i, j in zip(face, np.roll(face, -1)):
            if (j, i) in seen:
                dx, dy = xy[i] - xy[j]
                label = "vertical" if dx == 0 else "horizontal" if dy == 0 else "diagonal"
                pairs[label].append([e, seen.pop((j, i))])
            else:
                seen[i, j] = e
    mu = np.array([[float(r["ex"]), float(r["ey"])] for r in elems])
    area = np.array([float(r["area"]) for r in elems])
    assert len(pairs["diagonal"]) * 2 == len(elems)
    for label, idx in pairs.items():
        L, R = np.array(idx).T
        W = area[L] + area[R]
        g = (area[L, None] * mu[L] + area[R, None] * mu[R]) / W[:, None]
        cos = dot(mu[L], mu[R]) / np.sqrt(sq(mu[L]) * sq(mu[R]))
        yield dict(
            id=key,
            edge=label,
            count=len(idx),
            negative=(cos < 0).mean(),
            median_cos=np.median(cos),
            ratio=W @ sq(g) / (area[L] @ sq(mu[L]) + area[R] @ sq(mu[R])),
        )


def directional(field, state, order=24):
    roots, w = np.polynomial.legendre.leggauss(order)
    p = (roots + 1) / 2
    P = T = 0.0
    for i, r in enumerate(p):
        for j, y in enumerate(p):
            z, wt = y, w[i] * w[j] / 4
            if field.tri:
                z *= 1 - r
                wt *= 2 * (1 - r)
                n = np.array([1 - r - z, r, z])
            else:
                n = np.array([(1 - r) * (1 - z), r * (1 - z), r * z, (1 - r) * z])
            X, Y = (n @ field.x).T
            Q = -np.c_[a * np.cos(a * X) * np.sin(b * Y), b * np.sin(a * X) * np.cos(b * Y)] / s
            e = field.shear(r, z)[0] - Q
            P += wt * (field.area @ ((e[:, 0] * Q[:, 1] - e[:, 1] * Q[:, 0]) ** 2 / sq(Q)))
            T += wt * (field.area @ sq(e))
    return dict(
        id=state["id"],
        perp12=state["perp"],
        perp24=P / T,
        abs_gap=abs(P / T - float(state["perp"])),
        total2_rel_gap=abs(T / float(state["err2"]) - 1),
    )
