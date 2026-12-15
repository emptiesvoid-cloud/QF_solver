"""Independent state readback. Standard library + NumPy for NPZ decoding.

No QF, post.py, SciPy, global solve, model assembly or shared numerical oracle.
Exact integer dot products on a power-of-two grid. Ratios and norms rounded.
"""

import json
import math
from pathlib import Path
import sys
import numpy as np


def integers(values):
    parts = [float(x).as_integer_ratio() for x in values]
    exponent = max(b.bit_length() - 1 for _, b in parts)
    return [a << (exponent - b.bit_length() + 1) for a, b in parts], 1 << exponent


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
    peak = max(max(abs(applied[i]), abs(internal[i])) for i in free)
    residual = max(abs(internal[i] - applied[i]) for i in free)
    work = sum(a * b for a, b in zip(u, applied))
    stiffness = sum(a * b for a, b in zip(u, internal))
    work_error = abs(work - stiffness) / max(abs(work), abs(stiffness))
    reaction_error = max(abs((internal[i] - applied[i]) * z - r[i] * denominator) for i in fixed) / (denominator * z)
    # Derive the two indices from archived positions, not the case label.
    edge = [i for i, (x, y, _) in enumerate(xyz) if x == 25]
    pair = [min(edge, key=lambda i: sign * xyz[i][1]) for sign in (1, -1)]
    w = [1000 * u[mapping[i][2]] / s for i in pair]
    gap = [max(abs(1000 * u[mapping[i][2]] * 100 + 30202 * s) - 2 * s, 0) / (30202 * s) for i in pair]
    # A node is on a folded join iff the circumferential neighbours span >1 strip.
    neighbours = [set() for _ in xyz]
    vertical = [0.0] * len(xyz)
    area = []
    for face in faces:
        a, b, c = [xyz[i] for i in face[:3]]
        side = [math.dist(a, b), math.dist(a, c), math.dist(b, c)]
        # Orthogonal cylinder facets: two shortest lengths are the legs.
        h, d, _ = sorted(side)
        size = h * d * (1 if len(face) == 4 else 0.5)
        area.append(size)
        for i in face:
            neighbours[i].update(xyz[j][1] for j in face)
            vertical[i] -= 90 * size / len(face)
    load_error = max(abs(vertical[i] - f[idx[2]] / t) for i, idx in enumerate(mapping)) / max(map(abs, vertical))
    W = 90 * math.fsum(area)
    # Integer wrenches include translations, nodal couples and origin transport.
    coords, q = integers(v for point in xyz for v in point)
    force = [0] * 3
    moment = [0] * 3
    for i, idx in enumerate(mapping):
        v = [f[k] * z + r[k] * t for k in idx]
        for j in range(3):
            y = (j + 1) % 3
            wj = (j + 2) % 3
            force[j] += v[j]
            moment[j] += q * v[3 + j] + coords[3 * i + y] * v[wj] - coords[3 * i + wj] * v[y]
    fr = math.hypot(*(v / (t * z) for v in force)) / W
    mr = math.hypot(*(v / (t * z * q) for v in moment)) / (50 * W)
    raw = json.loads((folder / "native.json").read_text(encoding="utf-8"))
    statuses = [row["shell_recovery"]["status"] for row in raw["nodal_results"]]
    expected = ["defined" if len(k) == 2 else "non_coplanar" for k in neighbours]
    true_points = [raw["displacements"][k]["dofs"]["UZ"] == u[mapping[k][2]] / s for k in pair]
    return dict(
        observations=pair,
        uz_mm=w,
        distance=gap,
        point_pass=[e <= 0.01 for e in gap],
        integrated_area_m2=math.fsum(area),
        load_error=load_error,
        force=fr,
        moment=mr,
        free_peak=peak / denominator,
        residual_N=residual / denominator,
        residual=residual / peak,
        work_J=work / (s * denominator),
        work=work_error,
        reaction_error_N=reaction_error,
        reaction_error=reaction_error / max(map(abs, vertical)),
        defined=expected.count("defined"),
        non_coplanar=expected.count("non_coplanar"),
        status_vector_matches=expected == statuses,
        displacements_verified=all(true_points),
        exact_residual_numerator=str(residual),
        exact_denominator=str(denominator),
    )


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
