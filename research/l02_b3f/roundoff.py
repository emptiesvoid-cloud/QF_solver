"""Local arithmetic audit only. Track every term in the quadratic-form error with decimal arithmetic."""

from decimal import Decimal as DD, localcontext
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import H, IN, CASES, S, R7, csvout, entry, read, identity
from basis import guard


def dec(v):
    return DD.from_float(float(v))


def hp(x):
    return np.vectorize(dec, otypes=[object])(x)


def inverse(J):
    a, b = J[0]
    c, d = J[1]
    return np.array([[d, -b], [-c, a]], dtype=object) / (a * d - b * c)


def exact(xyz, u):
    # Continuum constants and binary64 nodal positions taken exactly. No captured matrix.
    x = hp(xyz[:, :2])
    J = x[1:] - x[0]
    inv = inverse(J)
    area = (J[0, 0] * J[1, 1] - J[1, 0] * J[0, 1]) / 2
    T = DD(1) / 500
    E = DD(70) * 10**9
    nu = DD(3) / 10
    stiff = E * T**3 / (12 * (1 - nu**2))
    shear = 5 * E * T / (12 * (1 + nu))
    R = DD(81) / 20 * (inv @ np.array([[2, 1], [1, 2]], dtype=object) @ inv.T)
    unit = np.eye(2, dtype=int).astype(object)
    H0 = stiff / 2 * ((1 - nu) * (R[0, 0] + R[1, 1]) * unit + (1 + nu) * R)
    q = hp(u.reshape(3, 6))
    v = np.column_stack([q[:, 4], -q[:, 3]])
    m = q[1:, 2] - q[0, 2] + np.sum(J * (v[1:] + v[0]), axis=1) / 2
    curl = J[0] @ (v[2] - v[0]) - J[1] @ (v[1] - v[0])
    g = inv @ (m + np.array([curl, -curl]) / 6)
    mean = H0 @ inverse(H0 + shear / 4 * unit) @ g
    variance = (3 * curl / 10000) ** 2 * np.trace(R) / 36 / (DD(81) / 20)
    return area * shear / 2 * (mean @ mean + variance)


def probe(c, j, key, z, n):
    u = z[key][j].ravel()
    true = exact(z["xyz"][j], u)
    loc = n["T"][:18, :18] @ u
    P = n["P"]
    ext = P @ loc
    B = n["strains"][:, 6:8]
    weights = R7[:, 2] / 2 * np.linalg.det(n["xy"][1:] - n["xy"][0])
    K = n["parts"][2]
    A = n["expanded"][2]
    old = z["parts"][2, j]
    sample = B @ ext
    s = dec(S)
    uf = hp(u)
    local_hp = hp(loc)
    p = hp(P)
    y = p @ local_hp
    k = hp(K)
    a = hp(A)
    b = hp(B)
    w = hp(weights)

    def energy(x, m):
        return x @ m @ x / 2

    val_cond = energy(local_hp, k)
    val_ext = energy(y, a)
    val_field = s / 2 * (w @ np.sum((b @ y) ** 2, axis=1))
    val_old = energy(uf, hp(old))
    direct = S / 2 * (weights @ np.sum(sample**2, axis=1))
    c64 = dec(energy(loc, K))
    a64 = dec(energy(ext, A))
    old64 = dec(energy(u, old))
    absolute = np.abs(local_hp) @ np.abs(k) @ np.abs(local_hp) / 2
    tr = hp(n["T"][:18, :18]) @ uf
    before_rotation = s / 2 * (w @ np.sum((b @ (p @ tr)) ** 2, axis=1))
    y64 = hp(ext)
    total64 = energy(loc, n["parts"].sum(0))
    totalhp = energy(local_hp, hp(n["parts"].sum(0)))
    # Exact signed telescope against the 70-digit Cartesian circulation calculation.
    steps = dict(
        contraction=c64 - val_cond,
        projection=val_cond - val_ext,
        expanded_build=val_ext - val_field,
        rotation_round=val_field - before_rotation,
        stored_operator=before_rotation - true,
    )
    remainder = c64 - true - sum(steps.values())
    parts = dict(
        condensed64=c64,
        condensed_hp=val_cond,
        expanded64=a64,
        expanded_hp=val_ext,
        direct64=dec(direct),
        direct_hp=val_field,
        archived_B3e64=old64,
        archived_B3e_hp=val_old,
    )
    more = dict(
        extended_contraction=a64 - energy(y64, a),
        extended_vector=energy(y64, a) - val_ext,
        direct_contraction=dec(direct) - val_field,
        archived_contraction=old64 - val_old,
        archived_build=val_old - true,
    )
    r = dict(
        **identity(c),
        tri=j,
        state=key,
        reference_J=float(true),
        abs_cancel_ratio=float(absolute / val_cond),
        total64_J=total64,
        total_contraction_rel=float((dec(total64) - totalhp) / totalhp),
        shear_fraction=float(true / totalhp),
        closure=float(remainder / true),
    )
    for k0, e in parts.items():
        r[k0 + "_J"] = float(e)
        r[k0 + "_rel"] = float(e / true - 1)
    for k0, e in (steps | more).items():
        r[k0 + "_gap_J"] = float(e)
        r[k0 + "_rel"] = float(e / true)
    return r


def main():
    entry()
    guard()
    rows = []
    with localcontext() as ctx:
        ctx.prec = 70
        assert DD(1) + DD("1e-60") > DD(1) and 1.0 + 1e-60 == 1.0
        for c in CASES:
            if c["name"] not in ("AC80-inner", "DAM80-south"):
                continue
            z = read(IN / (c["name"] + ".npz"))
            for j in (0, 1):
                n = read(H / "native" / (c["name"] + f"-{j}.npz"))
                for key in ("ui", "um", "ut"):
                    rows.append(probe(c, j, key, z, n))
    csvout("SHEAR_ENERGY_ROUNDOFF.csv", rows)
    assert len(rows) == 12 and max(abs(r["closure"]) for r in rows) < 1e-40
    print({k: max(abs(r[k]) for r in rows) for k in rows[0] if k.endswith("_rel") or k == "abs_cancel_ratio"})


if __name__ == "__main__":
    main()
