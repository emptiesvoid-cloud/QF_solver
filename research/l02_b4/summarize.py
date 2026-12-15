"""Tabulate results and draw only archived effects. All displacements are global."""

from pathlib import Path
import math
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import load, save, inf
from geometry import table


def ledger(root, c, checks):
    key = c["id"]
    folder = root / key
    api = load(folder / "api.json") if (folder / "api.json").exists() else {}
    rec = load(folder / "receipt.json") if (folder / "receipt.json").exists() else {}
    out = dict(
        id=key,
        family=c["family"],
        mesh=c["mesh"],
        load=c["load"],
        condensed=c["condensed_rotations"],
        elements=c["elements"],
        nodes=c["nodes"],
        total=c["total"],
        free=c["free"],
        model_sha256=c["model_sha256"],
        attempts=int((folder / "started.json").is_file()),
        state=rec.get("status", api.get("state", "NOT_EXECUTED")),
        api=api.get("status"),
        reason=api.get("reason", rec.get("reason_if_incompatible")),
        route=c["route"],
        mesh_status=c["mesh_status"],
        warning_count=c["warnings"],
    )
    for name in (key, "post-" + key):
        path = root / "jobs" / name / "receipt.json"
        if path.exists():
            receipt = load(path)
            if name == key:
                out.update(
                    job_s=receipt["elapsed_seconds"],
                    commit_MiB=receipt["peak_job_commit_bytes"] / 2**20,
                    rss_MiB=receipt["peak_sampled_rss_bytes"] / 2**20,
                    descendants=receipt["active_processes_after"],
                )
            else:
                out.update(post_s=receipt["elapsed_seconds"])
    if not (folder / "metrics.json").exists():
        return out
    m = load(folder / "metrics.json")
    ch = checks[key]
    out.update(m["native"])
    obs = m["point"]
    rv = m["recovery"]
    assert abs(obs["value_m"] - ch["tip_m"]) <= 1e-14 and abs(obs["distance"] - ch["distance"]) <= 1e-12
    assert ch["tip"] == obs["index"]
    out.update(
        tip=obs["index"],
        displacement_um=1e6 * obs["value_m"],
        UX_um=1e6 * obs["tip_state"][0],
        UY_um=1e6 * obs["tip_state"][1],
        UZ_um=1e6 * obs["tip_state"][2],
        distance=obs["distance"],
        accuracy=obs["accuracy"],
        raw_sign_ok=obs["positive"],
    )
    for k, item in obs["vs"].items():
        out["relative_" + k] = item["relative"]
        out["gap_um_" + k] = 1e6 * item["delta_m"]
    out.update(m["balances"])
    out.update(
        dyadic_residual=ch["residual"],
        dyadic_force=ch["force"],
        dyadic_moment=ch["moment"],
        dyadic_work=ch["work"],
        max_load_gap=max(m["load_gaps"].values()),
        work_J=m["raw"]["work_J"],
        U_J=m["raw"]["energy_J"],
        defined=rv["counts"].get("defined", 0),
        non_coplanar=rv["counts"].get("non_coplanar", 0),
        unchanged=rv["elements_unchanged"],
        recovery_pass=rv["passed"] and ch["mask_ok"] and ch["status_vector_matches"],
        load_pass=m["load_pass"] and max(ch["applied_force"], ch["applied_moment"], ch["nodal"]) <= 1e-10,
        balance_pass=m["balance_pass"]
        and max(ch[k] for k in ("residual", "force", "moment", "work", "reaction")) <= 1e-8,
    )
    e = m["energy"]
    out["partition"] = e["status"]
    if "parts_J" in e:
        out.update({"U_" + k + "_J": v for k, v in e["parts_J"].items()})
        out.update(
            rigid_actual=e["max_rigid_actual"],
            rigid_projected=e["max_rigid_projected"],
            offset_closure=e["transport_gap"],
        )
    return out


