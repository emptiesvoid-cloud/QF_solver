"""Descriptive decomposition at the six points, only for the already captured trials."""

from pathlib import Path
import sys
import csv
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import OUT, CASES, TH, S, TIES, entry, csvout, identity, bary, quad, read
from basis import guard, MODES, data, evaluate, dot, rms, average


def link(y, J, rs):
    # Covariant samples in the order ABCDEF
    ar, bs = y[:, :, 0].T, y[:, :, 1].T
    tx = ar[5] - ar[3] - (bs[5] - bs[4])
    cr = (2 * ar[1] - bs[1] + ar[2] + bs[2]) / 3
    cs = (2 * bs[0] - ar[0] + ar[2] + bs[2]) / 3
    return (
        np.stack((cr[:, None] + tx[:, None] * (rs[:, 1] - 1 / 3), cs[:, None] - tx[:, None] * (rs[:, 0] - 1 / 3)), -1)
        @ np.linalg.inv(J).T
    )


def firsts():
    with (OUT / "POLYNOMIAL_REPRODUCTION.csv").open() as f:
        rows = list(csv.DictReader(f))
    out = []
    for c in CASES:
        for tri in (0, 1):
            for family in ("w", "vx", "vy", "combined", "K", "Gx", "Gy", "Gxy"):
                part = [r for r in rows if r["family"] == family and r["name"] == c["name"] and int(r["tri"]) == tri]
                assert len(part) == 10
                for d in ("D1", "D2", "D3", "D4"):
                    for kind in ("scaled", "mean_error_scaled"):
                        bad = [r for r in part if float(r[d + "_" + kind]) > 1e-8]
                        n = min((int(r["degree"]) for r in bad), default=4)
                        first = [r for r in bad if int(r["degree"]) == n]
                        out.append(
                            dict(
                                **identity(c),
                                tri=tri,
                                family=family,
                                representation=d,
                                quantity=kind,
                                first_degree=n if first else "none_through_3",
                                first_monomials=" ".join(r["id"] for r in first),
                                failures=len(bad),
                                all_failures=" ".join(r["id"] for r in bad),
                            )
                        )
    csvout("FIRST_DEFECTS.csv", out)


def main():
    entry()
    guard()
    firsts()
    N, w = quad()
    items = []
    checks = []
    for c in CASES:
        for j in range(2):
            z, _, xyz, p, mat, u = data(c, j)
            x = xyz[:, :2]
            J = x[1:] - x[0]
            paths = read(OUT / "samples" / (c["name"] + f"-{j}.npz"))
            q0, q1, q2, q3, q4 = paths["gamma"]
            grad = evaluate(c, mat, bary(TIES) @ x)["gw"]
            slopes = u[:, 2::6]
            a = slopes[:, 1:] - slopes[:, :1]
            sv = u.reshape(-1, 3, 6)
            v = np.stack([sv[:, :, 4], -sv[:, :, 3]], -1)
            exact_v = evaluate(c, mat, bary(TIES) @ x)["values"][:, :, 1:]
            e_w = a[:, None, :] - grad @ J.T
            e_v = (bary(TIES) @ v - exact_v) @ J.T
            link0 = link(paths["exact_ties"], J, N[:, 1:])
            werr = link(e_w, J, N[:, 1:])
            verr = link(e_v, J, N[:, 1:])
            defect = q3 - q0
            pieces = dict(w=werr, v=verr, continuous_link=link0 - q0, delta=q3 - q2)
            observed = dot(defect, defect, w)
            denom = np.maximum(observed, 1e-20 * TH**2)
            closure = np.max(abs(sum(pieces.values()) - defect), axis=(1, 2)) / TH
            checks.append(max(closure))
            for k, mode in enumerate(MODES):
                row = dict(
                    name=c["name"],
                    tri=j,
                    id=mode["id"],
                    vector_gap=closure[k],
                    total_rms_Q=S * np.sqrt(observed[k]),
                    nodal_linked_rms_Q=S * rms(werr[k : k + 1] + verr[k : k + 1], w)[0],
                    linked_before_rms_Q=S * rms(q2[k : k + 1] - q0[k : k + 1], w)[0],
                )
                total = 0.0
                for label, b in pieces.items():
                    value = dot(b[k : k + 1], b[k : k + 1], w)[0]
                    project = dot(b[k : k + 1], defect[k : k + 1], w)[0]
                    mean = average(b[k : k + 1], w)[0]
                    row[label + "_rms_Q"] = S * np.sqrt(value)
                    row[label + "_x"] = S * mean[0]
                    row[label + "_y"] = S * mean[1]
                    row[label + "_signed"] = project / denom[k] if observed[k] > TH**2 * 1e-16 else ""
                    total += project
                    for other, bb in pieces.items():
                        if other == label:
                            break
                        row[label + "_" + other + "_twice_Q2"] = 2 * S**2 * dot(b[k : k + 1], bb[k : k + 1], w)[0]
                row["signed_gap_theta2"] = abs(total - observed[k]) / TH**2
                items.append(row)
    csvout("REPRESENTATION_CHANNELS.csv", items)
    print(max(checks), max(r["signed_gap_theta2"] for r in items))
    assert max(checks) < 1e-8


if __name__ == "__main__":
    main()
