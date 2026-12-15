"""Independent state readback. Standard library + NumPy for NPZ decoding.

No QF, post.py, SciPy, global solve, model assembly or shared numerical oracle.
Exact integer dot products on a power-of-two grid. Ratios and norms rounded.
"""

from fractions import Fraction as Q
import json
import math
from pathlib import Path
import sys
import numpy as np


def integers(values):
    parts = [float(x).as_integer_ratio() for x in values]
    exponent = max(b.bit_length() - 1 for _, b in parts)
    return [a << (exponent - b.bit_length() + 1) for a, b in parts], 1 << exponent


def primary_review(folder, xyz, faces, idx, raw):
    family, level, axis = folder.name.split("-")
    nx, ny = {"M1": (24, 2), "M2": (48, 4)}[level]
    deck = json.loads((folder.parent / "models" / folder.name / "model.json").read_text())
    refs = json.loads(Path(__file__).with_name("references.json").read_text())
    source = {
        "S4": [175686, 542727],
        "S3": [175938, 542666],
        "STRI3": [175092, 539922],
        "S4R5": [175410, 541627],
        "MacNeal_Harder": [175400, 542400],
    }
    for k, row in source.items():
        ref = refs["historical_in"] if k == "MacNeal_Harder" else refs["table10"][k]
        assert [Q(v) * 100000000 for v in ref[:2]] == row
    inch = Q(127, 5000)
    width = inch * Q(11, 10)
    length = inch * 12
    load = Q(45359237, 10**8) * Q(980665, 100000)
    shell = deck["materials"]["shell"]
    assert abs(shell["E"] / float(load * 29000000 / inch**2) - 1) < 1e-14
    assert shell["t"] == float(inch * Q(8, 25)) and shell["nu"] == 0.22
    assert (len(xyz), len(faces)) == ((nx + 1) * (ny + 1), nx * ny * (2 if family == "MITC3" else 1))
    errors = []
    for node, v in enumerate(xyz):
        row, col = divmod(node, ny + 1)
        radius = float(width * (Q(col, ny) - Q(1, 2)))
        theta = math.radians(90 * row / nx)
        errors.append(math.dist(v, [float(length * row / nx), radius * math.cos(theta), radius * math.sin(theta)]))
    assert max(errors) < 1e-14 and np.array_equal(xyz, np.asarray(deck["nodes"]))
    assert [face["nodes"] for face in deck["elements"]] == faces
    assert sorted(k for row in idx[: ny + 1] for k in row) == list(range(6 * (ny + 1)))
    # All vertices incident at a node must lie in one plane. Use a union SVD,
    # independent of the product frame and of the normal test in preflight.
    cells = [set() for _ in xyz]
    indices = [[] for _ in xyz]
    for e, face in enumerate(faces):
        for i in face:
            cells[i].update(face)
            indices[i].append(e)
    expected = []
    observed = []
    masks = True
    for i, union in enumerate(cells):
        a = np.array([xyz[j] for j in sorted(union)]) - xyz[i]
        sv = np.linalg.svd(a, compute_uv=False)
        expected.append("defined" if sv[-1] <= 1e-10 * sv[0] else "non_coplanar")
        item = raw["nodal_results"][i]
        meta = item["shell_recovery"]
        observed.append(meta["status"])
        if item["node"] != i or meta["contributing_element_count"] != len(indices[i]):
            masks = False
        for field in ("membrane_strain", "curvature", "shear_strain", "shell_bottom_von_mises", "shell_top_von_mises"):
            masks &= (field in item) == (expected[-1] == "defined")
        if expected[-1] != "defined":
            masks &= meta.get("element_indices") == indices[i] and "axes" not in meta
    tip = min(range(len(xyz)), key=lambda j: math.dist(xyz[j], [float(length), 0.0, 0.0]))
    return (
        dict(
            max_coordinate_gap=max(errors),
            defined=expected.count("defined"),
            non_coplanar=expected.count("non_coplanar"),
            status_vector_matches=expected == observed,
            mask_ok=masks,
            tip=tip,
        ),
        source,
        length,
        load,
        ny,
        axis,
    )


