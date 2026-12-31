"""Small controlled source tree for V&V benchmark-import tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_cantilever_benchmark_source(root: Path) -> Path:
    """Write four tiny TET4 benchmark levels with a second-order error trend."""
    source = root / "BM-SOL-CANTILEVER-001"
    source.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for level, (size, error) in enumerate(((0.4, 0.16), (0.2, 0.04), (0.1, 0.01), (0.05, 0.0025)), start=1):
        prefix = f"tet4_h{level}"
        tip = -(1.0 - error)
        model = _model(level)
        _write_json(source / f"{prefix}.model.json", model)
        vectors = [(0.0, 0.0, tip * x / LENGTH) for x, _, _ in model["nodes"]]
        _write_json(source / f"{prefix}.json", _result(vectors))
        _write_tiny_vtu(source / f"{prefix}.vtu", model, vectors)
        rows.append(
            {
                "level": level,
                "mesh_size": size,
                "node_count": len(model["nodes"]),
                "element_count": len(model["elements"]),
                "tip_uz": tip,
                "relative_error": error,
                "free_relative_residual": 1.0e-12,
            }
        )
    _write_json(
        source / "benchmark_summary.json",
        {
            "benchmark": {"identifier": "BM-SOL-CANTILEVER-001"},
            "metrics": {"reference_tip_uz": -1.0, "tet4_h_convergence": rows},
        },
    )
    return source


def build_torsion_benchmark_source(root: Path) -> Path:
    """Write four tiny torsion levels with monotone first-order twist errors."""
    source = root / "BM-SOL-TET4-TORSION-001"
    source.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    reference_twist = 1.0
    for level, (size, error) in enumerate(((0.4, 0.16), (0.2, 0.08), (0.1, 0.04), (0.05, 0.02)), start=1):
        prefix = f"h{level}"
        model = _model(level)
        twist = reference_twist * (1.0 - error)
        _write_json(source / f"{prefix}.model.json", model)
        _write_json(source / f"{prefix}.json", {"status": "ok"})
        _write_json(source / f"{prefix}.setup.json", {"analysis": {"type": "linear_static"}})
        _write_gmsh(source / f"{prefix}.msh", model)
        vectors = [(0.0, -twist * x / LENGTH * z, twist * x / LENGTH * y) for x, y, z in model["nodes"]]
        _write_tiny_vtu(source / f"{prefix}.vtu", model, vectors)
        rows.append(
            {
                "level": level,
                "mesh_size": size,
                "node_count": len(model["nodes"]),
                "element_count": len(model["elements"]),
                "twist_angle": twist,
                "reference_twist_angle": reference_twist,
                "relative_twist_error": error,
                "relative_stress_l2_error": 0.8 * error**0.5,
                "applied_torque": 1000.0,
                "resultant_force_norm": 1.0e-12,
                "free_relative_residual": 1.0e-12,
            }
        )
    _write_json(
        source / "benchmark_summary.json",
        {
            "benchmark": {"identifier": "BM-SOL-TET4-TORSION-001"},
            "metrics": {
                "reference_twist_angle": reference_twist,
                "shear_modulus": 1.0,
                "polar_moment": 1.0,
                "torsion_h_convergence": rows,
            },
        },
    )
    return source


LENGTH = 0.4


def _model(level: int) -> dict[str, Any]:
    """Subdivide the same triangular bar along X. Here h is the axial step."""
    n = 2 ** (level - 1)
    section = ((0.0, 0.0), (0.1, 0.0), (0.0, 0.1))
    nodes = [[LENGTH * i / n, y, z] for i in range(n + 1) for y, z in section]
    elements = [
        {"type": "TET4", "nodes": [3 * i + j for j in tet], "material": "solid"}
        for i in range(n)
        for tet in ((0, 1, 2, 5), (0, 1, 5, 4), (0, 3, 4, 5))
    ]
    return {"nodes": nodes, "elements": elements}


def _write_gmsh(path: Path, model: dict[str, Any]) -> None:
    nodes, elements = model["nodes"], model["elements"]
    lines = ["$MeshFormat", "2.2 0 8", "$EndMeshFormat", "$Nodes", str(len(nodes))]
    lines.extend(f"{i} {x} {y} {z}" for i, (x, y, z) in enumerate(nodes, 1))
    lines.extend(("$EndNodes", "$Elements", str(len(elements))))
    for index, cell in enumerate(elements, 1):
        ids = " ".join(str(node + 1) for node in cell["nodes"])
        lines.append(f"{index} 4 0 {ids}")
    path.write_text("\n".join([*lines, "$EndElements", ""]), encoding="utf-8")


def _write_tiny_vtu(
    path: Path, model: dict[str, Any], vectors: list[tuple[float, float, float]]
) -> None:
    nodes, elements = model["nodes"], model["elements"]
    coordinates = " ".join(str(x) for node in nodes for x in node)
    displacement = " ".join(str(x) for vector in vectors for x in vector)
    cells = " ".join(str(i) for item in elements for i in item["nodes"])
    offsets = " ".join(str(4 * i) for i in range(1, len(elements) + 1))
    types = " ".join("10" for _ in elements)
    path.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian"><UnstructuredGrid>'
        f'<Piece NumberOfPoints="{len(nodes)}" NumberOfCells="{len(elements)}">'
        '<Points><DataArray type="Float64" NumberOfComponents="3" format="ascii">'
        f'{coordinates}</DataArray></Points>'
        '<PointData><DataArray type="Float64" Name="Displacement" NumberOfComponents="3" format="ascii">'
        f'{displacement}</DataArray></PointData>'
        f'<Cells><DataArray type="Int32" Name="connectivity" format="ascii">{cells}</DataArray>'
        f'<DataArray type="Int32" Name="offsets" format="ascii">{offsets}</DataArray>'
        f'<DataArray type="UInt8" Name="types" format="ascii">{types}</DataArray></Cells>'
        '</Piece></UnstructuredGrid></VTKFile>\n',
        encoding="utf-8",
    )


def _result(vectors: list[tuple[float, float, float]]) -> dict[str, Any]:
    return {
        "ndof": 3 * len(vectors),
        "displacements": [
            {"node": i, "dofs": {"UX": ux, "UY": uy, "UZ": uz}}
            for i, (ux, uy, uz) in enumerate(vectors)
        ],
    }


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")
