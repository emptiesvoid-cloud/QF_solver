"""One local capture per selected triangle. Never use a global model or solver entry point."""

import pathlib
import sys
import zipfile
import inspect

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fcore import (
    C,
    H,
    IN,
    CASES,
    R7,
    TIES,
    TH,
    T,
    E,
    NU,
    QR,
    S,
    sha,
    load,
    save,
    identity,
    read,
    inf,
    make,
    matrices,
    stationary,
    entry,
    csvout,
    np,
)


def wheel():
    dist = H / "setup/dist/qf_solver-0.3.0-py3-none-any.whl"
    assert sha(dist) == load(C / "EXECUTION_MANIFEST.json")["wheel"]
    from solveur.elements.shell.mitc3 import Mitc3ShellElement
    from solveur.elements.shell.mitc3_condensation import condense_matrix, condensation_transform
    from solveur.elements.shell.mitc4.material import ShellMaterial

    base = H / "venv/Lib/site-packages"
    with zipfile.ZipFile(dist) as z:
        for obj in [Mitc3ShellElement, ShellMaterial, condense_matrix, condensation_transform]:
            p = pathlib.Path(inspect.getfile(obj))
            assert p.read_bytes() == z.read(p.relative_to(base).as_posix())
    mat = ShellMaterial(E=E, nu=NU, t=T, density=1.0)
    return Mitc3ShellElement(mat), mat, condense_matrix, condensation_transform


def normal(a, b):
    return inf(a - b) / inf(b)


def one(el, mat, cond, project, xyz):
    R, x = el.project_to_local_midplane(xyz)
    T0 = el.transform_dofs(R)
    Tm = np.zeros((20, 20))
    Tm[:18, :18] = T0
    Tm[18:, 18:] = R[:2, :2]
    shapes = []
    assert inf(np.asarray(el.gauss_points) - np.array([R7[:, 0], R7[:, 1], R7[:, 2] / 2]).T) < 1e-14
    for r, s, _ in el.gauss_points:
        m = el.strain_matrices_local(x, r, s)
        shapes.append(np.vstack([m.membrane, m.bending, m.shear, m.drilling]))
    ties = np.array([el._compatible_covariant_shear(x, r, s) for r, s in TIES])
    block = np.stack(list(el._expanded_stiffness_components(x, mat).values()))
    p = project(block.sum(0), 18)
    k = np.stack([cond(b, p) for b in block])
    return dict(frame=R, xy=x, T=Tm, P=p, expanded=block, parts=k, strains=np.stack(shapes), ties=ties)


