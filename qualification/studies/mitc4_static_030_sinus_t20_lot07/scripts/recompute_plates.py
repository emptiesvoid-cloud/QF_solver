"""Independent read-only audit of six saved plate states; no FE solve.

No QF import and no archived postprocessor/reference import. The scalar,
rectangle-specific MITC shear interpolation is implemented directly from its
four edge midpoint constraints. The analytic solution is derived in this file.
Only this script's output directory receives new files.
"""

from pathlib import Path
import argparse
import json
import hashlib
import csv
import numpy as np
from numpy.polynomial.legendre import leggauss

ROOT = None
OUT = None
F = np.longdouble
PI = np.arccos(F(-1))
A, B, E, NU, KAPPA, Q0 = map(F, ("1", ".8", "70000000000", ".3", "0.8333333333333333333333333333333333333", "-1"))
SIGNS = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], dtype=F)
DOFS = ("UX", "UY", "UZ", "RX", "RY", "RZ")
OBJECTIVES = dict(center=0.01, UZ_L2=0.01, work=0.02, M_L2=0.05, Q_L2=0.1)


def maxabs(a):
    return F(np.max(np.abs(a), initial=0))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cast(x):
    if isinstance(x, dict):
        return {str(k): cast(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [cast(v) for v in x]
    if isinstance(x, np.ndarray):
        return cast(x.tolist())
    if isinstance(x, (float, np.floating)):
        return float(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    return x


def parameters(t):
    kx, ky = PI / A, PI / B
    s = kx * kx + ky * ky
    D = E * t**3 / (12 * (1 - NU**2))
    S = KAPPA * E / (2 * (1 + NU)) * t
    bend = Q0 / (D * s * s)
    W = bend + Q0 / (S * s)
    C = np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]], dtype=F)
    return kx, ky, s, D, S, bend, W, C


def exact_fields(pos, t):
    kx, ky, s, D, S, bend, W, C = parameters(t)
    xx, yy = pos[:, :2].T
    sx, cx, sy, cy = np.sin(kx * xx), np.cos(kx * xx), np.sin(ky * yy), np.cos(ky * yy)
    ph = sx * sy
    return {
        "UZ": (W * ph)[:, None],
        "R": np.column_stack((bend * ky * sx * cy, -bend * kx * cx * sy)),
        "M": np.column_stack(
            (
                D * bend * (kx * kx + NU * ky * ky) * ph,
                D * bend * (ky * ky + NU * kx * kx) * ph,
                -D * bend * (1 - NU) * kx * ky * cx * cy,
            )
        ),
        "Q": Q0 / s * np.column_stack((kx * cx * sy, ky * sx * cy)),
        "q": Q0 * ph,
    }


def sine_hat(x0, x1, k):
    h = x1 - x0
    sd = (np.sin(k * x1) - np.sin(k * x0)) / (h * k * k)
    return np.cos(k * x0) / k - sd, -np.cos(k * x1) / k + sd


def closed_loads(x, cells):
    p = x[cells]
    ll, rr = sine_hat(p[:, 0, 0], p[:, 1, 0], PI / A)
    bb, tt = sine_hat(p[:, 0, 1], p[:, 3, 1], PI / B)
    local = np.zeros((len(cells), 4, 6), dtype=F)
    local[:, :, 2] = Q0 * np.column_stack((ll * bb, rr * bb, rr * tt, ll * tt))
    full = np.zeros((len(x), 6), dtype=F)
    np.add.at(full, cells.reshape(-1), local.reshape(-1, 6))
    return local, full


def shape(xi, eta):
    return np.prod(1 + SIGNS * [xi, eta], axis=1) / 4


