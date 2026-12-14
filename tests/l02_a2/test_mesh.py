"""No-FEM checks for common nominal geometry and distributed loading."""

import importlib.util
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("l02_a2_mesh", ROOT / "research/l02_a2/mesh.py")
mesh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mesh)


def test_exact_traction_weights_and_wrench():
    expected = {
        1: [Fraction(1, 2)] * 2,
        2: [Fraction(1, 3)] * 3,
        4: [Fraction(5, 24), Fraction(1, 4), Fraction(1, 12), Fraction(1, 4), Fraction(5, 24)],
    }
    for intervals, weights in expected.items():
        assert mesh.hat_weights(intervals) == weights
    for shape in mesh.MESHES:
        data = mesh.build_mesh(*shape)
        coordinates = data["coordinates"]
        tip = data["tip"]
        assert sum(weight for _, weight in tip) == 1
        force = data["total_force_N"]
        # Moment produced by a vertical force about the global origin.
        mx = sum(coordinates[node][1] * force * weight for node, weight in tip)
        my = sum(-coordinates[node][0] * force * weight for node, weight in tip)
        assert mx == force / 2
        assert my == -20 * force


def test_pair_partition_and_historical_meshes():
    for nx, ny, nz in mesh.MESHES:
        data = mesh.build_mesh(nx, ny, nz)
        assert len(data["coordinates"]) == (nx + 1) * (ny + 1) * (nz + 1)
        assert len(data["cells"]) == nx * ny * nz
        assert len(data["pairs"]) * 2 == len(data["cells"])
        assert len(data["fixed"]) == (ny + 1) * (nz + 1)
        for pair, a, b in zip(data["pairs"], data["cells"][::2], data["cells"][1::2]):
            assert len(set(pair)) == 12
            assert set(a) | set(b) == set(pair)
            assert len(set(a) & set(b)) == 4
        if (ny, nz) == (2, 2) and nx in (4, 16):
            file = "j7_4.json" if nx == 4 else "hex8_16.json"
            historical = json.loads((ROOT / "research/l02_a1/models" / file).read_bytes())
            assert [list(cell) for cell in data["cells"]] == [cell["nodes"] for cell in historical["elements"]]
            gap = max(
                abs(value - Fraction.from_float(stored))
                for xyz, old_xyz in zip(data["coordinates"], historical["nodes"])
                for value, stored in zip(xyz, old_xyz)
            )
            assert gap < Fraction(4, 10**18)
