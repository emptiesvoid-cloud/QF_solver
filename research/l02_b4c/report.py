"""Post-read local explanations. No new criteria, operator changes or products by a reduced matrix."""

import csv
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_info

sys.path.insert(0, str(Path(__file__).parent))
from mechanics import (
    names,
    idx,
    conn,
    dofs,
    loads,
    L,
    fields,
    table,
    save,
    read,
    cube,
    edges,
    neighborhoods,
    archived_elements,
    authenticate,
)

home, out = map(Path, sys.argv[1:3])
source = home / "study"
root = home / "inputs"
assert all(t["num_threads"] == 1 for t in threadpool_info())
authenticate(root)
geo = cube(source / "geometry.npz")
X, R, d, T, B, w = [geo[k] for k in ("X", "R", "d", "T", "B", "w")]
mat = archived_elements(root, read(root / "FY/model.json")["materials"]["shell"])[0].material
law = [mat.membrane_matrix, mat.bending_matrix, mat.shear_matrix, np.array([[mat.drilling_stiffness]])]
u = {(c, o): cube(root / c / ("K" + str(o)) / "primary.npz")["u"] for c in loads for o in (0, 1)}
v = {c: cube(root / c / "K1/primary.npz")["f"] for c in loads}
summary = read(source / "results.json")
stats = dict()
assert read(home / "independent/review.json")["passed"]


def rows(k):
    with (source / (k + ".csv")).open(encoding="utf-8") as f:
        yield from csv.DictReader(f)


def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x) ** 2)))


fits = {}
direct = []
for row in rows("RIGID_DEFORMING_DECOMPOSITION"):
    if int(row["K"]) == 0:
        fits[row["kind"], int(row["id"]), row["load"], int(row["u"])] = np.array(
            [float(row[k]) for k in ("tx", "ty", "tz", "rx", "ry", "rz")]
        )
        if row["direct_local_exceeded"] == "True":
            direct.append(
                dict(
                    load=row["load"],
                    u=row["u"],
                    kind=row["kind"],
                    id=row["id"],
                    **{
                        k: row[k]
                        for k in (
                            "matrix_gap_J",
                            "matrix_gap_local_ratio",
                            "matrix_gap_global_ratio",
                            "gap_local_ratio",
                            "local_scale_J",
                        )
                    },
                )
            )
if direct:
    table(out / "ROUNDING.csv", direct)
stats["direct_exceedances"] = len(direct)
# Complement the fixed-field energy split with the signed cross-compliance split, without a new solve.
cross = []
for kind, i, elist in neighborhoods():
    es = np.array(elist)
    fc = conn[es]
    center = X[np.unique(fc)].mean(0)
    for c in loads:
        split = []
        for a in range(2):
            q = fits[kind, i, c, a]
            rigid = np.zeros((len(es), 4, 6))
            rigid[:, :, :3] = q[:3] + np.cross(q[3:], X[fc] - center)
            rigid[:, :, 3:] = q[3:]
            rv = rigid.reshape(len(es), 24)
            split.append(np.array([rv, u[c, a][idx[es]] - rv]))
        # Products of old/new rigid and deforming parts via B at the four Gauss points.
        values = np.zeros((4, 2, 2))
        for op in range(2):
            q = np.einsum("eij,kaej->kaei", T[op, es], np.array(split))
            strain = np.einsum("egij,kaej->kaegi", B[es], q)
            for n, sl in enumerate(fields):
                left = strain[1, ..., sl]
                right = strain[0, ..., sl]
                values[n] += (-1) ** op * np.einsum("aegi,begi,eg->ab", left @ law[n], right, w[es])
        for n in (0, 3):
            cross.append(
                dict(
                    load=c,
                    kind=kind,
                    id=i,
                    block=names[n],
                    RR=values[n, 0, 0],
                    RD=values[n, 0, 1],
                    DR=values[n, 1, 0],
                    DD=values[n, 1, 1],
                    sum_J=values[n].sum(),
                )
            )
table(out / "CROSS_RIGID.csv", cross)
stats["cross_split"] = {}
for c in loads:
    for kind in ("facet", "band", "quarter", "lane"):
        for n in (0, 3):
            sel = [r for r in cross if r["load"] == c and r["kind"] == kind and r["block"] == names[n]]
            vals = {k: sum(r[k] for r in sel) for k in ("RR", "RD", "DR", "DD", "sum_J")}
            vals["gap"] = abs(vals["sum_J"] - summary["directions"][c]["blocks_J"][n]) / abs(
                summary["directions"][c]["change_J"]
            )
            assert vals["gap"] < 1e-8
            stats["cross_split"][c + "_" + kind + "_" + names[n]] = vals
# The physical chord is a direct extensometer. Neither a reference shell stiffness nor a new model.
trace = {}
for row in rows("EDGE_COMPATIBILITY"):
    if float(row["s"]) == 0.5:
        trace[int(row["edge"]), row["load"], int(row["u"]), int(row["K"])] = row
