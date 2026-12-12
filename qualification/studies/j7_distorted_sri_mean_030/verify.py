"""Replay the J7-DX mean-divergence witness on a saved displacement, without solving.

Only the Python standard library is needed. The 3D action is integrated again
at 70 decimal digits on the actual binary64 coordinates and material. This
script never imports the product and never uses the captured element blocks.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIGNS = ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outward(value, places=12):
    v = F(value) * 10**places

    def fmt(z):
        a, b = divmod(abs(z), 10**places)
        return ("-" if z < 0 else "") + f"{a}.{b:0{places}d}"

    return [fmt(v // 1), fmt(-((-v) // 1))]


def classify(witness, signed):
    ref = witness["reference"]
    lo, hi = F(ref["lower_m"]), F(ref["upper_m"])
    eps = F(1, 50)
    require(0 < lo <= hi and F(witness["precision"]["relative_tolerance"]) == eps, "bounds")
    necessity = [lo * (1 - eps), hi * (1 + eps)]
    sufficient = [hi * (1 - eps), lo * (1 + eps)]
    for key, values in (("compatible", necessity), ("certified", sufficient)):
        require(list(map(str, values)) == witness["precision"][key + "_closed_interval_m"], key)
    # Continuous displacement is negative. A positive measured value fails the sign check.
    d = -signed
    ends = [abs(d - v) / v for v in (lo, hi)]
    best = F(0) if lo <= d <= hi else min(ends)
    worst = max(ends)
    status = "CERTIFIED" if worst <= eps else "EXCLUDED" if best > eps else "INDETERMINATE"
    require((status == "CERTIFIED") == (sufficient[0] <= d <= sufficient[1]), "sufficient band")
    require((status != "EXCLUDED") == (necessity[0] <= d <= necessity[1]), "necessary band")
    return dict(
        status=status,
        signed_exact_m=str(signed),
        signed_m=outward(signed),
        distance_m=outward(max(F(0), lo - d, d - hi)),
        error_pct=[outward(best * 100)[0], outward(worst * 100)[1]],
        minimum_exact=str(best),
        maximum_exact=str(worst),
        necessary_m=[outward(v) for v in necessity],
        guaranteed_m=[outward(v) for v in sufficient],
    )


def check_input(witness, mesh):
    require(
        witness["formulation"] == "mean"
        and witness["mesh"] == [4, 2, 2]
        and witness["api"] == "qf_solver.experimental.j7_distorted.solve_distorted_j7",
        "route",
    )
    require(mesh["materials"] == {"solid": {"type": "isotropic_3d", "E": 1000000, "nu": 0.495}}, "material")
    require(
        mesh["analysis"] == {"type": "linear_static", "method": "direct"}
        and mesh["units"] == {"system": "SI"}
        and mesh["schema_version"] == 1,
        "analysis",
    )
    require(
        set(mesh) == {"schema_version", "units", "analysis", "materials", "nodes", "elements", "fixed_dofs", "loads"},
        "unexpected model field",
    )
    nominal = [
        (F(5 * i), F(j, 2), F(h, 50) + F(3, 10000) * 5 * i * (F(j, 2) - F(1, 2)))
        for h, j, i in itertools.product(range(3), range(3), range(5))
    ]
    x = [list(map(F, row)) for row in mesh["nodes"]]
    require(len(x) == 45 and all(len(row) == 3 for row in x), "coordinates")
    err = max(abs(a - b) for p, q in zip(x, nominal) for a, b in zip(p, q))
    require(err <= F(1, 10**16) and all(tuple(p[:2]) == q[:2] for p, q in zip(x, nominal)), "chart")
    expected = [
        dict(type="HEX8", material="solid", nodes=[15 * h + 5 * j + i + d for d in (0, 1, 6, 5, 15, 16, 21, 20)])
        for h, j, i in itertools.product(range(2), range(2), range(4))
    ]
    require(mesh["elements"] == expected, "ordered cells")
    # x and y are affine and aligned. The remaining thickness derivative is
    # bilinear in the reference face, hence a convex combination of four corner values.
    dets = [F(5, 16) * (x[c["nodes"][m + 4]][2] - x[c["nodes"][m]][2]) for c in expected for m in range(4)]
    require(min(dets) > 0 and max(abs(v * 160 - 1) for v in dets) <= F(1, 10**12), "Jacobian enclosure")
    require(mesh["fixed_dofs"] == [dict(node=n, dofs=["UX", "UY", "UZ"]) for n in range(0, 45, 5)], "clamp")

    # Local coordinate r in [0,1] on each half. The weighted 1D density is
    # 1-r on the first half, r on the second, including the change of variable.
    def integral(p, q):
        return sum(F(a * b, i + j + 1) for i, a in enumerate(p) for j, b in enumerate(q))

    hats = ((1, -1), (0, 1))
    line = [F(0)] * 3
    for j in (0, 1):
        for k in (0, 1):
            line[j + k] += integral(hats[j], hats[k])
    require(line == [F(1, 3)] * 3, "one-dimensional weights")
    wt = {15 * k + 5 * j + 4: line[k] * line[j] for k, j in itertools.product(range(3), repeat=2)}
    require(
        witness["weights"] == [dict(node=n, zero_based_uz=3 * n + 2, weight=str(w)) for n, w in wt.items()],
        "weights / DOFs",
    )
    require(mesh["loads"] == [dict(node=i, dof="UZ", value=-float(w)) for i, w in wt.items()], "consistent load")
    moment = [-sum(x[i][1] * w for i, w in wt.items()), sum(x[i][0] * w for i, w in wt.items()), F(0)]
    require(sum(wt.values()) == 1 and moment == [F(-1, 2), 20, 0], "resultant and moment")
    return dict(
        max_chart_rounding_m=str(err),
        detJ_m3_exact_limits=[str(min(dets)), str(max(dets))],
        weights_1d=list(map(str, line)),
        resultant_N=[0, 0, -1],
        moment_Nm=list(map(str, moment)),
        represented_force_z_N=str(sum(F(p["value"]) for p in mesh["loads"])),
    )


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[i - 2] * b[i - 1] - a[i - 1] * b[i - 2] for i in range(3)]


def norm(v):
    return dot(v, v).sqrt()


def dec(q):
    return D(q.numerator) / D(q.denominator)


def gradients(coords):
    # Independent row-Jacobian inverse applied through its cofactors.
    g = D(1) / D(3).sqrt()
    for point in itertools.product((-g, g), repeat=3):
        dn = [
            [D(s[i]) / 8 * (1 + s[i - 1] * point[i - 1]) * (1 + s[i - 2] * point[i - 2]) for s in SIGNS]
            for i in range(3)
        ]
        jac = [[dot(row, col) for col in zip(*coords)] for row in dn]
        cof = [cross(jac[i - 2], jac[i - 1]) for i in range(3)]
        det = dot(jac[0], cof[0])
        require(det > 0, "invalid Jacobian")
        yield det, [[dot(h, b) / det for b in zip(*cof)] for h in zip(*dn)]


def internal(coords, u, nu):
    mu = D(500000) / (1 + nu)
    bulk = D(1000000) / (3 * (1 - 2 * nu))
    rows = []
    for det, grad in gradients(coords):
        du = [[dot(c, g) for g in zip(*grad)] for c in zip(*u)]
        tr = sum(du[i][i] for i in range(3))
        rows.append((det, grad, du, tr))
    vol = sum(r[0] for r in rows)
    mean = sum(r[0] * r[3] for r in rows) / vol
    channels = dict(volume=bulk * vol * mean**2, normal_dev=D(0), xy=D(0), xz=D(0), yz=D(0))
    mean_xz = sum(det * (du[0][2] + du[2][0]) for det, _, du, _ in rows) / vol
    fluct_xz = D(0)
    forces = [[D(0)] * 3 for _ in u]
    for det, grad, du, tr in rows:
        channels["normal_dev"] += det * 2 * mu * sum((du[i][i] - tr / 3) ** 2 for i in range(3))
        for name, i, j in (("xy", 0, 1), ("xz", 0, 2), ("yz", 1, 2)):
            channels[name] += det * mu * (du[i][j] + du[j][i]) ** 2
        fluct_xz += det * mu * (du[0][2] + du[2][0] - mean_xz) ** 2
        stress = [
            [mu * (du[i][j] + du[j][i]) + (bulk * mean - 2 * mu * tr / 3 if i == j else 0) for j in range(3)]
            for i in range(3)
        ]
        for a, row in enumerate(grad):
            for i in range(3):
                forces[a][i] += det * dot(stress[i], row)
    return forces, channels, fluct_xz


def evaluate(witness, mesh, state):
    transfer = check_input(witness, mesh)
    words = state["displacement_words_m"]
    require(len(words) == 135 and all(len(p) == 2 for p in words), "two displacement words")
    uf = [F(float.fromhex(h)) + F(float.fromhex(low)) for h, low in words]
    require(
        all(float.fromhex(h) == 0 and float.fromhex(low) == 0 for i, (h, low) in enumerate(words) if (i // 3) % 5 == 0),
        "two-word clamp",
    )
    require(sum(float.fromhex(low) != 0 for _, low in words) == 108, "low words")
    require(all(not uf[i] for i in range(135) if (i // 3) % 5 == 0), "prescribed DOF")
    signed = sum(F(p["weight"]) * uf[p["zero_based_uz"]] for p in witness["weights"])
    with localcontext() as ctx:
        ctx.prec = 70
        u = [dec(x) for x in uf]
        coords = [list(map(D.from_float, row)) for row in mesh["nodes"]]
        ku = [D(0)] * 135
        f = [D(0)] * 135
        for load in mesh["loads"]:
            f[3 * load["node"] + 2] = D.from_float(load["value"])
        channels = {}
        xz_fluct = D(0)
        for c in mesh["elements"]:
            ids = c["nodes"]
            forces, parts, fluct = internal(
                [coords[i] for i in ids], [u[3 * i : 3 * i + 3] for i in ids], D.from_float(0.495)
            )
            xz_fluct += fluct
            for key, value in parts.items():
                channels[key] = channels.get(key, D(0)) + value
            for n, row in zip(ids, forces):
                for i, comp in enumerate(row):
                    ku[3 * n + i] += comp
        fixed = [i for i in range(135) if i // 3 % 5 == 0]
        reaction = [ku[i] - f[i] if i in fixed else D(0) for i in range(135)]
        residual = [ku[i] - f[i] for i in range(135) if i not in fixed]
        net = [reaction[i] + f[i] for i in range(135)]
        resultant = [sum(net[i::3]) for i in range(3)]
        moment = [sum(v) for v in zip(*(cross(x, net[3 * i : 3 * i + 3]) for i, x in enumerate(coords)))]
        work, energy = dot(f, u), dot(ku, u)
        require(abs(sum(channels.values()) - energy) < D("1e-45"), "work-channel closure")
        require(0 <= xz_fluct <= channels["xz"], "shear split")
        numerator = [abs(energy - work) / 2, norm(residual), norm(resultant), norm(moment)]
        denominator = [max(D(1), abs(work) / 2), max(D(1), norm(f)), max(D(1), norm(f)), max(D(1), 20 * norm(f))]
        ratios = [a / b for a, b in zip(numerator, denominator)]
        reacted = [dec(F(float.fromhex(h)) + F(float.fromhex(low))) for h, low in state["reaction_words_N"]]
        require(
            len(reacted) == 27 and max(abs(reaction[i] - r) for i, r in zip(fixed, reacted)) < D("1e-17"),
            "reaction discrepancy",
        )
        require(abs(work - dec(F(state["work_exact_J"]))) < D("1e-17"), "work discrepancy")
        require(abs(energy - dec(F(state["twice_energy_exact_J"]))) < D("1e-17"), "energy discrepancy")
        require(max(ratios) <= D("1e-10") and numerator[1] <= D("1e-17"), "independent balance")
        return dict(
            work_channels_J={k: str(v) for k, v in channels.items()},
            xz_fluctuation_J=str(xz_fluct),
            analytical_check=analytical_exclusion(witness, signed),
            transfer=transfer,
            precision=classify(witness, signed),
            work_J=str(work),
            twice_energy_J=str(energy),
            independent_ratios=[str(z) for z in ratios],
            free_norm_N=str(numerator[1]),
            reaction_max_difference_N=str(max(abs(reaction[i] - r) for i, r in zip(fixed, reacted))),
        )


def analytical_exclusion(witness, signed):
    """Check exclusion without trusting the archived continuum endpoints.

    A unit curvature field on the actual continuous domain vanishes at x=0.
    Its only nonzero strain is eps_xx = z-H/2. All quantities are in SI.
    """
    height, warp, length = F(1, 25), F(3, 10000), F(20)
    nu = F(witness["material"]["nu"])
    require(nu == F(99, 200) and witness["material"]["E_Pa"] == 1000000, "nominal elasticity")
    c11 = 1000000 * (1 - nu) / ((1 + nu) * (1 - 2 * nu))
    second_moment = height * (length * height**2 / 12 + length**3 * warp**2 / 36)
    work = length**2 / 2
    twice_energy = c11 * second_moment
    lower = work**2 / twice_energy
    require(lower == F(34500, 3131) and 0 < -signed < F(49, 50) * lower, "kinematic countercheck")
    return dict(
        work_J=str(work),
        twice_energy_J=str(twice_energy),
        lower_m=str(lower),
        minimum_error_pct_floor=outward(100 * (1 + signed / lower))[0],
    )


def check_receipt(report, witness, state, result):
    """Validate reported arithmetic and the linkage to the actual wheel dispatch."""
    require(report["schema"] == "qf-j7-dx-traction-evidence-v1", "evidence schema")
    require(result["precision"] == report["precision"], "mismatched verdict or displacement")
    require(F(state["signed_tip_exact_m"]) == F(result["precision"]["signed_exact_m"]), "signed output")
    require(report["formulation"] == witness["formulation"] and report["api"] == witness["api"], "dispatch")
    require(report["product_commit"] == witness["product_commit"], "product commit")
    require(report["scope"] == "EXPERIMENTAL_STUDY_ONLY" and not report["registry_change"], "scope")
    require(report["archive"]["status"] == "ARCHIVE_VALID" and report["archive"]["attempts"] == 1, "capture")
    runtime = report["runtime"]
    require(runtime["fresh_reader"] and runtime["low_word_mutation_refused"], "reader")
    require(runtime["arm_calls"] == ["mean"] and runtime["solves"] == 1, "actual computation")
    gauss = runtime["reference_points"]
    require(
        len(gauss) == 8
        and all(len(p) == 3 and all(abs(3 * t * t - 1) < 1e-14 for t in p) for p in gauss)
        and len({tuple(t > 0 for t in p) for p in gauss}) == 8,
        "eight Gauss points",
    )
    c = witness["criteria"]
    hist = runtime["residual_history_N"]
    require(
        1 <= len(hist) <= c["maximum_corrections"] + 1
        and hist[-1] <= c["internal_residual_N"]
        and all(a > b >= 0 for a, b in zip(hist, hist[1:])),
        "refinement",
    )
    for alias in ("HEX R8", "HEXR8", "HEX8R", "HEX8-SRI", "HEX8_SRI"):
        probe = report["routing"][alias]
        require(not probe["api_accepted"] and probe["cli_exit"] != 0, "unexpected alias")
    for kind in ("HEX8", "HEX8_EAS_EXPERIMENTAL"):
        probe = report["routing"][kind]
        require(probe["api_accepted"] and not probe["qualified_scope"] and probe["cli_exit"] == 1, "JSON comparison")
    free = report["stability"]["free"]
    require(free["rank"] == c["free_rank"] and free["min_N_m"] > free["threshold"], "free system")
    cells = report["stability"]["cells"]
    require([row["element"] for row in cells] == list(range(16)), "element coverage")
    for row in cells:
        require(row["rank_K"] == row["rank_B"] == c["element_rank"] and row["weak_N_m"] > row["tol_K"], "element rank")
        require(
            len(row["relative_rigid_actions"]) == 6
            and max(row["relative_rigid_actions"]) <= c["max_rigid_relative_action"],
            "rigid modes",
        )
        require(
            row["factor_error"] <= c["max_relative_stiffness_factor_discrepancy"]
            and row["symmetry"] <= c["max_relative_block_symmetry_error"],
            "factorization",
        )
        require(
            all(abs(row[k] * 160 - 1) <= c["max_relative_jacobian_error"] for k in ("det_min_m3", "det_max_m3")),
            "sampled determinant",
        )
    names = (
        "energy_identity_relative",
        "dof_equilibrium_residual_relative",
        "force_resultant_closure_relative",
        "moment_balance_force_length_relative",
    )
    require(set(report["criteria"]) == set(names), "J7 controls")
    require(c["j7"] == 1e-10, "J7 threshold")
    for name, expected in zip(names, (1, 1, 1, 20 / 3)):
        item = report["criteria"][name]
        require(abs(item["denominator"] - expected) < 1e-14 and item["numerator"] >= 0, "J7 normalization")
        require(
            item["ratio"] == item["numerator"] / item["denominator"]
            and item["ratio"] <= c["j7"]
            and item["status"] == "PASS",
            "wheel J7 ratio",
        )


def check_endpoints(witness):
    """Exact boundary tests. These perform no assembly or solve."""
    a, b = map(F, witness["precision"]["certified_closed_interval_m"])
    x, y = map(F, witness["precision"]["compatible_closed_interval_m"])
    step = F(1, 10**18)
    expected = {
        x - step: "EXCLUDED",
        x: "INDETERMINATE",
        a - step: "INDETERMINATE",
        a: "CERTIFIED",
        b: "CERTIFIED",
        b + step: "INDETERMINATE",
        y: "INDETERMINATE",
        y + step: "EXCLUDED",
        -a: "EXCLUDED",
    }
    for value, decision in expected.items():
        require(classify(witness, -value)["status"] == decision, "boundary handling")


def main():
    report = read(HERE / "evidence.json")
    names = ("mesh.json", "witness.json", "state.json")
    require(set(report["files"]) == set(names), "input inventory")
    for name, digest in report["files"].items():
        require(sha(HERE / name) == digest, "input fingerprint " + name)
    mesh, witness, state = (read(HERE / name) for name in names)
    require(witness["mesh_sha256"] == sha(HERE / "mesh.json"), "mesh digest")
    check_endpoints(witness)
    result = evaluate(witness, mesh, state)
    check_receipt(report, witness, state, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
