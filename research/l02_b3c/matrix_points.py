"""Local readback only: use installed shear rows and recovery at stiffness points."""

import numpy as np
from diagnostic import EXACT2, T, inf, sq
from mechanics import mv


def operator_check(x, c, u, F, folder, out):
    from solveur.elements.shell.mitc3 import Mitc3ShellElement
    from solveur.elements.shell.mitc4.material import ShellMaterial

    mat = ShellMaterial(E=70e9, nu=0.30, t=T, density=1.0)
    el = Mitc3ShellElement(mat)
    assert el.tying_distance == 1e-4 and mat.drilling_scale == 1e-4 and mat.shear_factor == 5 / 6
    frame = []
    groups = {}
    for i, coords in enumerate(x[c]):
        R, xy = el.project_to_local_midplane(coords)
        frame.append(R)
        groups.setdefault(xy.tobytes(), []).append(i)
    frame = np.array(frame)
    assert inf(frame[:, 2] - [0, 0, 1]) < 1e-13
    n = len(c)
    points = el.gauss_points
    assert len(points) == 7
    q = np.zeros((n, len(points), 2))
    internal = np.zeros((n, 2))
    op_energy = 0.0
    # Cache only identical local coordinate bytes. Each element uses its own frame and DOFs.
    for raw, ids in groups.items():
        local = np.frombuffer(raw, dtype=float).reshape(3, 2)
        components, P = el._condensed_local_data(local, mat)
        Bs = [el.strain_matrices_local(local, r, z).shear for r, z, _ in points]
        for j in ids:
            R = frame[j]
            retained = el.transform_dofs(R) @ u[c[j]].ravel()
            expanded = P @ retained
            internal[j] = R[:2, :2].T @ expanded[-2:]
            op_energy += 0.5 * retained @ components["shear"] @ retained
            for k, B in enumerate(Bs):
                q[j, k] = R[:2, :2].T @ (mat.shear_matrix @ (B @ expanded))
    qedge = np.stack([F.shear(r, z)[0] for r, z, _ in points], axis=1)
    w = F.area[:, None] * np.array([2 * wt for _, _, wt in points])

    def norm(z):
        return np.sqrt((w * sq(z)).sum() / EXACT2)

    opUs = (w * sq(q)).sum() / (2 * F.S)
    pos = np.stack([np.array([1 - r - z, r, z]) @ F.x for r, z, _ in points], axis=1)
    from mechanics import oracle

    Q = oracle(pos, F.D, F.S)[3]
    assert points[0][:2] == (1 / 3, 1 / 3)
    with np.load(folder / "native-fields.npz") as native:
        assert np.array_equal(native["indices"], np.arange(n))
        assert inf(native["frame"] - frame) < 1e-13 and inf(native["points"][:, :2] - pos[:, 0]) < 1e-13
        assert inf(native["natural"] - 1 / 3) < 1e-13
        qnative = mv(frame[:, :2, :2].transpose(0, 2, 1), native["Q"])
        assert inf(native["gamma"] * F.S - native["Q"]) < 1e-12

    def central(z):
        return np.sqrt(F.area @ sq(z) / EXACT2)

    q12 = F.S * (F.g + F.delta * 0.5)
    ri = np.c_[-F.internal[:, 1], F.internal[:, 0]]
    np.savez_compressed(
        out / "operator.npz",
        Q_stiffness=q,
        Q_edges=qedge,
        weight=w,
        position=pos,
        native_centres=qnative,
        internal_matrix=internal,
        points=points,
    )
    return dict(
        count=n * 7,
        geometries=len(groups),
        stiffness_vs_edges=norm(q - qedge),
        native_vs_edges=central(qnative - q12),
        native_vs_stiffness=central(qnative - q[:, 0]),
        internal_relative=np.linalg.norm(internal - ri) / np.linalg.norm(ri),
        stiffness_error=norm(q - Q),
        centre_error=central(qnative - Q[:, 0]),
        Us=opUs,
        projected_matrix_Us=op_energy,
        projected_matrix_relative=abs(op_energy / opUs - 1),
        max_point_gap=np.sqrt(sq(q - qedge)).max(),
    )
