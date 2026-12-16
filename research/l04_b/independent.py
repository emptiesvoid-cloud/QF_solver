"""Second process: decode primary checkpoints and use a P2 monomial basis."""

import base64
import csv
from decimal import Decimal as D, localcontext
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def root(p):
    with localcontext() as ctx:
        ctx.prec = 78
        t = p * D(65863350)
        young = D(2100000000)
        lam = D("1.03")
        for _ in range(12):
            lam -= (lam**3 - lam - 2*t/young)/(3*lam**2 - 1)
        eps = (lam**2 - 1)/2
        pk2 = young * eps
        return {"p": p, "traction_pa": t, "stretch": lam, "ux_m": (lam-1)/10,
                "E_GL_xx": eps, "PK2_xx_pa": pk2, "PK1_xx_pa": lam*pk2,
                "Cauchy_xx_pa": lam*pk2, "reaction_x_n": -t/100,
                "energy_j": pk2*eps/2000,
                "continuous_work_j": young*(lam**4 - 2*lam**2 + 1)/8000}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metadata(path):
    with np.load(path, allow_pickle=False) as archive:
        raw = json.loads(str(archive["metadata_json"].item()))
    expected = raw.pop("checkpoint_metadata_digest")
    unsigned = json.dumps(raw, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert hashlib.sha256(unsigned).hexdigest() == expected
    fields = {key["value"]: value for key, value in raw["accepted_state"]["entries"]}
    stored = fields["displacement"]
    assert stored["type"] == "ndarray" and stored["shape"] == [81] and stored["dtype"] == "<f8"
    vector = np.frombuffer(base64.b64decode(stored["data_base64"], validate=True), dtype="<f8")
    return raw, vector.reshape(27, 3), float.fromhex(fields["load_factor"]["value"])


def vandermonde(p):
    x, y, z = np.asarray(p).T
    return np.array([np.ones_like(x), x, y, z, x*x, y*y, z*z, x*y, y*z, z*x]).T


def d_monomials(point):
    x, y, z = point
    return np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [2*x, 0, 0], [0, 2*y, 0],
                     [0, 0, 2*z], [y, x, 0], [0, z, y], [z, 0, x]])


def evaluate(coords, cells, u, export):
    forces = np.zeros_like(u)
    energy = 0.0
    coordinates = []
    point_mismatch = 0.0
    for cell, evidence in zip(cells, export, strict=True):
        x = coords[cell]
        center = x[:4].mean(axis=0)
        relative = x - center
        vdm = vandermonde(relative)
        coefficient = np.linalg.solve(vdm, u[cell])
        basis = np.linalg.inv(vdm)
        volume = np.linalg.det(x[1:4] - x[0])/6
        for corner, point in zip(relative[:4], evidence, strict=True):
            local = corner / np.sqrt(5)
            grad = d_monomials(local)
            f = np.eye(3) + coefficient.T @ grad
            green = (f.T @ f - np.eye(3)) / 2
            p = 2100000000 * (f @ green)
            energy += volume/4 * 1050000000 * np.sum(green*green)
            for row, node_id in zip(basis.T @ grad, cell, strict=True):
                forces[node_id] += (p @ row) * volume/4
            point_mismatch = max(point_mismatch, float(np.max(np.abs(f - point["deformation_gradient"]))))
            coordinates.append(center+local)
    return forces, energy, np.array(coordinates), point_mismatch


