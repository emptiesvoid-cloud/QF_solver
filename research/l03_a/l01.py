"""Offline. Exact represented-input equilibrium and arithmetic split, no integration solve."""

import sys, math
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, I, C, check, sha, load, save, table

check()
getcontext().prec = 85
registry = load(I / "l01-index.json")["records"]
seen, stats, comparisons = {}, [], []
for reg in registry:
    key = reg["data"]
    file = I / ("l01-" + key + ".json")
    assert sha(file) == key
    data = load(file)
    k = next(v["value"] for v in data["stiffness_column"] if v["global_row"] == 3)
    m, ke, dt, beta, gamma = [data[x] for x in ("m", "ke", "dt", "beta", "gamma")]
    assert ke == k + (1 / (beta * dt**2)) * m and (beta, gamma) == (0.25, 0.5)
    vec = data["vectors"]
    assert vec["final_external_load"] == vec["reference_loads"] == vec["final_damping_force"] == {}
    h = data["history"]
    if key not in seen:
        hist = []
        for n, t, u, v, a, abs_r, energy in h:
            assert t == n * dt
            ma = m * a
            ku = k * u
            r = ma + 0.0 + ku - 0.0
            assert abs(r) == abs_r
            exact = F(m) * F(a) + F(k) * F(u)
            dec = D(m) * D(a) + D(k) * D(u)
            assert abs(F(dec) - exact) < F(1, 10**76)
            comp = math.fsum([ma, ku, math.fma(m, a, -ma), math.fma(k, u, -ku)])
            assert comp == float(exact)
            ns = dict(
                n=n,
                t_s=t,
                u_m=u,
                v_m_s=v,
                a_m_s2=a,
                energy_J=energy,
                Ma_N=ma,
                Cv_N=0,
                Ku_N=ku,
                f_N=0,
                r64_N=r,
                fsum_N=math.fsum([ma, ku]),
                compensated_N=comp,
                decimal85_N=str(dec),
                rational_N=str(exact),
                exact_N=float(exact),
                evaluation_N=float(F(r) - exact),
                guard=abs(r) / max(abs(ma), abs(ku)),
                backward=float(abs(exact) / (abs(F(m) * F(a)) + abs(F(k) * F(u)))),
            )
            if n > 1:
                up, vp, ap = h[n - 2][2:5]
                rhs = m * (up / (beta * dt**2) + vp / (beta * dt) + (1 / (2 * beta) - 1) * ap)
                ar = (u - up) / (beta * dt**2) - vp / (beta * dt) - (1 / (2 * beta) - 1) * ap
                vr = vp + dt * ((1 - gamma) * ap + gamma * a)
                assert a == ar and v == vr
                U, V, A, T, X, Y, Z, Q, M, K, L, B = map(F, (u, v, a, dt, up, vp, ap, k, m, ke, rhs, beta))
                ah = (U - X) / (B * T * T) - Y / (B * T) - Z
                e = K * U - L
                ecoef = (Q + M / (B * T * T) - K) * U
                erhs = L - M * (X / (B * T * T) + Y / (B * T) + Z)
                erec = M * (A - ah)
                assert e + ecoef + erhs + erec == exact
                ns.update(
                    rhs64_N=rhs,
                    effective64_N=ke * u - rhs,
                    effective_exact_N=float(e),
                    effective_backward=float(abs(e) / (abs(K * U) + abs(L))),
                    matrix_round_N=float(ecoef),
                    rhs_round_N=float(erhs),
                    a_recovery_N=float(erec),
                    du_m=float(U - X - T * Y - T * T * (Z + A) / 4),
                    dv_m_s=float(V - Y - T * (Z + A) / 2),
                    da_m_s2=float(A - ah),
                    da64=a - ar,
                    dv64=v - vr,
                )
            hist.append(ns)
        seen[key] = hist
    hist = seen[key]
    last = hist[-1]
    assert reg["checkpoint_state"] == h[reg["checkpoint"]["completed_step"] - 1][2:5]
    assert reg["first"] + reg["count"] == 1001
    assert (
        last["r64_N"]
        == vec["dynamic_residual"]["3"]
        == data["check"]["value"]
        == data["equilibrium"]["free_relative_residual"]
    )
    assert data["check"]["status"] == "WARNING"
    for field, col in zip(
        ("displacement", "velocity", "acceleration", "inertial_force", "internal_force"),
        ("u_m", "v_m_s", "a_m_s2", "Ma_N", "Ku_N"),
    ):
        assert vec["final_" + field]["3"] == last[col]
    for j in range(12):
        if j == 3:
            continue
        support = vec["reactions"].get(str(j), 0.0)
        col = next((v["value"] for v in data["stiffness_column"] if v["global_row"] == j), 0.0)
        assert (
            support
            == vec["dynamic_residual"].get(str(j), 0.0)
            == col * last["u_m"] + (65 * last["a_m_s2"] if j in (0, 6, 9) else 0)
        )
    segment = hist[reg["first"] - 1 :]
    comparisons.append(
        dict(
            cell=reg["cell"],
            wheel=reg["wheel"],
            route=reg["route"],
            start=reg["first"],
            count=reg["count"],
            raw_sha256=reg["raw"],
            pack=key,
            checkpoint=reg["checkpoint_sha256"],
            restart_suffix_max_state_delta=0,
            native_effective_max_relative=data["eff_max"],
            **last,
            limit=1e-8,
            retained="WARNING",
        )
    )
    for col in (
        "r64_N",
        "exact_N",
        "evaluation_N",
        "guard",
        "backward",
        "effective64_N",
        "effective_exact_N",
        "du_m",
        "dv_m_s",
        "da_m_s2",
    ):
        series = [r for r in segment if col in r]
        point = max(series, key=lambda r: abs(r[col]))
        stats.append(
            dict(
                cell=reg["cell"],
                wheel=reg["wheel"],
                route=reg["route"],
                quantity=col,
                count=len(series),
                max_abs=abs(point[col]),
                step=point["n"],
                signed=point[col],
                rms=math.sqrt(math.fsum(r[col] ** 2 for r in series) / len(series)),
                over_1e_8_N=sum(abs(r[col]) > 1e-8 for r in series) if col in ("r64_N", "exact_N") else "",
            )
        )
assert len(comparisons) == 32 and all(hist == next(iter(seen.values())) for hist in seen.values())
table(C / "L01_RESIDUAL_COMPARISON.csv", comparisons)
table(C / "L01_HISTORY.csv", hist)
table(C / "L01_STATISTICS.csv", stats)
print(last)
print([(r["quantity"], r["max_abs"], r["step"], r["over_1e_8_N"]) for r in stats[:10]])
