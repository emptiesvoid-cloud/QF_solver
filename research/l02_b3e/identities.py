"""Descriptive identities on the recorded fields. No fit, no extra equilibrium state."""

import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, DATA, TAGS, C, common, dg, get, load, inf, np, ref, sq, dot, residuals as dy
from tabulate import write


def mode(tag):
    # Evaluate the B3a square law directly from the continuous sinusoid at cell centres.
    a, b = ref.AL, ref.BE
    h = dg.H
    A, B = a * h / 2, b * h / 2
    s, t = math.sin(A), math.sin(B)
    c, d = math.cos(A), math.cos(B)
    W, Hb, D, S = [C[k] for k in ("W", "B", "D", "S")]
    x = (dg.IX + 0.5) * h * a
    y = (dg.JY + 0.5) * h * b
    F = np.c_[np.cos(x) * np.sin(y), np.sin(x) * np.cos(y)]
    p = F * np.array([(2 * W * s / h - Hb * a * c) * d, (2 * W * t / h - Hb * b * d) * c])
    r = F[:, ::-1] * np.array([Hb * a * s * t, Hb * b * s * t])
    target = F * np.array([a, b]) * ref.Q0 / ref.S2 * (s / A) * (t / B)
    hd, hn = 4.05 * D / h**2 * (2 * (1 - ref.NU) + (1 + ref.NU) * np.array([0.5, 1.5]))
    fd, fn = hd / (hd + S / 4), hn / (hn + S / 4)
    iso, cross = (fd + fn) / 2, (fd - fn) / 2
    z = common.read(H / "imposed01" / tag / "fields.npz")
    sign = z["sigma"][:, None]
    same = S * (iso * p + fd * r[:, ::-1] / 3) - target
    oriented = S * sign * (cross * p[:, ::-1] + fd * r / 3)
    err = same + oriented
    w = z["area"]
    E = z["cell_total2"].sum()
    gap = np.sqrt((w @ sq(err - z["cell_error"])) / dg.EXACT2)
    assert gap < 1e-9 and inf(p - z["p"]) < 1e-16 and inf(r - z["r"]) < 1e-16
    return dict(
        tag=tag,
        fd=fd,
        fn=fn,
        p_inf=inf(p - z["p"]),
        r_inf=inf(r - z["r"]),
        mean_error_gap=gap,
        reference_mean_inf=inf(target - z["Qref_mean"]),
        phase_inner=h * h * np.sum(sign[:, 0] * F[:, 0] * F[:, 1]),
        invariant_share=(w @ sq(same)) / E,
        oriented_share=(w @ sq(oriented)) / E,
        cross_share=2 * (w @ dot(same, oriented)) / E,
        mean_share=z["cell_mean2"].sum() / E,
        between_share=z["cell_between2"].sum() / E,
        within_share=z["cell_within2"].sum() / E,
        orientation_rms=np.sqrt(w @ sq(oriented) / 0.8),
    )


def identity(tag, p, K):
    # Exact dyadic scalar products for the difference between the two recorded vectors.
    t = common.read(DATA / tag / "primary.npz")
    m = common.read(H / "preflight01/models" / tag / "prescription.npz")
    y, x = t["u"], p["u"]
    v = [dy.integer(a) - dy.integer(b) for a, b in zip(y, x)]
    f = [dy.ONE * dy.integer(z) for z in p["f"]]
    am, bm = [dy.exact_csr(K, q) for q in (x, y)]
    fixed = set(p["fixed"].tolist())
    extra = set(m["extra"].tolist())
    all_rows = set(range(len(x)))
    free = set(t["free"].tolist())
    assert fixed | extra | free == all_rows and all(v[i] == 0 for i in fixed)
    lhs = sum(q * (b - a) for q, a, b in zip(v, am, bm))
    trace = sum(v[i] * (bm[i] - f[i]) for i in extra)
    free_work = sum(v[i] * (bm[i] - f[i]) for i in free)
    old_work = sum(v[i] * (am[i] - f[i]) for i in free | extra)
    assert lhs == trace + free_work - old_work
    scale = dy.ONE**3
    channels = load(H / "results" / tag / "channels.json")
    r = next(k for k in channels["rows"] if k["pair"] == "MIXTE_TRACE" and k["zone"] == "plate")
    a, b = r["direct_L2"], r["free_response_L2"]
    return dict(
        tag=tag,
        delta_energy_form=lhs / scale,
        edge_work=trace / scale,
        new_free_work=free_work / scale,
        old_free_work=old_work / scale,
        integer_defect=0,
        csr_difference_relative=channels["identity"]["relative_gap"],
        direct_N=a,
        response_N=b,
        total_N=math.sqrt(r["Q2"]),
        cosine=r["coupling_twice"] / (2 * a * b),
        net_over_sum=math.sqrt(r["Q2"]) / (a + b),
    )


if __name__ == "__main__":
    common.no_product()
    modes = []
    works = []
    for tag in TAGS:
        p, K, _, _ = get(tag)
        modes.append(mode(tag))
        works.append(identity(tag, p, K))
        print(tag, modes[-1]["mean_error_gap"], works[-1]["cosine"], flush=True)
    write(H / "tables/MODE_IDENTITY.csv", modes)
    write(H / "tables/INCREMENT_WORK.csv", works)