def rectangle_fields(p, un, t, xi, eta):
    """Independent rectangular Q4 kinematics; frame is global XYZ by checks."""
    h = p[:, 1, 0] - p[:, 0, 0]
    v = p[:, 3, 1] - p[:, 0, 1]
    nn = shape(xi, eta)
    dx = SIGNS[:, 0][None, :] * (1 + SIGNS[:, 1] * eta)[None, :] / (2 * h[:, None])
    dy = SIGNS[:, 1][None, :] * (1 + SIGNS[:, 0] * xi)[None, :] / (2 * v[:, None])
    gradx = np.sum(dx[:, :, None] * un, axis=1)
    grady = np.sum(dy[:, :, None] * un, axis=1)
    vals = np.sum(nn[None, :, None] * un, axis=1)
    pos = np.sum(nn[None, :, None] * p, axis=1)
    eps = np.column_stack((gradx[:, 0], grady[:, 1], grady[:, 0] + gradx[:, 1]))
    curv = np.column_stack((gradx[:, 4], -grady[:, 3], grady[:, 4] - gradx[:, 3]))
    # Gamma_x = w_x + RY at the bottom/top edge midpoints.
    gx0 = (un[:, 1, 2] - un[:, 0, 2]) / h + (un[:, 1, 4] + un[:, 0, 4]) / 2
    gx1 = (un[:, 2, 2] - un[:, 3, 2]) / h + (un[:, 2, 4] + un[:, 3, 4]) / 2
    # Gamma_y = w_y - RX at the left/right edge midpoints.
    gy0 = (un[:, 3, 2] - un[:, 0, 2]) / v - (un[:, 3, 3] + un[:, 0, 3]) / 2
    gy1 = (un[:, 2, 2] - un[:, 1, 2]) / v - (un[:, 2, 3] + un[:, 1, 3]) / 2
    gam = np.column_stack(((1 - eta) * gx0 / 2 + (1 + eta) * gx1 / 2, (1 - xi) * gy0 / 2 + (1 + xi) * gy1 / 2))
    drill = vals[:, 5] - (gradx[:, 1] - grady[:, 0]) / 2
    kx, ky, s, D, S, bend, W, C = parameters(t)
    nm = eps @ (E * t / (1 - NU**2) * C).T
    mm = curv @ (D * C).T
    qq = S * gam
    dc = F("0.0001") * E * t * drill
    energy = (
        np.column_stack((np.sum(nm * eps, axis=1), np.sum(mm * curv, axis=1), np.sum(qq * gam, axis=1), dc * drill)) / 2
    )
    strain = np.column_stack((eps, curv, gam, drill))
    return dict(pos=pos, vals=vals, N=nm, M=mm, Q=qq, strain=strain, energy=energy, detJ=h * v / 4)


def integrate(p, un, t, order):
    gx, gw = leggauss(order)
    gx = gx.astype(F)
    gw = gw.astype(F)
    names = ("UZ", "M", "Q", "R")
    err = {k: F(0) for k in names}
    den = {k: F(0) for k in names}
    ene = np.zeros(4, dtype=F)
    work = F(0)
    area = F(0)
    n2 = F(0)
    rz2 = F(0)
    for i, xi in enumerate(gx):
        for j, eta in enumerate(gx):
            v = rectangle_fields(p, un, t, xi, eta)
            ref = exact_fields(v["pos"], t)
            weight = v["detJ"] * gw[i] * gw[j]
            vals = {"UZ": v["vals"][:, 2:3], "M": v["M"], "Q": v["Q"], "R": v["vals"][:, 3:5]}
            for name in names:
                factors = np.array([1, 1, 2], dtype=F) if name == "M" else F(1)
                err[name] += np.sum(weight * np.sum(factors * (vals[name] - ref[name]) ** 2, axis=1))
                den[name] += np.sum(weight * np.sum(factors * ref[name] ** 2, axis=1))
            work += np.sum(weight * ref["q"] * v["vals"][:, 2])
            ene += np.sum(weight[:, None] * v["energy"], axis=0)
            n2 += np.sum(weight * np.sum(v["N"] ** 2 * np.array([1, 1, 2]), axis=1))
            rz2 += np.sum(weight * v["vals"][:, 5] ** 2)
            area += np.sum(weight)
    return dict(
        order=order,
        error_squared=err,
        exact_squared_quadrature=den,
        relative_L2={k: np.sqrt(err[k] / den[k]) for k in names},
        work_continuous_load_J=work,
        energy_components_J=ene,
        energy_J=np.sum(ene),
        area_m2=area,
        N_L2_absolute_N=np.sqrt(n2),
        RZ_L2_absolute_rad_m=np.sqrt(rz2),
    )


