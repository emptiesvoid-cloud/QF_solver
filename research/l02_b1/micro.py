"""Element-only checks, never a global FE analysis."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import load, save, verify_product, inf
from oracle import rule
from reconstruction import Recovery

HERE = Path(__file__).resolve().parent


def modes(xyz, expanded=False):
    arms = xyz - xyz.mean(0)
    translations = []
    rotations = []
    for axis in np.eye(3):
        vec = np.zeros((len(xyz), 6))
        vec[:, :3] = axis
        translations.append(vec.ravel().copy())
        vec[:, :3] = np.cross(axis, arms)
        vec[:, 3:] = axis
        rotations.append(vec.ravel().copy())
    z = np.array(translations + rotations).T
    if expanded:
        z = np.vstack((z, np.eye(6)[3:5]))
    return z


def inspect_matrix(k, xyz, limits, expanded=False):
    length = max(np.linalg.norm(np.roll(xyz, -1, axis=0) - xyz, axis=1))
    scales = np.tile([1.0] * 3 + [1 / length] * 3, len(xyz))
    if expanded:
        scales = np.r_[scales, [1 / length] * 2]
    h = scales[:, None] * k * scales
    r = modes(xyz, expanded) / scales[:, None]
    norm = np.linalg.norm(h, 2)
    assert norm > 0
    sym = np.linalg.norm(h - h.T, 2) / norm
    eig = np.linalg.eigvalsh((h + h.T) / 2)
    tol = limits["micro_null_relative"] * norm
    rigid = np.linalg.norm(h @ r, axis=0) / (norm * np.linalg.norm(r, axis=0))
    nzero = int(np.sum(abs(eig) <= tol))
    negative = int(np.sum(eig < -tol))
    return dict(
        length=length,
        norm2=norm,
        tolerance=tol,
        eigenvalues=eig,
        nullity=nzero,
        extra_null=nzero - 6,
        negative=negative,
        symmetry=sym,
        rigid_relative=rigid,
        rigid_max=rigid.max(),
        passed=bool(
            nzero == 6 and negative == 0 and rigid.max() <= limits["micro_rigid"] and sym <= limits["micro_symmetry"]
        ),
    )


def check_one(c, element_id, xyz, limits):
    from solveur.elements.shell.mitc4.material import ShellMaterial
    from solveur.elements.shell.mitc4.element import MITC4Element
    from solveur.elements.shell.mitc3 import Mitc3ShellElement

    mat = ShellMaterial(E=70e9, nu=0.3, t=c["t"], density=1.0)
    tri = len(xyz) == 3
    engine = (Mitc3ShellElement if tri else MITC4Element)(mat)
    frame, xy = engine.project_to_local_midplane(xyz)
    k = engine.stiffness(xyz)
    components = engine.stiffness_components(xyz)
    record = dict(
        case=c["id"],
        element=int(element_id),
        xyz=xyz,
        frame=frame,
        retained=inspect_matrix(k, xyz, limits),
        without_drilling=inspect_matrix(k - components["drilling"], xyz, limits),
        component_norms={key: np.linalg.norm(v, 2) for key, v in components.items()},
    )
    assert np.allclose(frame[2], [0.0, 0.0, 1.0], rtol=0, atol=1e-14)
    transform = engine.transform_dofs(frame)
    v = 1.0e-6 * np.sin((np.arange(len(k)) + 1) * 1.739)
    rec = Recovery(xyz, np.arange(len(xyz))[None, :], v.reshape(-1, 6), c["t"])
    if tri:
        ke = sum(engine._expanded_stiffness_components(xy, mat).values())
        _, p = engine._condensed_local_data(xy, mat)
        a = ke[:18, :18]
        b = ke[18:, :18]
        d = ke[18:, 18:]
        schur = a - b.T @ np.linalg.solve(d, b)
        k0 = transform.T @ schur @ transform
        local = p @ transform @ v
        locxyz = np.column_stack((xy, np.zeros(3)))
        record["expanded"] = inspect_matrix(ke, locxyz, limits, True)
        record["condensation"] = dict(
            schur_relative=inf(k0 - k) / inf(k),
            projection_relative=inf(p.T @ ke @ p - schur) / inf(schur),
            internal_eigenvalues=np.linalg.eigvalsh(d),
            stationarity=inf(ke[18:, :] @ local) / (inf(ke) * inf(local)),
            rotation_recovery_error=inf(frame[:2, :2] @ rec.internals[0] - local[18:]) / inf(local),
            energy_gap=abs(v @ k @ v - local @ ke @ local) / abs(v @ k @ v),
        )
        assert np.min(np.linalg.eigvalsh(d)) > 0.0
    fractions = np.zeros(4)
    for r, s, w in rule(tri, "operator"):
        point = rec.evaluate(r, s)
        fractions += point["det"][0] * w * point["energy"][0]
    direct = np.array([0.5 * v @ components[key] @ v for key in ("membrane", "bending", "shear", "drilling")])
    record.update(
        probe=v,
        energy_reconstructed=fractions,
        energy_operator=direct,
        component_gap_over_total=abs(fractions - direct) / direct.sum(),
        virtual_work_gap=abs(v @ k @ v - 2 * fractions.sum()) / abs(v @ k @ v),
        operator_sum_gap=inf(sum(components.values()) - k) / inf(k),
    )
    # A probe discrepancy calls the reconstruction into question, not the native formulation.
    assert record["virtual_work_gap"] < 1e-10 and max(record["component_gap_over_total"]) < 1e-10
    if tri:
        assert (
            max(
                record["condensation"][key]
                for key in (
                    "schur_relative",
                    "projection_relative",
                    "stationarity",
                    "rotation_recovery_error",
                    "energy_gap",
                )
            )
            < 1e-10
        )
    return record


def main(root):
    save(root / "micro-imports.json", verify_product(root))
    limits = load(HERE / "contract.json")["limits"]
    records = []
    for c in load(root / "preflight.json")["cases"]:
        with np.load(root / "models" / c["id"] / "preflight.npz") as arrays:
            xyz, conn = arrays["xyz"], arrays["conn"]
            n = 2 if c["family"] == "MITC3" else 1
            for j in (1, 2):
                start = n * (c["ny"] + j)
                for k in range(start, start + n):
                    records.append(check_one(c, k, xyz[conn[k]], limits))
    spectra = [r[k] for r in records for k in ("retained", "expanded") if k in r]
    summary = dict(
        representatives=len(records),
        spectra_stabilized=len(spectra),
        spectra_without_drilling=len(records),
        max_rigid=max(x["rigid_max"] for x in spectra),
        max_skew=max(x["symmetry"] for x in spectra),
        spectral_failures=sum(not x["passed"] for x in spectra),
        max_virtual_work=max(x["virtual_work_gap"] for x in records),
        max_rotation_recovery=max(x["condensation"]["rotation_recovery_error"] for x in records if "condensation" in x),
        global_calls=0,
    )
    save(root / "micro.json", dict(summary=summary, records=records))
    print(summary, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