elastic = []
for k, (a, b, e, g, sgn) in enumerate(edges()):
    dx = X[b] - X[a]
    for (c, state), field in u.items():
        ga, gb = field[dofs[[a, b]]]
        du = gb[:3] - ga[:3]
        rot = 0.5 * (ga[3:] + gb[3:])
        shear_vec = du - np.cross(rot, dx)
        eps = dx @ du / (dx @ dx)
        for tag, j in (("e", e), ("g", g)):
            da, db = d[j, [list(conn[j]).index(a), list(conn[j]).index(b)]]
            dd = db - da
            old = float(trace[k, c, state, 0]["eps_tt_" + tag])
            new = float(trace[k, c, state, 1]["eps_tt_" + tag])
            rhs0 = (dd @ du) / (dx @ dx)
            rhs1 = (dd @ shear_vec + (dx + dd) @ np.cross(gb[3:] - ga[3:], 0.5 * (da + db))) / (dx @ dx)
            err = max(abs(old - eps - rhs0), abs(new - eps - rhs1))
            shear = float(trace[k, c, state, 1]["gamma_t_" + tag])
            tied_error = abs(shear - (R[j, 2] @ shear_vec) / np.linalg.norm(dx))
            assert err < 1e-12 and tied_error < 1e-12
            elastic.append(
                dict(
                    edge=k,
                    side=tag,
                    e=j,
                    load=c,
                    u=state,
                    family="transverse" if b - a == 1 else "longitudinal",
                    eps_physical=eps,
                    eps0=old,
                    eps1=new,
                    old_error=old - eps,
                    new_error=new - eps,
                    identity_error=err,
                    raw_shear=R[j, 2] @ shear_vec / np.linalg.norm(dx),
                    mitc_common=shear,
                    tying_error=tied_error,
                    rotation_relative=np.linalg.norm(gb[3:] - ga[3:]),
                )
            )
table(out / "CHORD_STRAIN.csv", elastic)
stats["chord"] = {}
for c, state in u:
    for family in ("all", "transverse", "longitudinal"):
        sel = [r for r in elastic if r["load"] == c and r["u"] == state and (family == "all" or r["family"] == family)]
        vals = {
            k: rms([r[k] for r in sel]) for k in ("eps_physical", "eps0", "eps1", "old_error", "new_error", "raw_shear")
        }
        vals.update(peak_identity=max(v["identity_error"] for v in sel), peak_tying=max(v["tying_error"] for v in sel))
        stats["chord"][c + str(state) + "_" + family] = vals
# Compare shape subspaces, not individual eigenmodes. Reuse final Ritz vectors without further products.
trials = cube(home / "spectral/trials.npz")
Q = [np.column_stack([trials[f"K{o}_Ritz{j}"] for j in range(2)]) for o in range(2)]
stats["principal_cosines"] = np.linalg.svd(Q[0].T @ Q[1], compute_uv=False)
stats["ritz_correlation"] = {}
for o in (0, 1):
    for c in loads:
        q = trials[f"K{o}_{c}{o}"]
        stats["ritz_correlation"][f"K{o}_{c}"] = np.linalg.norm(Q[o].T @ q) / np.linalg.norm(q)
# Load-direction orientation and squared drilling gap by strip.
gp = list(rows("DRILLING_DISTRIBUTION"))
stations = []
for i in range(48):
    x = (i + 0.5) * L / 48
    phi = np.pi * x / (2 * L)
    for c in loads:
        sel = [v for v in gp if int(v["band"]) == i and v["load"] == c and v["K"] == v["u"] == "1"]
        W = np.array([float(r["w_m2"]) for r in sel])

        def wrms(name):
            return np.sqrt(np.average([float(r[name]) ** 2 for r in sel], weights=W))

        stations.append(
            dict(
                load=c,
                band=i,
                x_m=x,
                angle_deg=np.degrees(phi),
                normal_projection=-np.sin(phi) if c == "FY" else np.cos(phi),
                span_lever_m=L - x,
                r_rms=wrms("r"),
                spin_rms=wrms("spin"),
                drill_rms=wrms("gap"),
                J=sum(float(r["J"]) for r in sel),
            )
        )
table(out / "STATIONS.csv", stations)
stats["spectral_certification"] = "NOT_CERTIFIED"
stats["mean_work"] = {}
for c in loads:
    for o in (0, 1):
        ids = dofs[240:, 1 if c == "FY" else 2]
        stats["mean_work"][c + str(o)] = float(u[c, o][ids] @ np.array([1, 2, 2, 2, 1]) / 8)
        assert abs(stats["mean_work"][c + str(o)] - summary["states"][c + str(o)]["mean_um"] * 1e-6) < 1e-14
save(out / "explanations.json", stats)
print("Local cross split, physical chord identities and trial subspaces checked.")