def review(bundle):
    native = bundle / "native"
    model = json.loads((bundle / "MODEL.json").read_bytes())
    raw = json.loads((native / "result.json").read_bytes())
    readback = json.loads((native / "readback.json").read_bytes())
    with (bundle / "ANALYTICAL_REFERENCE.csv").open(newline="", encoding="utf-8") as file:
        oracle = list(csv.DictReader(file))
    coords = np.array(model["nodes"])
    cells = [element["nodes"] for element in model["elements"]]
    fixed = np.zeros((27, 3), dtype=bool)
    axes = ["UX", "UY", "UZ"]
    for record in model["fixed_dofs"]:
        fixed[record["node"], [axes.index(axis) for axis in record["dofs"]]] = True
    counts = dict.fromkeys(range(27), 0)
    face = {i for i, x in enumerate(coords) if x[0] == 0.1}
    for cell in cells:
        on_face = face.intersection(cell)
        if len(on_face) == 6:
            for node in on_face.intersection(cell[4:]):
                counts[node] += 1
    assert sorted(c for c in counts.values() if c) == [1, 1, 1, 1, 2]
    load = np.zeros_like(coords)
    for node, count in counts.items():
        load[node, 0] = 65863350 * count / 600
    required = np.zeros_like(load)
    for entry in model["loads"]:
        required[entry["node"], 0] = entry["value"]
    assert np.array_equal(load, required) and load[:, 0].sum() == 658633.5
    results = []
    previous_u = np.zeros_like(coords)
    previous_p = trap = 0.0
    signatures = set()
    for i, (row, evidence, step) in enumerate(zip(oracle, readback, raw["solver"]["steps"], strict=True), 1):
        expected = root(D(i)/4)
        with localcontext() as ctx:
            ctx.prec = 78
            assert all(abs(D(row[key])-value) <= D("1e-67")*max(abs(value), 1)
                       for key, value in expected.items())
        path = native / f"accepted.step{i:08d}.npz"
        assert digest(path) == evidence["sha256"]
        record, u, p = metadata(path)
        assert record["completed_step"] == i and p == i/4 == step["load_factor"]
        signatures.add(record["model_signature"])
        assert np.array_equal(u.ravel(), evidence["displacement"])
        force, energy, xyz, fields_delta = evaluate(coords, cells, u, evidence["points"])
        expected_u = np.zeros_like(u)
        expected_u[:, 0] = coords[:, 0] * float(expected["stretch"] - 1)
        reaction = np.where(fixed, force-p*load, 0)
        balance = p*load+reaction
        moment_ref = np.cross(coords, balance).sum(axis=0)
        moment_current = np.cross(coords+u, balance).sum(axis=0)
        trap += np.sum((p+previous_p)/2 * load * (u-previous_u))
        previous_p, previous_u = p, u
        scale = -float(expected["reaction_x_n"])
        displacement_error = float(np.max(np.abs(u-expected_u))/float(expected["ux_m"]))
        energy_error = abs(energy/float(expected["energy_j"])-1)
        result = dict(step=i, checkpoint_sha256=digest(path),
                      displacement_error=displacement_error, force_reconstruction_error=float(
                          np.max(np.abs(force.ravel()-evidence["internal_force"]))/scale),
                      gradient_checkpoint_delta=fields_delta, energy_error=energy_error,
                      force_balance_relative=float(np.max(np.abs(balance.sum(axis=0)))/scale),
                      moment_ref_relative=float(np.max(np.abs(moment_ref))/(scale/10)),
                      moment_current_relative=float(np.max(np.abs(moment_current))/(scale/10)),
                      reaction_global_relative=abs(float(reaction[:, 0].sum())/scale+1),
                      trap_work_j=float(trap))
        assert max(result[key] for key in result if key.endswith(("_error", "_relative", "_delta"))) <= 1e-8
        results.append(result)
    assert len(signatures) == 1
    assert digest(native / "accepted.npz") == digest(path)
    public = np.array([point["coordinates"] for element in raw["element_results"]
                       for point in element["integration_points"]])
    assert public.shape == xyz.shape == (24, 3)
    coordinate_delta = float(np.max(np.abs(public-xyz)))
    primary = json.loads((bundle / "VERDICTS.json").read_bytes())
    assert abs(primary["native_gauss_coordinate_max_abs_m"]-coordinate_delta) < 1e-16
    assert primary["native_gauss_coordinates"] == "FAIL" and coordinate_delta > 0.03
    assert primary["benchmark"] == "PASS_NATIVE_NONLINEAR_AFFINE_BENCHMARK"
    return {"status": "PASS", "states": results, "native_gauss_coordinate_max_abs_m": coordinate_delta,
            "identity": {str(path.relative_to(bundle).as_posix()): digest(path)
                         for path in sorted(native.iterdir()) if path.is_file()}}


if __name__ == "__main__":
    bundle, output = map(Path, sys.argv[1:])
    record = review(bundle)
    output.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")
