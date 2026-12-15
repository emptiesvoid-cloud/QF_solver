"""Aggregate immutable receipts, native states and independent controls."""

import csv
from pathlib import Path
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import load, save, inf

COLORS = {"MITC4": "#00685d", "MITC3": "#b84416"}


def ledger(root, c, checks):
    key = c["id"]
    folder = root / key
    api = load(folder / "api.json") if (folder / "api.json").exists() else {}
    rec = load(folder / "receipt.json") if (folder / "receipt.json").exists() else {}
    out = dict(
        id=key,
        family=c["family"],
        n=c["n"],
        elements=c["elements"],
        nodes=c["geometry"]["nodes"],
        total=c["total"],
        free=c["free"],
        model_sha256=c["model_sha256"],
        attempts=int((folder / "started.json").is_file()),
        state=rec.get("status", api.get("state", "NOT_EXECUTED")),
        api=api.get("status"),
        reason=api.get("reason", rec.get("reason_if_incompatible")),
        route=c["route"],
        faceted_area_m2=c["geometry"]["area_m2"],
        area_deficit=c["geometry"]["relative_area_deficit"],
        force_target_N=c["geometry"]["wrench_target"][2],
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
    out.update(m["native"])
    a, b = m["points"]
    check = checks[key]
    rv = m["recovery"]
    ct = rv["counts"]
    assert check["observations"] == c["observations"]
    assert inf(np.array(check["uz_mm"]) - [a["mm"], b["mm"]]) < 1e-10
    assert check["point_pass"] == [a["passed"], b["passed"]]
    out.update(
        minus_mm=a["mm"],
        plus_mm=b["mm"],
        minus_distance=a["relative"],
        plus_distance=b["relative"],
        minus_pass=a["passed"],
        plus_pass=b["passed"],
        points_pass=m["point_pass"],
        split_mm=m["split_mm"],
        max_load_gap=max(m["load_gaps"].values()),
        pressure_N=m["raw"]["pressure_wrench"][2],
        reaction_N=m["raw"]["reaction_wrench"][2],
        moment_reaction_Nm=m["raw"]["reaction_wrench"][4],
        work_J=m["raw"]["work_J"],
        **m["balances"],
        residual_dyadic=check["residual"],
        work_dyadic=check["work"],
        axial_symmetry=m["reflection"]["axial"]["translations"],
        transverse_symmetry=m["reflection"]["transverse"]["translations"],
        defined=ct.get("defined", 0),
        non_coplanar=ct.get("non_coplanar", 0),
        elements_unchanged=rv["elements_unchanged"],
        recovery_pass=rv["passed"] and check["status_vector_matches"] and check["displacements_verified"],
        load_pass=m["load_pass"] and check["load_error"] <= 1e-10,
        balance_pass=m["balance_pass"]
        and max(check[k] for k in ("residual", "force", "moment", "work", "reaction_error")) <= 1e-8,
    )
    return out


def compare(root, rows):
    lookup = {r["id"]: r for r in rows if "minus_mm" in r}
    comparisons = {}
    for n in (20, 40):
        names = [f"{k}-{n}" for k in COLORS]
        if all(name in lookup for name in names):
            a, b = [dict(np.load(root / name / "primary.npz")) for name in names]
            assert np.array_equal(a["xyz"], b["xyz"])
            f, g = [p["f"][p["dofs"]] for p in (a, b)]
            comparisons[str(n)] = dict(
                shared_nodes=len(f),
                inf_gap_N=inf(g - f),
                relative_l2_vs_MITC4=np.linalg.norm(g - f) / np.linalg.norm(f),
                different_nodes=int(np.count_nonzero(np.max(abs(g - f), axis=1) > 1e-10 * inf(f))),
                A_minus_MITC3_minus_MITC4_mm=lookup[names[1]]["minus_mm"] - lookup[names[0]]["minus_mm"],
                A_plus_MITC3_minus_MITC4_mm=lookup[names[1]]["plus_mm"] - lookup[names[0]]["plus_mm"],
            )
    return comparisons


def plots(root, rows, dest):
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titlelocation": "left",
            "axes.titleweight": "bold",
            "text.color": "#173045",
            "axes.labelcolor": "#173045",
            "axes.edgecolor": "#b2c2c8",
            "xtick.color": "#455769",
            "ytick.color": "#455769",
        }
    )
    usable = [r for r in rows if "minus_mm" in r]
    if not usable:
        return
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.5, 4.7), layout="constrained")
    fig.suptitle("Scordelis–Lo   /   Déplacement vertical des rives libres", fontweight="bold", fontsize=15)
    ax.axhline(1, color="#8d294e", ls="--", lw=1.5, label="Limite de 1 %")
    bx.axhline(-302.02, color="#8d294e", ls="--", lw=1.2, label="Milieu de bande à x = 25 m")
    for fam, col in COLORS.items():
        subset = [r for r in usable if r["family"] == fam]
        if not subset:
            continue
        ax.plot(
            [r["n"] for r in subset],
            [100 * max(r["minus_distance"], r["plus_distance"]) for r in subset],
            color=col,
            marker="o",
            ms=7,
            lw=2.2,
            label=fam,
        )
        for r in subset:
            p = np.load(root / r["id"] / "primary.npz")
            edge = np.arange(0, len(p["xyz"]), r["n"] + 1)
            bx.plot(
                p["xyz"][edge, 0],
                1000 * p["u"][p["dofs"][edge, 2]],
                color=col,
                ls="-" if r["n"] == 40 else ":",
                lw=1.9,
                label=fam + " · " + str(r["n"]),
            )
    ax.set(
        title="A− et A+   /   plus grande distance",
        xlabel="Subdivisions par direction",
        xticks=[20, 40],
        xlim=(16, 44),
        ylabel="Distance relative à la bande (%)",
    )
    ax.set_ylim(bottom=0)
    bx.set(title="Profil de la rive à −40°", ylabel="UZ signé (mm)", xlabel="Abscisse axiale x (m)", xlim=(0, 50))
    for panel in [ax, bx]:
        panel.grid(axis="y", color="#d6e0e2", lw=0.6)
        panel.legend(frameon=False, fontsize=8)
    fig.savefig(dest / "errors.png", dpi=180)
    plt.close(fig)
    fig = plt.figure(figsize=(11.5, 8.5), layout="constrained")
    fig.suptitle("Toit complet   /   Déformées amplifiées × 8", fontsize=16, fontweight="bold")
    z = [np.load(root / r["id"] / "primary.npz") for r in usable]
    vals = np.concatenate([p["u"][p["dofs"][:, 2]] * 1000 for p in z])
    norm = Normalize(10 * np.floor(vals.min() / 10), 10 * np.ceil(vals.max() / 10))
    cmap = plt.get_cmap("viridis")
    axes = []
    for j, r in enumerate(rows):
        ax = fig.add_subplot(2, 2, j + 1, projection="3d", proj_type="ortho")
        axes.append(ax)
        ax.set_title(r["id"] if "minus_mm" in r else r["id"] + "   /   " + r["state"], pad=0)
        if "minus_mm" not in r:
            ax.set_axis_off()
            continue
        p = np.load(root / r["id"] / "primary.npz")
        x = p["xyz"]
        u = p["u"][p["dofs"][:, :3]]
        faces = p["conn"]
        shape = (x + 8 * u)[faces]
        color = cmap(norm(1000 * u[faces, 2].mean(axis=1)))
        ax.add_collection3d(
            Poly3DCollection(shape, facecolors=color, edgecolors=(0.03, 0.15, 0.22, 0.35), linewidths=0.22)
        )
        g = x.reshape(r["n"] + 1, r["n"] + 1, 3)
        for path in (g[0], g[-1], g[:, 0], g[:, -1]):
            ax.plot(*path.T, ls="--", lw=0.9, c="#0e2339", zorder=10)
        ax.set(
            xlim=(0, 50),
            ylim=(-19, 19),
            zlim=(14, 28),
            xlabel="x (m)",
            ylabel="y (m)",
            zlabel="z (m)",
            zticks=[15, 20, 25],
        )
        ax.view_init(elev=27, azim=-59)
        ax.set_box_aspect((50, 38, 14), zoom=1.05)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.fill = False
    fig.colorbar(
        plt.cm.ScalarMappable(norm=norm, cmap=cmap),
        ax=axes,
        shrink=0.75,
        pad=0.03,
        label="UZ moyen des sommets par facette (mm), sans amplification",
    )
    fig.savefig(dest / "deformed.png", dpi=170)
    plt.close(fig)


def main(root, dest):
    checks = load(root / "crosscheck.json")
    rows = [ledger(root, c, checks) for c in load(root / "manifest.json")["cases"]]
    result = dict(cells=rows, comparisons=compare(root, rows))
    save(dest / "results.json", result)
    with (dest / "results.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    plots(root, rows, dest)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