def compare(root, rows):
    valid = {r["id"]: r for r in rows if "distance" in r}
    out = {}
    for level in ["M1", "M2"]:
        for axis in ["FY", "FZ"]:
            keys = [f"{family}-{level}-{axis}" for family in ("MITC3", "MITC4")]
            if all(k in valid for k in keys):
                a, b = [dict(np.load(root / k / "primary.npz")) for k in keys]
                assert np.array_equal(a["xyz"], b["xyz"]) and np.array_equal(a["dofs"], b["dofs"])
                out[level + "-" + axis] = dict(
                    max_load_gap_N=inf(a["f"] - b["f"]),
                    identical_nodal_loads=np.array_equal(a["f"], b["f"]),
                    MITC3_minus_MITC4_um=valid[keys[0]]["displacement_um"] - valid[keys[1]]["displacement_um"],
                )
        for fam in ("MITC3", "MITC4"):
            group = fam + "-" + level
            keys = [group + "-" + axis for axis in ("FY", "FZ")]
            if all(k in valid for k in keys):
                y, z = [dict(np.load(root / k / "primary.npz")) for k in keys]
                cross1 = float(y["f"] @ z["u"])
                cross2 = float(z["f"] @ y["u"])
                scale = math.sqrt(float(y["f"] @ y["u"]) * float(z["f"] @ z["u"]))
                out[group] = dict(
                    FY_dot_uZ_J=cross1,
                    FZ_dot_uY_J=cross2,
                    relative_reciprocity=abs(cross1 - cross2) / scale,
                    coupling_ratio=(cross1 + cross2) / (2 * scale),
                    midpoint_UY_under_FZ_um=valid[keys[1]]["UY_um"],
                    midpoint_UZ_under_FY_um=valid[keys[0]]["UZ_um"],
                )
    return out


COLORS = {"MITC3": "#ad451f", "MITC4": "#006c70"}


def svg(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{title}</title><rect width="100%" height="100%" fill="#ffffff"/><g font-family="DejaVu Sans,Arial,sans-serif" fill="#16314b">'
        + "".join(body)
        + "</g></svg>"
    )


