"""Separate table and graphic review. No import of any plotting or solver module."""

import csv
import json
from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET
import numpy as np


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def close(x, y, tol=1.0e-12):
    assert math.isclose(x, y, abs_tol=tol, rel_tol=1.0e-10), (x, y)


def verify(root):
    summary = root / "summary"
    checked = load(root / "crosscheck.json")
    record = load(summary / "results.json")
    with (summary / "results.csv").open("r", encoding="utf-8", newline="") as stream:
        values = list(csv.DictReader(stream))
    dist = ET.parse(summary / "distances.svg")
    mesh = ET.parse(summary / "deformed.svg")
    markers = {e.get("id"): e for e in dist.iter() if e.get("id")}
    polygons = {e.get("id"): e for e in mesh.iter() if e.get("id")}
    top = max([1.25] + [125 * d["distance"] for d in checked.values()])
    assert len(record["cells"]) == len(values) == 8
    seen = {}
    poly_count = 0
    for row, text in zip(record["cells"], values):
        key = row["id"]
        assert key == text["id"]
        for col, val in row.items():
            assert text[col] == ("" if val is None else str(val)), (key, col, val, text[col])
        if key not in checked:
            assert row["state"] != "RETURNED"
            continue
        data = checked[key]
        family, level, axis = key.split("-")
        n = 1 if level == "M1" else 2
        expected_dofs = (6 * (24 * n + 1) * (2 * n + 1), 6 * 24 * n * (2 * n + 1))
        assert (row["total"], row["free"]) == expected_dofs
        close(row["displacement_um"], 1.0e6 * data["tip_m"])
        close(row["distance"], data["distance"])
        assert row["accuracy"] == ("DIAGNOSTIC" if n == 1 else ("PASS" if data["distance"] <= 0.01 else "FAIL"))
        assert row["defined"] == data["defined"] and row["non_coplanar"] == data["non_coplanar"]
        assert row["tip"] == data["tip"]
        for k, r in data["raw_errors"].items():
            close(row["relative_" + k], r)
        for k, r in data.get("components", {}).items():
            close(row["U_" + k + "_J"], r, abs(data["energy_J"]) * 1e-8)
        close(row["U_J"], data["energy_J"], abs(data["energy_J"]) * 1e-8)
        for k in ("residual", "force", "moment", "work"):
            close(row["dyadic_" + k], data[k])
        for column, name in enumerate(("total", "free")):
            marker = markers[key + "-" + name]
            if family == "MITC4":
                px, py = float(marker.get("x")) + 4, float(marker.get("y")) + 4
            else:
                px, py = float(marker.get("cx")), float(marker.get("cy"))
            close(px, 153 + 520 * column + 266 * (n - 1))
            close(py, 354 + 326 * (axis == "FZ") - 20600 * data["distance"] / top, 1e-6)
        with np.load(root / key / "primary.npz") as p:
            x = p["xyz"]
            dofs = p["dofs"]
            disp = p["u"][dofs[:, :3]]
            assert np.allclose(disp[data["tip"]] * 1.0e6, [row[f"U{d}_um"] for d in "XYZ"], rtol=1.0e-12, atol=1.0e-12)
            deformed = x + disp * 120
            px = 76 + 520 * (axis == "FZ")
            py = 171 + 173 * (2 * (n - 1) + (family == "MITC4"))
            view = deformed @ np.array([[1220, 100], [549, 550], [0, -920]]) + np.array([px, py])
            for i, face in enumerate(p["conn"]):
                polygon = polygons[key + "-" + str(i)]
                coords = np.array([list(map(float, v.split(","))) for v in polygon.get("points").split()])
                assert np.max(abs(view[face] - coords)) <= 5.01e-6
                poly_count += 1
            seen[key] = dict(nodes=len(x), elements=len(p["conn"]), status="PASS")
    assert len(markers) == 2 * len(seen) and poly_count == len(polygons)
    for k, item in record["comparisons"].items():
        if "relative_reciprocity" in item:
            y, z = [dict(np.load(root / (k + "-" + d) / "primary.npz")) for d in ("FY", "FZ")]
            for lhs, rhs, name in [(y, z, "FY_dot_uZ_J"), (z, y, "FZ_dot_uY_J")]:
                close(item[name], math.fsum(a * b for a, b in zip(lhs["f"], rhs["u"])), 1.0e-16)
        else:
            a, b = [dict(np.load(root / (family + "-" + k) / "primary.npz")) for family in ("MITC3", "MITC4")]
            assert np.array_equal(a["f"], b["f"]) and np.array_equal(a["xyz"], b["xyz"])
    return dict(
        cells=seen,
        verified_rows=len(values),
        verified_markers=len(markers),
        verified_polygons=poly_count,
        global_solves=0,
        review="PASS",
    )


if __name__ == "__main__":
    report = verify(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, indent=2, sort_keys=True)
        out.write("\n")
    print(report)