def check_one(case):
    run = ROOT / "runs" / case
    inp = ROOT / "inputs" / case
    detail = ROOT / "details" / case
    d = json.loads((inp / "model.json").read_text())
    j = np.load(run / "native-input.npz", allow_pickle=False)
    z = np.load(run / "native-displacements.npz", allow_pickle=False)
    fields = np.load(detail / "element-fields.npz", allow_pickle=False)
    load = np.load(inp / "loads.npz", allow_pickle=False)
    x = j["xyz"].astype(F)
    c = j["cells"]
    mp = j["mapping"]
    un = z["u_nodes"].astype(F)
    t = F(str(d["materials"]["shell"]["t"]))
    assert d["materials"]["shell"] == dict(
        type="shell_isotropic", E=70e9, nu=0.3, t=float(t), density=1.0, shear_factor=5 / 6
    )
    assert d["analysis"] == dict(type="linear_static", method="direct", parameters={})
    assert not any(
        d[k]
        for k in (
            "distributed_loads",
            "springs",
            "concentrated_masses",
            "multipoint_constraints",
            "rbe2",
            "rbe3",
            "contacts",
        )
    )
    assert np.array_equal(np.array(d["nodes"]), x)
    assert np.array_equal(np.array([e["nodes"] for e in d["elements"]]), c)
    assert all(e["type"] == "MITC4" and e["material"] == "shell" for e in d["elements"])
    assert np.array_equal(z["u"], un[mp[:, 0], mp[:, 1]])
    assert maxabs(x[:, 2]) == 0
    assert maxabs(x.min(0) - [0, 0, 0]) < F("1e-15")
    assert maxabs(x.max(0) - [A, B, 0]) < F("1e-15")
    nx = len(np.unique(x[:, 0])) - 1
    ny = len(np.unique(x[:, 1])) - 1
    assert (nx, ny) in ((10, 8), (20, 16), (40, 32))
    assert len(c) == nx * ny and len(x) == (nx + 1) * (ny + 1)
    p = x[c]
    ep = un[c]
    assert maxabs(p[:, 1, 1] - p[:, 0, 1]) == 0 and maxabs(p[:, 2, 1] - p[:, 3, 1]) == 0
    assert maxabs(p[:, 3, 0] - p[:, 0, 0]) == 0 and maxabs(p[:, 2, 0] - p[:, 1, 0]) == 0
    assert np.all(p[:, 1, 0] > p[:, 0, 0]) and np.all(p[:, 3, 1] > p[:, 0, 1])
    exfixed = set()
    for k, (xx, yy, zz) in enumerate(x):
        isxb = abs(xx) < 1e-14 or abs(xx - A) < 1e-14
        isyb = abs(yy) < 1e-14 or abs(yy - B) < 1e-14
        if isxb or isyb:
            exfixed.add((k, 2))
        if isxb:
            exfixed.add((k, 3))
        if isyb:
            exfixed.add((k, 4))
        if abs(xx) < 1e-14 and abs(yy) < 1e-14:
            exfixed.update(((k, 0), (k, 1)))
        if abs(xx - A) < 1e-14 and abs(yy) < 1e-14:
            exfixed.add((k, 1))
    declared = {(f["node"], DOFS.index(n)) for f in d["fixed_dofs"] for n in f["dofs"]}
    actual = {tuple(v) for v in mp[j["fixed"]]}
    assert declared == exfixed == actual == set(map(tuple, load["fixed"]))
    assert all(k != 5 for n, k in actual)
    assert maxabs(j["fixed_values"]) == 0 and maxabs(j["offset"]) == 0 and maxabs(z["u"][j["fixed"]]) == 0
    local_force, exact_force = closed_loads(x, c)
    declared_force = np.zeros((len(x), 6), dtype=F)
    for nodal_load in d["loads"]:
        declared_force[nodal_load["node"], DOFS.index(nodal_load["dof"])] += F(nodal_load["value"])
    force_native = np.zeros_like(declared_force)
    force_native[mp[:, 0], mp[:, 1]] = j["f"]
    f0 = 4 * Q0 * A * B / PI**2
    expected_wrench = np.array([[0, 0, f0], [B * f0 / 2, -A * f0 / 2, 0]], dtype=F)
    native_wrench = np.array(
        [force_native[:, :3].sum(0), np.cross(x, force_native[:, :3]).sum(0) + force_native[:, 3:].sum(0)]
    )
    load_check = dict(
        native_vs_model=maxabs(force_native - declared_force) / maxabs(exact_force),
        native_vs_closed_form=maxabs(force_native - exact_force) / maxabs(exact_force),
        element_f_vs_closed_form=maxabs(load["element_f"] - local_force) / maxabs(local_force),
        archived_f5_vs_f7=maxabs(load["f"] - load["f_Gauss7"]) / maxabs(load["f_Gauss7"]),
        archived_local_f5_vs_f7=maxabs(load["element_f"] - load["element_f_Gauss7"]) / maxabs(load["element_f_Gauss7"]),
        native_wrench=native_wrench,
        exact_wrench=expected_wrench,
        wrench_relative=maxabs(native_wrench - expected_wrench) / abs(f0),
    )
    assert (
        max(
            load_check[k]
            for k in (
                "native_vs_model",
                "native_vs_closed_form",
                "element_f_vs_closed_form",
                "archived_f5_vs_f7",
                "archived_local_f5_vs_f7",
                "wrench_relative",
            )
        )
        < 1e-12
    )
    assert np.array_equal(fields["cells"], c) and np.array_equal(fields["xyz_nodes_global_m"], x)
    assert maxabs(fields["local_frame"] - np.eye(3)[None, :, :]) < 1e-14
    sample_check = {k: F(0) for k in ("x_global_m", "u_global", "N", "M", "Q", "strain", "energy_density", "detJ_m2")}
    natural = fields["natural_coordinates"]
    for si, (xi, eta) in enumerate(natural):
        vv = rectangle_fields(p, ep, t, F(xi), F(eta))
        for key, our in (
            ("x_global_m", vv["pos"]),
            ("u_global", vv["vals"]),
            ("N", vv["N"]),
            ("M", vv["M"]),
            ("Q", vv["Q"]),
            ("strain", vv["strain"]),
            ("energy_density", vv["energy"]),
            ("detJ_m2", vv["detJ"]),
        ):
            that = fields[key][:, si]
            # Exact-zero fields are compared absolutely, never divided by zero.
            den = max(maxabs(our), maxabs(that))
            rel = maxabs(our - that) / den if den else F(0)
            sample_check[key] = max(sample_check[key], rel)
    r7, r9 = integrate(p, ep, t, 7), integrate(p, ep, t, 9)
    kx, ky, s, D, S, bend, W, C = parameters(t)
    exnorm = dict(
        UZ=A * B / 4 * W**2,
        M=A
        * B
        / 4
        * (
            (D * bend * (kx * kx + NU * ky * ky)) ** 2
            + (D * bend * (ky * ky + NU * kx * kx)) ** 2
            + 2 * (D * bend * (1 - NU) * kx * ky) ** 2
        ),
        Q=A * B / 4 * Q0**2 / s,
        R=A * B / 4 * bend * bend * s,
    )
    exwork = Q0 * W * A * B / 4
    actual_work = np.sum(force_native * un)
    center = np.flatnonzero((abs(x[:, 0] - A / 2) < 1e-14) & (abs(x[:, 1] - B / 2) < 1e-14))
    assert len(center) == 1
    wcenter = un[center[0], 2]
    objective = dict(
        center=abs(wcenter - W) / abs(W),
        UZ_L2=r9["relative_L2"]["UZ"],
        work=abs(actual_work - exwork) / abs(exwork),
        M_L2=r9["relative_L2"]["M"],
        Q_L2=r9["relative_L2"]["Q"],
    )
    report = dict(
        case=case,
        mesh=[nx, ny],
        thickness_m=t,
        model_checks="all assertions passed",
        hashes={
            str(p.relative_to(ROOT)): sha(p)
            for p in (
                inp / "model.json",
                run / "native-input.npz",
                run / "native-displacements.npz",
                detail / "element-fields.npz",
            )
        },
        fixed_count=len(actual),
        RZ_fixed_count=0,
        native_fixed_u_absmax=maxabs(z["u"][j["fixed"]]),
        UX_UY_RZ_absmax=maxabs(un[:, [0, 1, 5]]),
        load_check=load_check,
        sample_check_relative_inf=sample_check,
        exact=dict(
            D_Nm=D,
            S_N_per_m=S,
            center_m=W,
            work_J=exwork,
            energy_J=exwork / 2,
            bending_energy_J=Q0 * bend * A * B / 8,
            shear_energy_J=Q0**2 * A * B / (8 * S * s),
            norm_squared=exnorm,
        ),
        observed=dict(
            center_node=int(center[0]),
            center_m=wcenter,
            center_um=wcenter * 1e6,
            center_minus_exact_m=wcenter - W,
            center_signed_relative_to_abs_exact=(wcenter - W) / abs(W),
            work_J=actual_work,
            work_minus_exact_J=actual_work - exwork,
            work_integral_minus_nodal_relative=(r9["work_continuous_load_J"] - actual_work) / actual_work,
            energy_identity_relative=abs(actual_work - 2 * r9["energy_J"])
            / max(abs(actual_work), abs(2 * r9["energy_J"])),
        ),
        quadrature7=r7,
        quadrature9=r9,
        exact_norm_relative_errors={k: abs(r9["exact_squared_quadrature"][k] - v) / v for k, v in exnorm.items()},
        quadrature_relative_L2_change={
            k: abs(r9["relative_L2"][k] - r7["relative_L2"][k]) / r9["relative_L2"][k] for k in exnorm
        },
        objectives_isolated={
            k: dict(
                value=v,
                threshold=OBJECTIVES[k] if nx == 40 else None,
                status=("PASS" if v <= OBJECTIVES[k] else "FAIL") if nx == 40 else "DESCRIPTIVE_NO_THRESHOLD",
            )
            for k, v in objective.items()
        },
    )
    previous = json.loads((detail / "field-summary.json").read_text())["plate"]
    mapname = dict(center="UZ_center", UZ_L2="UZ_L2", work="work", M_L2="M_L2", Q_L2="Q_L2")
    report["abs_delta_against_Doty_objectives"] = {
        k: abs(v - F(previous["objectives"][mapname[k]]["value"])) for k, v in objective.items()
    }
    return cast(report)


