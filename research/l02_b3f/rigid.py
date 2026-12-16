"""Six physical infinitesimal rigid modes per archived triangle. No wheel import."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import CASES, H, IN, TH, E, T, R7, entry, read, inf, make, csvout, identity, OUT, save, sha
from basis import guard


def test():
    entry()
    guard()
    rows = []
    for c in CASES:
        h = c["h"]
        z = read(IN / (c["name"] + ".npz"))
        for j in range(2):
            xyz = z["xyz"][j]
            n = read(H / "native" / (c["name"] + f"-{j}.npz"))
            rel = xyz - np.r_[c["centre"], 0.0]
            op = make(xyz, R7[:, :2])
            for i, label in enumerate(("UX", "UY", "UZ", "RX", "RY", "RZ")):
                x = np.eye(6)[i] * TH
                u = np.column_stack([h * x[:3] + np.cross(x[3:], rel), np.tile(x[3:], (3, 1))]).ravel()
                y = n["P"] @ (n["T"][:18, :18] @ u)
                strains = n["strains"] @ y
                a = z["K"][j] @ u
                energy = u @ a / 2
                force = inf(a.reshape(3, 6)[:, :3])
                torque = inf(a.reshape(3, 6)[:, 3:])
                station = inf(n["expanded"].sum(0)[18:] @ y)
                raw = inf(op["raw"] @ n["T"].T @ y)
                vals = dict(
                    membrane=inf(strains[:, :3]),
                    curvature=inf(strains[:, 3:6]),
                    gamma=inf(strains[:, 6:8]),
                    drilling=inf(strains[:, 8:]),
                    raw=raw,
                )
                scale = E * T * h * TH
                peak = max(
                    vals["membrane"] / TH,
                    vals["curvature"] * h / TH,
                    vals["gamma"] / TH,
                    raw / TH,
                    vals["drilling"] / TH,
                    force / scale,
                    torque / (h * scale),
                    station / (h * scale),
                    abs(energy) / (scale * TH * h),
                )
                rows.append(
                    dict(
                        **identity(c),
                        tri=j,
                        mode=label,
                        force_N=force,
                        couple_Nm=torque,
                        internal_Nm=station,
                        energy_J=energy,
                        **vals,
                        max_scaled=peak,
                        PASS=peak <= 1e-8,
                    )
                )
    csvout("RIGID.csv", rows)
    assert len(rows) == 96 and all(r["PASS"] for r in rows)
    print(
        "Rigid maxima",
        {
            k: max(abs(r[k]) for r in rows)
            for k in ("force_N", "couple_Nm", "energy_J", "gamma", "curvature", "drilling", "max_scaled")
        },
    )
    save(
        H / "operator-seal.json",
        {
            p.relative_to(H).as_posix(): sha(p)
            for p in [*(H / "native").glob("*.npz"), OUT / "ELEMENT_OPERATOR_CHECKS.csv", OUT / "RIGID.csv"]
        },
    )


if __name__ == "__main__":
    test()