def audit(tag, z, n, j):
    xyz = z["xyz"][j]
    R = n["frame"]
    Tm = n["T"]
    t = Tm[:18, :18]
    o = make(xyz, R7[:, :2])
    J = o["J"]

    full = matrices(o, R7[:, 2])
    p, h = stationary(o)
    native_p = Tm.T @ n["P"] @ t
    archive = z["K"][j]
    fk = Tm.T @ n["expanded"] @ Tm
    k = t.T @ n["parts"] @ t
    k0 = p.T @ full @ p
    A = k.sum(0)
    axis = J[0] / np.linalg.norm(J[0])
    R0 = np.array([[*axis, 0], [-axis[1], axis[0], 0], [0.0, 0.0, 1.0]])
    out = {
        **identity(tag),
        "tri": j,
        "row": tag["rows"][j],
        "area": o["area"],
        "det": np.linalg.det(J),
        "frame": inf(R0 - R),
        "centroid_bubble": abs(o["b"][0] - 1),
        "P": normal(native_p, p),
        "K_archive": normal(A, archive),
        "K_independent": normal(k0.sum(0), archive),
        "Kii_bend": normal(
            fk[1, 18:, 18:] / o["area"], np.array([[0, 1], [-1, 0]]).T @ h @ np.array([[0, 1], [-1, 0]])
        ),
        "Kii_shear": normal(fk[2, 18:, 18:] / o["area"], S / 4 * np.eye(2)),
    }
    out["K_abs"] = inf(k0.sum(0) - archive)
    out["Kii_station"] = inf(fk.sum(0)[18:] @ native_p) / inf(abs(fk.sum(0)[18:]) @ abs(native_p))
    for kidx, key in enumerate(["membrane", "bending", "shear", "drilling"]):
        out[key + "_expanded"] = normal(fk[kidx], full[kidx])
        out[key + "_projected"] = normal(k[kidx], k0[kidx])
        out[key + "_B3e"] = normal(k0[kidx], z["parts"][kidx, j])
    # Lift engineering strains from the facet axes to XY.
    ops = n["strains"] @ Tm
    for sl, key in [(0, "membrane"), (3, "bending")]:
        xx, yy, xy = ops[:, sl : sl + 3].transpose(1, 0, 2)
        mat = np.stack([xx, xy / 2, xy / 2, yy], 1).reshape(7, 2, 2, 20)
        globalm = np.einsum("mi,qmnk,nj->qijk", R[:2, :2], mat, R[:2, :2])
        out[key + "_op"] = normal(np.stack([globalm[:, 0, 0], globalm[:, 1, 1], 2 * globalm[:, 0, 1]], 1), o[key])
    out["drill_op"] = normal(ops[:, 8:], o["drilling"])
    out["shear_op"] = normal(R[:2, :2].T @ ops[:, 6:8], o["shear"])
    out["six_ties"] = normal(n["ties"] @ Tm, J @ make(xyz, TIES)["raw"])
    for state, key in [("ui", "actionI"), ("um", "actionM")]:
        v = z[state][j].ravel()
        out[key + "_abs"] = inf(k0.sum(0) @ v - z[key][j])
        out[key + "_scaled"] = out[key + "_abs"] / inf(abs(archive) @ abs(v))
    u = z["ui"][j].ravel()
    out["I_internal"] = inf((native_p @ u)[18:] - z["internalI"][j]) / TH
    out["I_Q_abs"] = inf(S * o["shear"] @ (p @ u) - z["qI"][j])
    out["I_Q_scaled"] = out["I_Q_abs"] / QR
    out["I_native_scaled"] = inf(S * R[:2, :2].T @ ops[:, 6:8] @ (native_p @ u) - z["qI"][j]) / QR
    tests = [
        v for k, v in out.items() if k not in (*identity(tag), "tri", "row", "area", "det") and not k.endswith("_abs")
    ]
    out["max_scaled"] = max(tests)
    out["PASS"] = bool(out["max_scaled"] <= 1e-8)
    return out


def main():
    entry()
    man = load(C / "EXECUTION_MANIFEST.json")
    for f, h in man["files"].items():
        assert sha(C / f) == h, f
    for f, h in man["slices"].items():
        assert sha(IN / f) == h
    native = H / "native"
    native.mkdir(exist_ok=False)
    el, mat, cond, project = wheel()
    for tag in CASES:
        z = read(IN / (tag["name"] + ".npz"))
        for j in range(2):
            save(
                native / (tag["name"] + f"-{j}.start.json"),
                dict(name=tag["name"], j=j, row=tag["rows"][j], manifest=sha(C / "EXECUTION_MANIFEST.json")),
            )
            np.savez_compressed(native / (tag["name"] + f"-{j}.npz"), **one(el, mat, cond, project, z["xyz"][j]))
    print("Local capture only. Sixteen records. No global API.")
    checks()


def checks():
    rows = []
    for tag in CASES:
        z = read(IN / (tag["name"] + ".npz"))
        for j in range(2):
            n = read(H / "native" / (tag["name"] + f"-{j}.npz"))
            row = audit(tag, z, n, j)
            rows.append(row)
            print(
                row["name"],
                j,
                row["max_scaled"],
                {k: v for k, v in row.items() if isinstance(v, float) and v > 1e-8 and k not in ("area", "det", "h_m")},
            )
    csvout("ELEMENT_OPERATOR_CHECKS.csv", rows)
    assert len(rows) == 16 and all(r["PASS"] for r in rows)


if __name__ == "__main__":
    if sys.argv[1:] == ["audit"]:
        checks()
    else:
        main()