def label(x, y, t, size=14, weight=400, color="#16314b", anchor="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-weight="{weight}" font-size="{size}" fill="{color}">{t}</text>'


def plots(root, rows, dest):
    valid = [r for r in rows if "distance" in r]
    body = [
        label(38, 40, "Poutre pré-vrillée    /    Distance à la bande S3–S4", 24, 700),
        label(38, 70, "Distances en %     ·     M1 diagnostique     ·     M2 au seuil de 1 %", 15),
        label(800, 43, "● MITC3", 17, 700, COLORS["MITC3"]),
        label(924, 43, "◆ MITC4", 17, 700, COLORS["MITC4"]),
    ]
    top = max(1.25, max([100 * r["distance"] * 1.25 for r in valid], default=1.25))
    height = 206
    for direction, axis in enumerate(["FY", "FZ"]):
        for col, xkey in enumerate(["total", "free"]):
            X = 93 + col * 520
            Y = 354 + direction * 326
            body.append(
                label(X - 9, Y - height - 30, axis + "    /    DDL " + ("totaux" if not col else "libres"), 17, 700)
            )
            for frac in [0, 0.25, 0.5, 0.75, 1]:
                y = Y - height * frac
                body.extend(
                    [
                        f'<path d="M {X - 6} {y} h 390" stroke="#d7e2e8"/>',
                        label(X - 16, y + 4, f"{top * frac:.2f}", 12, 400, anchor="end"),
                    ]
                )
            y = Y - height / top
            body.append(f'<path d="M {X - 6} {y} h 390" stroke="#914571" stroke-dasharray="6 4"/>')
            body.append(label(X + 392, y + 4, "1 %", 12, 700, "#914571"))
            for j, value in enumerate([[450, 1470], [432, 1440]][col]):
                body.append(label(X + 60 + j * 266, Y + 24, f"M{j + 1} · {value}", 14, 600, anchor="middle"))
            for fam, color in COLORS.items():
                points = []
                for r in valid:
                    if r["family"] != fam or r["load"] != axis:
                        continue
                    x = X + 60 + 266 * (r["mesh"] == "M2")
                    y = Y - height * 100 * r["distance"] / top
                    points.append(f"{x},{y:.6f}")
                    ident = r["id"] + "-" + xkey
                    if fam == "MITC3":
                        body.append(f'<circle id="{ident}" cx="{x}" cy="{y:.6f}" r="5" fill="{color}"/>')
                    else:
                        body.append(
                            f'<rect id="{ident}" x="{x - 4}" y="{y - 4:.6f}" width="8" height="8" transform="rotate(45 {x} {y:.6f})" fill="{color}"/>'
                        )
                    body.append(
                        label(
                            x + (-10 if fam == "MITC3" else 10),
                            y - 7,
                            f"{r['distance'] * 100:.3f}",
                            12,
                            700,
                            color,
                            "end" if fam == "MITC3" else "start",
                        )
                    )
                if len(points) == 2:
                    body.append(
                        f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2.2"/>'
                    )
    (dest / "distances.svg").write_text(
        svg(1070, 735, "Distance à la référence par nombre de DDL", body), encoding="utf-8", newline="\n"
    )
    body = [
        label(32, 40, "Déformées    /    Vues obliques du voile pré-vrillé", 23, 700),
        label(
            32,
            68,
            "Translations × 120   ·   Contour initial en tirets   ·   X vers la droite, Z vers le haut, Y oblique",
            14,
        ),
    ]
    for i, r in enumerate(rows):
        col = int(r["load"] == "FZ")
        row = 2 * (r["mesh"] == "M2") + int(r["family"] == "MITC4")
        X, Y = 76 + col * 520, 171 + row * 173
        color = COLORS[r["family"]]
        body.append(label(X - 33, Y - 51, r["family"] + "   " + r["mesh"] + "   /   " + r["load"], 16, 700, color))
        if r not in valid:
            body.append(label(X, Y, r["state"]))
            continue
        body.append(label(X + 170, Y - 51, f"A   {r['displacement_um']:+.4f} µm", 15, 600))
        p = dict(np.load(root / r["id"] / "primary.npz"))

        def proj(coords):
            return [(X + 1220 * (x + 0.45 * y), Y + 100 * x - 920 * z + 550 * y) for x, y, z in coords]

        shifted = proj(p["xyz"] + 120 * p["u"][p["dofs"][:, :3]])
        for e, face in enumerate(p["conn"]):
            points = " ".join(f"{shifted[k][0]:.5f},{shifted[k][1]:.5f}" for k in face)
            body.append(
                f'<polygon id="{r["id"]}-{e}" points="{points}" stroke="{color}" stroke-width=".66" fill="{color}" fill-opacity=".12"/>'
            )
        original = proj(p["xyz"])
        n = 2 if r["mesh"] == "M1" else 4
        perimeter = (
            list(range(0, len(original), n + 1))
            + list(range(len(original) - n, len(original)))
            + list(range(len(original) - n - 2, 0, -n - 1))
            + list(range(n - 1, -1, -1))
        )
        pts = " ".join(f"{original[k][0]:.5f},{original[k][1]:.5f}" for k in perimeter)
        body.append(
            f'<polyline points="{pts}" fill="none" stroke="#102838" stroke-width="1.25" stroke-dasharray="4 3"/>'
        )
        x, y = shifted[r["tip"]]
        body.append(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>')
    (dest / "deformed.svg").write_text(
        svg(1070, 796, "Déformées signées, deux charges", body), encoding="utf-8", newline="\n"
    )


def main(root, dest):
    checks = load(root / "crosscheck.json")
    rows = [ledger(root, c, checks) for c in load(root / "manifest.json")["cases"]]
    result = dict(cells=rows, comparisons=compare(root, rows))
    save(dest / "results.json", result)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    table(dest / "results.csv", [{k: r.get(k) for k in keys} for r in rows])
    plots(root, rows, dest)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
