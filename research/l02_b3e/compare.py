"""Matched physical points, unmodified Q12 and the B3c pairwise decomposition."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import (
    C,
    Fields,
    Recovery,
    T,
    cases,
    dg,
    dot,
    inf,
    norm,
    np,
    post,
    ref,
    regions,
    residuals,
    rotations,
    save,
    sq,
    zones,
)


def measure(tag, p, u, out, src=None):
    out.mkdir(exist_ok=False, parents=True)
    x, c, v = p["xyz"], p["conn"], u[p["dofs"]]
    diag, F, _ = dg.decomposition(x, c, v, tag[:-2], tag, out)
    assert diag["closure_ok"] and diag["operator_identity"] < 1e-9
    D = regions.calculate(tag, F, out)
    rot = rotations.evaluate(tag, out, F)
    rec = Recovery(x, c, v, T)
    values = {}
    pots = {}
    for rule in ("operator", 8, 12):
        values[str(rule)], pots[str(rule)] = post.integrate(rec, cases(tag), rule)
    q12 = values["12"]
    agreement = post.check_quadrature(values["8"], q12, C, True)
    check = dict(
        edge_Q_gap=abs(q12["relative"]["Q"] - diag["Q"]),
        internal_gap=norm(rec.internals - np.c_[-F.internal[:, 1], F.internal[:, 0]]) / norm(rec.internals),
        Q8_Q12=agreement["maximum"],
        station=rot["station"],
        region=D["max_gap"],
    )
    assert max(check.values()) < 1.0e-9, check
    arrays = {}
    if src is not None:
        check["native"] = post.samples(rec, cases(tag), src, arrays)
        from matrix_points import operator_check

        check["operator"] = operator_check(x, c, v, F, src, out)
    pt = rec.evaluate(1 / 3, 1 / 3)
    np.savez_compressed(
        out / "triangle.npz",
        u=u,
        xyz=pt["xy"],
        corner=v[c],
        internal=rec.internals,
        kappa=pt["kappa"],
        gamma=pt["gamma"],
        M=pt["M"],
        Q=pt["Q"],
        w=pt["w"],
        rot=pt["rot"],
        energies=pots["12"],
        operator=pots["operator"],
        stationarity=rec.stationarity,
    )
    center = rec.center((0.5, 0.4))[0]["value"]
    applied = p["f"] @ u
    errors = dict(**q12["relative"], center=abs(center / C["W"] - 1), work=abs(applied / C["work"] - 1))
    result = dict(
        tag=tag,
        diag=diag,
        tests=check,
        integrations=values,
        agreement=agreement,
        center=center,
        applied=applied,
        errors=errors,
        widths=D["widths"],
    )
    save(out / "measurement.json", result)
    return F, result


def field(p, z):
    return Fields(p["xyz"][p["conn"], :2], z[p["dofs"]][p["conn"]], T)


def compare(tag, p, u, v, name, dest):
    old, new, delta = [field(p, t) for t in (u, v, v - u)]
    cells = np.zeros((len(p["conn"]), 7))
    for r, s, w in zip(*dg.rule(True)):
        pos = np.array([1 - r - s, r, s]) @ old.x
        Q = ref.wave(pos, T)["Q"]
        a, b, d = [f.shear(r, s)[0] for f in (old, new, delta)]
        e = a - Q
        g = b - a
        cells += (
            w
            * old.area[:, None]
            * np.column_stack((sq(e), sq(g), 2 * dot(e, g), sq(b - Q), sq(Q), sq(g - d), sq(b - Q - e - g)))
        )
    np.savez_compressed(
        dest / (name + ".npz"),
        quadratic=cells,
        du=v - u,
        delta_internal=delta.internal,
        delta_meanQ=delta.mean,
        delta_bubble=delta.delta,
    )
    rows = []
    for key, m in zones().items():
        t = m.repeat(2)
        A, B, X, E, R, L, V = [math.fsum(val) for val in cells[t].T]
        closure = abs(math.fsum([A, B, X, -E])) / E
        assert closure < 1e-10 and np.sqrt(L / R) < 1e-9 and np.sqrt(V / R) < 1e-12
        rows.append(
            dict(
                tag=tag,
                pair=name,
                zone=key,
                area=old.area[t].sum(),
                reference2=R,
                start2=A,
                increment2=B,
                twice_inner=X,
                final2=E,
                initial=np.sqrt(A / R),
                increment=np.sqrt(B / R),
                final=np.sqrt(E / R),
                cosine=X / (2 * np.sqrt(A * B)),
                gain_norm=1 - np.sqrt(E / A),
                gain_squared=1 - E / A,
                closure=closure,
                linear=np.sqrt(L / R),
                vector=np.sqrt(V / R),
                increment_rms=np.sqrt(B / old.area[t].sum()),
                delta_rotation_rms=np.sqrt(sq(delta.v[t]).mean()),
                delta_internal_rms=np.sqrt(sq(delta.internal[t]).mean()),
                delta_bubble_rms=np.sqrt(sq(delta.delta[t]).mean()),
            )
        )
    save(dest / (name + ".json"), rows)
    return rows


def actions(tag, p, K, u, free, R):
    f = p["f"]
    ku = K @ u
    raw = ku - f
    zero = np.ones_like(u, dtype=bool)
    zero[free] = False
    react = np.where(zero, raw, 0)
    den = max(inf(ku[free]), inf(f[free]))
    W = ref.wrench(p["xyz"], react[p["dofs"]])
    B = ref.wrench(p["xyz"], f[p["dofs"]])
    work = u @ f
    reactions = u @ react
    quad = u @ ku
    total = work + reactions
    exact = residuals.real([a - residuals.integer(b) * residuals.ONE for a, b in zip(residuals.exact_csr(K, u), f)])
    metrics = dict(
        residual=inf(raw[free]) / den,
        dyadic=inf(exact[free]) / den,
        numerator=inf(raw[free]),
        denominator=den,
        force=inf((W + B)[:3]) / abs(ref.FZ),
        moment=inf((W + B)[3:]) / abs(ref.FZ),
        identity=abs(quad - total) / max(abs(total), abs(quad)),
        reaction_work=reactions,
        total=total,
        applied=work,
        total_error=abs(total / C["work"] - 1),
        applied_error=abs(work / C["work"] - 1),
        quad=quad,
        U=0.5 * quad,
        reactions=W,
        applied_wrench=B,
        physical_action_gap=inf(react - R),
    )
    return metrics, dict(internal=ku, residual=raw, reaction=react, dyadic=exact, exact_action=R)