def main():
    global ROOT, OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lot", type=Path, help="Read-only extracted lot-07-mitc4-etude")
    parser.add_argument("output", type=Path, help="Separate audit output directory")
    args = parser.parse_args()
    ROOT, OUT = args.lot.resolve(), args.output.resolve()
    if OUT.is_relative_to(ROOT):
        parser.error("Output must remain outside the original evidence directory")
    OUT.mkdir(parents=True, exist_ok=True)
    reports = []
    for mm in (20, 2):
        for nx, ny in ((10, 8), (20, 16), (40, 32)):
            case = f"plate{mm}mm_{nx}x{ny}"
            r = check_one(case)
            reports.append(r)
            (OUT / (case + ".json")).write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n")
            print(
                case,
                "center_um",
                r["observed"]["center_um"],
                "errors_%",
                {k: v["value"] * 100 for k, v in r["objectives_isolated"].items()},
                "loadrel",
                r["load_check"]["native_vs_closed_form"],
                "sampleQrel",
                r["sample_check_relative_inf"]["Q"],
                flush=True,
            )
    (OUT / "independent_plate_results.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n")
    with (OUT / "plate_metrics.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "case",
                "thickness_m",
                "nx",
                "ny",
                "center_um",
                "exact_center_um",
                "center_signed_error_percent",
                "UZ_L2_percent",
                "work_error_percent",
                "M_L2_percent",
                "Q_L2_percent",
                "rotations_L2_percent",
                "energy_identity_relative",
            ]
        )
        for r in reports:
            w.writerow(
                [
                    r["case"],
                    r["thickness_m"],
                    *r["mesh"],
                    r["observed"]["center_um"],
                    r["exact"]["center_m"] * 1e6,
                    r["observed"]["center_signed_relative_to_abs_exact"] * 100,
                    *[r["objectives_isolated"][k]["value"] * 100 for k in ("UZ_L2", "work", "M_L2", "Q_L2")],
                    r["quadrature9"]["relative_L2"]["R"] * 100,
                    r["observed"]["energy_identity_relative"],
                ]
            )
    print("No FE solves; original evidence opened read-only; outputs:", OUT)


if __name__ == "__main__":
    main()
