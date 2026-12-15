"""Post-freeze release of data tables. Only reads finished files, no solver imports."""

import csv
import hashlib
import json
from pathlib import Path
import math
import sys

HERE = Path(__file__).resolve().parent
HOME, OUT = map(Path, sys.argv[1:3])
DATA = HERE / "data"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name, value):
    with (OUT / name).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)
        f.write("\n")


def chart(row):
    """Render a dot plot from the signed-off ratios, without clipping small values."""
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="524" viewBox="0 0 1000 524" role="img">',
        "<title>Rapport d’action par mouvement sur le premier MITC4 M1</title>",
        "<desc>Les trois rotations cartésiennes physiques échouent avec la matrice native. Le transport ramène leurs actions au niveau des translations.</desc>",
        '<rect width="1000" height="524" rx="8" fill="#f8fafc"/>',
        '<g font-family="Segoe UI, Arial, sans-serif" fill="#122b40">',
    ]

    def text(x, y, s, size=16, align="start", color="#122b40", weight=400):
        svg.append(
            f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" fill="{color}" font-weight="{weight}">{s}</text>'
        )

    def line(x, y, x1, y1, color="#d8e2eb", dash="none"):
        svg.append(
            f'<path d="M{x} {y} L{x1} {y1}" stroke="{color}" stroke-width="1.25" stroke-dasharray="{dash}"/>'
        )

    def axis(k):
        return 121 + 47 * (k + 18)

    def mark(x, y, tag):
        if tag == "N":
            svg.append(f'<circle cx="{x}" cy="{y}" r="5.6" fill="#b44124"/>')
        else:
            svg.append(f'<path d="M{x} {y - 7} l7 7 -7 7 -7 -7 Z" fill="#00756e"/>')

    text(32, 40, "M1 · Les rotations physiques distinguent les deux noyaux", 25, weight=650)
    text(32, 72, "Rapport d’action B4 au barycentre, échelle logarithmique", 17, color="#455f75")
    mark(704, 66, "N")
    text(720, 72, "Natif", 16)
    mark(815, 66, "C")
    text(831, 72, "Avec transport", 16)
    for k in range(-18, 0, 2):
        x = axis(k)
        line(x, 120, x, 450)
        text(x, 475, "10" + str(k).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")), 15, "middle")
    line(axis(-10), 119, axis(-10), 450, "#536d89", "6 5")
    text(axis(-10), 108, "Critère 10⁻¹⁰", 15, "middle", "#395374", 600)
    for i, mode in enumerate(("TX", "TY", "TZ", "RX", "RY", "RZ", "RN")):
        y = 144 + i * 46
        text(45, y + 6, mode, 16, weight=600)
        line(95, y, 943, y, "#e3eaf0")
        for tag, dy in (("N", -7), ("C", 7)):
            r = row[tag]["total"]["rigid"]["center_physical"][i]
            assert 1.0e-18 <= r <= 1.0e-1
            mark(round(axis(math.log10(r)), 3), y + dy, tag)
    text(
        32,
        508,
        "RN est la rotation autour de la normale du plan. Elle sert de contrôle supplémentaire.",
        15,
        color="#455f75",
    )
    svg += ["</g>", "</svg>"]
    (OUT / "modes.svg").write_text("\n".join(svg) + "\n", encoding="utf-8", newline="\n")


def main():
    checks = {}
    for name in ("witness", "study", "independent"):
        first = HOME / name
        second = HOME / (name + "-replay")
        assert sorted(f.name for f in first.iterdir()) == sorted(f.name for f in second.iterdir())
        for f in first.iterdir():
            public = (HERE if name == "witness" else DATA) / f.name
            assert digest(f) == digest(second / f.name) == digest(public)
            checks[public.relative_to(HERE).as_posix()] = digest(f)
    assert len(checks) == 26
    raw = read(DATA / "operators.json")
    indep = read(DATA / "independent.json")
    assert len(raw) == len(indep["errors"]) == 12 and indep["passed"]
    assert all(v["passed"] for v in raw.values()) and all(
        v["passed"] for v in read(DATA / "history.json").values()
    )
    assert read(DATA / "invariance.json")["passed"]
    with (DATA / "rigid.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 12 * 2 * 2 * 3 * 7
    target = [r for r in rows if r["operator"] == "C" and r["points"] == "physical"]
    parts = ("total", "membrane", "bending", "shear", "drilling")
    stats = {}
    for group in ("total", "all"):
        metrics = [row["C"][k] for row in raw.values() for k in (("total",) if group == "total" else parts)]
        stats[group] = {
            field: max(m[section][field] for m in metrics)
            for section, fields in (
                ("rigid", ("physical_max", "origin_change", "null_distance", "excess_identity")),
                ("spectral", ("symmetry", "condition_positive")),
                (
                    "probes",
                    ("force_P", "moment_PL", "dual_gap", "work_gap", "energy_relative", "transfer_PL", "shift_PL"),
                ),
            )
            for field in fields
        }
        stats[group]["min_eigen_ratio"] = min(
            min(m["spectral"]["eigenvalues"]) / max(m["spectral"]["eigenvalues"]) for m in metrics
        )
    stats["arbitrary"] = {
        k: max(v["arbitrary"][k] for v in raw.values()) for k in ("work", "moment_PL", "force_P")
    }
    stats["map_max"] = max(v["motion_map"] for v in raw.values())
    stats["partition_max"] = max(v["C"]["partition_gap"] for v in raw.values())
    stats["rigid_unit_raw_max"] = {
        k: max(abs(float(r[k])) for r in target)
        for k in ("F_P", "M_PL", "energy_J", "virtual_probe1_J", "action_ratio")
    }
    stats["independent"] = {k: max(v[k] for v in indep["errors"].values()) for k in indep["errors"]["M1"]}
    stats["rows"] = len(rows)
    stats["rigid_absolute_over_1e-8"] = {k: sum(abs(float(r[k])) > 1e-8 for r in target) for k in ("F_P", "M_PL")}
    stats["rigid_row_count"] = len(target)
    stats["exact_replays"] = checks
    write("readback.json", stats)
    chart(raw["M1"])
    sys.path.insert(0, str(HERE))
    from roundoff import read_roundoff

    write("roundoff.json", read_roundoff(HERE))
    print(len(checks), "files reproduced byte for byte,", len(rows), "mode rows")


if __name__ == "__main__":
    main()