def check(folder):
    with np.load(folder / "primary.npz") as p:
        xyz = p["xyz"].tolist()
        u, s = integers(p["u"])
        f, t = integers(p["f"])
        r, z = integers(p["reactions"])
        fixed = set(p["fixed"].tolist())
        mapping = p["dofs"].tolist()
        faces = p["conn"].tolist()
    with np.load(folder / "K.npz") as m:
        assert m["format"].item() == b"csr"
        values, matrix_scale = integers(m["data"])
        cols, ptr = m["indices"].tolist(), m["indptr"].tolist()
    denominator = matrix_scale * s
    assert denominator % t == 0
    applied = [x * (denominator // t) for x in f]
    internal = [sum(values[j] * u[cols[j]] for j in range(ptr[i], ptr[i + 1])) for i in range(len(u))]
    free = [j for j in range(len(u)) if j not in fixed]

    raw = json.loads((folder / "native.json").read_text(encoding="utf-8"))
    report, refs, L, P, ny, axis = primary_review(folder, xyz, faces, mapping, raw)
    assert set(sum(mapping[: ny + 1], [])) == fixed
    assert not any(u[i] for i in fixed) and not any(r[i] for i in free)
    j = 1 if axis == "FY" else 2
    tip = report["tip"]
    observed = Q(u[mapping[tip][j]], s)
    assert observed == Q(raw["displacements"][tip]["dofs"]["U" + axis[-1]])
    refs = {k: Q(v[j - 1], 100000000) * Q(127, 5000) for k, v in refs.items()}
    distance = max(0, abs(2 * observed - refs["S3"] - refs["S4"]) - abs(refs["S3"] - refs["S4"])) / (
        refs["S3"] + refs["S4"]
    )

    def scaled(i, x):
        return abs(x) * (1250 if i in rotations else 381)

    rotations = {i for row in mapping for i in row[3:]}
    peak = max(scaled(i, max(abs(applied[i]), abs(internal[i]))) for i in free)
    residual = max(scaled(i, internal[i] - applied[i]) for i in free)
    work = sum(a * b for a, b in zip(u, applied))
    stiffness = sum(a * b for a, b in zip(u, internal))
    work_error = abs(work - stiffness) / max(abs(work), abs(stiffness))
    reaction_error = max(scaled(i, (internal[i] - applied[i]) * z - r[i] * denominator) for i in fixed) / (
        denominator * z * 381 * float(P)
    )
    # End weights from one composite trapezoid for the complete straight line.
    end = [i for i, v in enumerate(xyz) if v[0] == float(L)]
    assert len(end) == ny + 1
    expected = [Q(0)] * len(f)
    for k, i in enumerate(end):
        expected[mapping[i][j]] = P / (2 * ny) if k in (0, ny) else P / ny
    err = max(abs(Q(a, t) - b) for a, b in zip(f, expected)) / (P / ny)

    def wrench(vector, div):
        forces = [Q(0)] * 3
        moments = [Q(0)] * 3
        for coord, row in zip(xyz, mapping):
            x, y, z0 = map(Q, coord)
            fx, fy, fz, mx, my, mz = [Q(vector[i], div) for i in row]
            forces = [v + d for v, d in zip(forces, (fx, fy, fz))]
            moments = [
                v + d for v, d in zip(moments, (mx + y * fz - z0 * fy, my + z0 * fx - x * fz, mz + x * fy - y * fx))
            ]
        return forces + moments

    exact = [Q(0)] * 6
    exact[j] = P
    exact[6 - j] = P * L * (1 if j == 1 else -1)
    actual = wrench(f, t)
    loads = [float(v - h) for v, h in zip(actual, exact)]
    closure = [float(v + h) for v, h in zip(actual, wrench(r, z))]
    result = dict(
        **report,
        tip_m=float(observed),
        distance=float(distance),
        raw_errors={k: float((observed - v) / v) for k, v in refs.items()},
        residual=residual / peak,
        work=work_error,
        work_J=work / (s * denominator),
        force=math.hypot(*closure[:3]) / float(P),
        moment=math.hypot(*closure[3:]) / float(P * L),
        reaction=reaction_error,
        nodal=float(err),
        applied_force=math.hypot(*loads[:3]) / float(P),
        applied_moment=math.hypot(*loads[3:]) / float(P * L),
        residual_integer=str(residual),
        reference_integer=str(peak),
        energy_J=stiffness / (2 * s * denominator),
    )
    if (folder / "elements.npz").is_file():
        with np.load(folder / "elements.npz") as blocks:
            energies = {}
            # Independent orientation taken from the public element export.
            local = []
            for e, face in enumerate(faces):
                frame = raw["element_results"][e]["local_frame"]
                local.append(
                    [
                        math.fsum((u[k] / s) * v for k, v in zip(mapping[i][start : start + 3], direction))
                        for i in face
                        for start in (0, 3)
                        for direction in frame
                    ]
                )
            for name in ("membrane", "bending", "shear", "drilling"):
                if name in blocks:
                    energies[name] = math.fsum(
                        0.5 * math.fsum(a * b * c for a, row in zip(d, matrix) for b, c in zip(row, d))
                        for d, matrix in zip(local, blocks[name].tolist())
                    )
            result["components"] = energies
    return result


def review(root):
    return {
        folder.name: check(folder)
        for folder in sorted(root.glob("MITC*-*"))
        if (folder / "native.json").is_file()
        and (folder / "primary.npz").is_file()
        and json.loads((folder / "api.json").read_text())["state"] == "RETURNED"
    }


if __name__ == "__main__":
    with Path(sys.argv[2]).open("x", encoding="utf-8", newline="\n") as out:
        json.dump(review(Path(sys.argv[1])), out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")
