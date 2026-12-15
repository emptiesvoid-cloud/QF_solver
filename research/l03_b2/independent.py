"""Second offline process: scalar Lamé formula and contractions in the archived B1 basis."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CASES, FORCE, HERE, read, save, write_csv


def transpose(matrix):
    return list(zip(*matrix))


def matvec(matrix, vector):
    return [math.fsum(a * b for a, b in zip(row, vector, strict=True)) for row in matrix]


def norm(values):
    return math.hypot(*values)


def rotate(basis, transformation):
    return transpose([matvec(basis, column) for column in transpose(transformation)])


def run(study, output):
    b1 = read(study / "evidence/b1/MODAL_BASIS.json")
    inputs = read(study / "FREQUENCIES.json")
    model = read(study / "TET4_HARMONIC.json")
    criteria = read(study / "CRITERIA.json")
    solid = model["materials"]["solid"]
    E, nu = solid["E"], solid["nu"]
    mu = E / (2 * (1 + nu))
    lame = E * nu / ((1 + nu) * (1 - 2 * nu))
    stiffness = [(lame + 2 * mu) / 6, mu / 6, mu / 6]
    mass = solid["density"] / 60
    basis = b1["mass_normalized_vectors_free"]
    expected = [stiffness[i] / mass for i in (1, 2, 0)]
    assert [row["case"] for row in inputs] == [label for label, _, _ in CASES]
    assert all(abs(mass * dot - (i == j)) < 1e-12
               for i, a in enumerate(transpose(basis)) for j, b in enumerate(transpose(basis))
               for dot in [math.fsum(x*y for x, y in zip(a, b))])
    force_norm = norm(FORCE)
    transformations = [
        ("reference", [[1, 0, 0], [0, 1, 0], [0, 0, 1]]),
        ("signs", [[-1, 0, 0], [0, 1, 0], [0, 0, -1]]),
        ("permutation_YZ", [[0, 1, 0], [1, 0, 0], [0, 0, 1]]),
    ]
    for degree in (37, 113):
        c, s = math.cos(math.radians(degree)), math.sin(math.radians(degree))
        transformations.append((f"rotation_{degree}", [[c, -s, 0], [s, c, 0], [0, 0, 1]]))
    rows, invariance = [], []
    for item in inputs:
        omega_sq = (2 * math.pi * item["input_hz"])**2
        impedance = [k - omega_sq * mass for k in stiffness]
        axes = [f / z for f, z in zip(FORCE, impedance)]
        modal_impedance = [value - omega_sq for value in expected]
        force = matvec(transpose(basis), FORCE)
        q = [f / z for f, z in zip(force, modal_impedance)]
        full = matvec(basis, q)
        assert norm([u - v for u, v in zip(axes, full)]) / norm(axes) <= criteria["oracle_agreement_relative"]
        rows.append(dict(case=item["case"], axis_response_m=axes, archived_modal_response_m=full,
                         archived_modal_force=force, archived_modal_coordinates=q))
        for kind, O in transformations:
            modes = rotate(basis, O)
            gt = matvec(transpose(modes), FORCE)
            qt = [f / z for f, z in zip(gt, modal_impedance)]
            transformed = matvec(modes, qt)
            truncated = matvec(modes, [qt[0], 0, qt[2]])
            differences = norm([u-v for u,v in zip(full, transformed)]) / norm(full)
            residual = norm([z*u-f for z, u, f in zip(impedance, transformed, FORCE)]) / force_norm
            gerror = norm([x-y for x, y in zip(gt, matvec(transpose(O), force))]) / norm(force)
            qerror = norm([x-y for x, y in zip(qt, matvec(transpose(O), q))]) / norm(q)
            assert max(differences, residual, gerror, qerror) <= criteria["modal_invariance_relative"]
            invariance.append(dict(case=item["case"], transformation=kind, g1=gt[0], g2=gt[1], g3=gt[2],
                                   q1=qt[0], q2=qt[1], q3=qt[2], uX=transformed[0], uY=transformed[1],
                                   uZ=transformed[2], relative_full_difference=differences,
                                   residual_load_normalized=residual, force_covariance_relative=gerror,
                                   q_covariance_relative=qerror, truncated_X=truncated[0], truncated_Y=truncated[1],
                                   truncated_Z=truncated[2], truncated_full_error_relative=
                                   norm([u-v for u,v in zip(truncated, full)]) / norm(full)))
        a, b = invariance[-len(transformations)], invariance[2-len(transformations)]
        assert a["transformation"] == "reference" and b["transformation"] == "permutation_YZ"
        assert math.hypot(a["truncated_Y"] - b["truncated_Y"], a["truncated_Z"] - b["truncated_Z"]) > 0
    save(output / "INDEPENDENT_SWEEP.json", rows)
    write_csv(output / "MODAL_INVARIANCE.csv", invariance)


if __name__ == "__main__":
    run(HERE, HERE)
