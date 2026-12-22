"""Virtual work of the coupled modes and checks on the returned two words."""

from decimal import Decimal as D
from fractions import Fraction

import numpy as np

from . import pair
from .assembly import System, TIP, exact


def _balances(u, f, p, fi, fixed):
    """Work, free residual, force and moment about the origin. J7 uses half-energies."""
    n = len(p)
    r = fi - f
    block = np.zeros_like(f)
    block[fixed] = r[fixed]
    a = (block + f).reshape(n, 3)
    free = np.setdiff1d(np.arange(len(f)), fixed)
    work = u @ f
    W = u @ fi

    def norm(v):
        return sum(x * x for x in v).sqrt()

    force = np.sum(a, axis=0)
    moment = np.array(
        [
            sum(p[i, (j + 1) % 3] * a[i, (j + 2) % 3] - p[i, (j + 2) % 3] * a[i, (j + 1) % 3] for i in range(n))
            for j in range(3)
        ]
    )
    vals = [abs(W - work) / 2, norm(r[free]), norm(force), norm(moment)]
    den = [
        max(D(1), abs(work) / 2),
        max(D(1), norm(f)),
        max(D(1), norm(f)),
        max(D(1), 20 * norm(f)),
    ]
    ratios = [v / d for v, d in zip(vals, den)]
    return dict(
        W_J=W,
        external_J=work,
        absolute=vals,
        denominators=den,
        ratios=ratios,
        passed=sum(t <= D("1e-10") for t in ratios),
        reactions_N=block[fixed].reshape(-1, 3).tolist(),
        force_gap_N=force.tolist(),
        moment_gap_Nm=moment.tolist(),
    )


def evaluate(system: System, hi: np.ndarray, lo: np.ndarray):
    """Reconstruct each pair, including the force conjugate to the common curvature."""
    u = exact(hi) + exact(lo)
    action = pair.zeros(len(u))
    recovery = []
    for ix, frame, op, block in system.pairs:
        local = u[ix]
        terms = [pair.recover(e, frame["material"], local) for e in op["bricks"]]
        conjugate = np.array([t["conjugate_link"] for t in terms])
        r = [v for t in terms for v in t["stationarity"]]
        r.append(conjugate @ op["d"])
        # The free difference is stationary. Differentiate the common part
        # of the constraint even when its conjugate force is nonzero.
        link = sum(e["T"] * c for e, c in zip(op["old"]["bricks"], conjugate, strict=True))
        restored = sum(t["force"] - t["linked_force"] for t in terms) + link
        action[ix] += restored
        kappa = frame["kappa"] @ local
        curvatures = [
            8 * t["alpha"][0] * el["directions"][0, 2] / h**2
            for t, el, h in zip(terms, op["bricks"], frame["h"], strict=True)
        ]
        error = sum(w * (q - kappa) for w, q in zip(op["weights"], curvatures, strict=True)) / sum(op["weights"])
        work = D(0)
        for t, el in zip(terms, op["bricks"], strict=True):
            material = frame["material"]
            work += material["bulk"] * el["vol"] * (el["div"] @ local) ** 2
            work += sum(q["w"] * (e @ material["dev"] @ e) for q, e in zip(el["points"], t["strain"], strict=True))
        recovery.append(
            {
                "amplitudes_m": [list(t["alpha"]) for t in terms],
                "stationarity_N": pair.norm(r),
                "link_error_inv_m": abs(error),
                "action_gap_N": pair.norm(restored - block @ local),
                "work_gap_J": abs(work - restored @ local),
                "work_J": work,
            }
        )
    direct = system.stiffness @ u
    xyz, force = exact(system.coordinates), exact(system.force)
    checks = _balances(u, force, xyz, action, system.fixed)
    condensed = _balances(u, force, xyz, direct, system.fixed)
    extrema = {
        key: max(row[key] for row in recovery)
        for key in ("stationarity_N", "link_error_inv_m", "action_gap_N", "work_gap_J")
    }
    extrema["assembled_gap_N"] = pair.norm(action - direct)
    extrema["total_gap_J"] = abs(sum(p["work_J"] for p in recovery) - checks["W_J"])
    valid = all(v <= (D("1e-35") if key == "link_error_inv_m" else D("1e-38")) for key, v in extrema.items())
    tip = sum((Fraction(float(hi[i])) + Fraction(float(lo[i])) for i in TIP), Fraction(0)) / 9
    return {
        "signed_weighted_tip_m": float(tip),
        "signed_weighted_tip_fraction_m": str(tip),
        "tip_uz_zero_based": list(TIP),
        "weight_per_site": "1/9",
        "recovered": checks,
        "condensed": condensed,
        "recovery_maxima": extrema,
        "recovery_pass": valid,
        "pairs": recovery,
    }
