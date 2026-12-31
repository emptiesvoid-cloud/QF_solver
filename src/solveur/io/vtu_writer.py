"""VTU export for viewing solved models in ParaView."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, Iterable, cast

import numpy as np

from solveur.core.dofs import TRANSLATION_DOFS, DofManager
from solveur.core.model import FiniteElementModel
from solveur.mesh.wedge15 import has_prism, require_model


VTK_CELL_TYPES = {
    "BEAM2": 3,
    "MITC3": 5,
    "MITC4": 9,
    "TET4": 10,
    "HEX8": 12,
    "HEX8_EAS_EXPERIMENTAL": 12,
    "TET10": 24,
    "HEX20": 25,
    "WEDGE6": 13,
    "WEDGE15": 26,  # vtkQuadraticWedge, same corner and edge order
    "PYRAMID5": 14,
}

# VTK_QUADRATIC_HEXAHEDRON uses a different edge ordering from QF/Gmsh.
# Entries index the unchanged QF element connectivity in VTK node order.
_HEX20_VTK_ORDER = (0, 1, 2, 3, 4, 5, 6, 7, 8, 11, 13, 9, 16, 18, 19, 17, 10, 12, 14, 15)


class VtuResultWriter:
    """Write a minimal ASCII VTU unstructured grid for displacement results."""

    def write(self, result: object, model: FiniteElementModel, path: str | Path) -> None:
        if not hasattr(result, "displacements") or not hasattr(result, "dofs"):
            raise ValueError("VTU export requires a static displacement result.")
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        connectivity, offsets, cell_types = self._cells(model)
        encode = _prism_array if has_prism(model) else _array
        neo = (getattr(result, "solver", None) or {}).get("constitutive_law") == "compressible_neo_hookean"
        lines = (
                [
                    '<?xml version="1.0"?>',
                    '<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">',
                    "  <UnstructuredGrid>",
                    f'    <Piece NumberOfPoints="{model.node_count}" NumberOfCells="{len(model.elements)}">',
                    "      <Points>",
                    f'        <DataArray type="Float64" NumberOfComponents="3" format="ascii">{encode(model.nodes.ravel())}</DataArray>',
                    "      </Points>",
                    "      <Cells>",
                    f'        <DataArray type="Int32" Name="connectivity" format="ascii">{_array(connectivity)}</DataArray>',
                    f'        <DataArray type="Int32" Name="offsets" format="ascii">{_array(offsets)}</DataArray>',
                    f'        <DataArray type="UInt8" Name="types" format="ascii">{_array(cell_types)}</DataArray>',
                    "      </Cells>",
                    '      <PointData Vectors="Displacement">',
                    f'        <DataArray type="Float64" Name="Displacement" NumberOfComponents="3" format="ascii">{encode(_displacement_vectors(result, model))}</DataArray>',
                    f'        <DataArray type="Float64" Name="DisplacementMagnitude" format="ascii">{_array(_displacement_magnitudes(result, model))}</DataArray>',
                    *_nodal_stress_fields(result, model.node_count),
                    f'        <DataArray type="Float64" Name="ShellTopNodalVonMises" format="ascii">{_array(_nodal_scalar(result, model, "shell_top_von_mises"))}</DataArray>',
                    f'        <DataArray type="Float64" Name="ShellBottomNodalVonMises" format="ascii">{_array(_nodal_scalar(result, model, "shell_bottom_von_mises"))}</DataArray>',
                    *_shell_face_masks(result, model, nodal=True),
                    "      </PointData>",
                    '      <CellData Scalars="VonMises">',
                    *_prism_fields(result, model),
                    f'        <DataArray type="Int32" Name="ElementIndex" format="ascii">{_array(range(len(model.elements)))}</DataArray>',
                    f'        <DataArray type="Float64" Name="VonMises" format="ascii">{_array(_von_mises(result, model))}</DataArray>',
                    f'        <DataArray type="Int32" Name="HasVonMises" format="ascii">{_array(_has_von_mises(result, model))}</DataArray>',
                    f'        <DataArray type="Float64" Name="StressTrace" format="ascii">{_array(_cell_scalar(result, model, "stress_trace"))}</DataArray>',
                    f'        <DataArray type="Float64" Name="HydrostaticPressure" format="ascii">{_array(_cell_scalar(result, model, "hydrostatic_pressure"))}</DataArray>',
                    f'        <DataArray type="Float64" Name="PrincipalStress" NumberOfComponents="3" format="ascii">{_array(_cell_vector(result, model, "principal_stress", 3))}</DataArray>',
                    f'        <DataArray type="Float64" Name="PrincipalStrain" NumberOfComponents="3" format="ascii">{_array(_cell_vector(result, model, "principal_strain", 3))}</DataArray>',
                    *(
                        [
                            f'        <DataArray type="Int32" Name="ExperimentalFormulationFlag" format="ascii">{_array(_experimental_formulation_flags(result, model))}</DataArray>'
                        ]
                        if any(element.type == "HEX8_EAS_EXPERIMENTAL" for element in model.elements)
                        else []
                    ),
                    f'        <DataArray type="Float64" Name="ShellTopVonMises" format="ascii">{_array(_shell_face_scalar(result, model, "top", "von_mises"))}</DataArray>',
                    f'        <DataArray type="Float64" Name="ShellBottomVonMises" format="ascii">{_array(_shell_face_scalar(result, model, "bottom", "von_mises"))}</DataArray>',
                    *_shell_face_masks(result, model, nodal=False),
                    "      </CellData>",
                    "    </Piece>",
                    "  </UnstructuredGrid>",
                    "</VTKFile>",
                    "",
                ]
            )
        if neo:
            lines = [line for line in lines if 'Name="Shell' not in line]
            for key, name in (("stress", "CauchyStressPa"), ("strain", "GreenLagrangeEngineering")):
                values = _array(_cell_vector(result, model, key, 6))
                lines.insert(lines.index("      </CellData>"),
                             f'        <DataArray type="Float64" Name="{name}" NumberOfComponents="6" format="ascii">{values}</DataArray>')
        target.write_text("\n".join(lines), encoding="utf-8")

    @staticmethod
    def _cells(model: FiniteElementModel) -> tuple[list[int], list[int], list[int]]:
        require_model(model)
        connectivity: list[int] = []
        offsets: list[int] = []
        cell_types: list[int] = []
        offset = 0
        for element in model.elements:
            if element.type not in VTK_CELL_TYPES:
                raise ValueError(f"VTU export does not support element type {element.type!r}.")
            nodes = [int(node) for node in element.nodes]
            if element.type == "HEX20":
                if len(nodes) != len(_HEX20_VTK_ORDER):
                    raise ValueError("VTU HEX20 connectivity requires exactly 20 nodes.")
                nodes = [nodes[index] for index in _HEX20_VTK_ORDER]
            connectivity.extend(nodes)
            offset += len(nodes)
            offsets.append(offset)
            cell_types.append(VTK_CELL_TYPES[element.type])
        return connectivity, offsets, cell_types


def _prism_array(values: object) -> str:
    """Preserve binary64 round trips even for cells far from the origin."""
    array = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(array)):
        raise ValueError("WEDGE15 export requires finite data.")
    return " ".join(format(float(v), ".17g") for v in array.ravel())


def _prism_fields(result: object, model: FiniteElementModel) -> list[str]:
    if not has_prism(model):
        return []
    rows = getattr(result, "element_results", None)
    if not rows or len(rows) != len(model.elements):
        raise ValueError("WEDGE15 VTU requires full results, including cell averages.")
    if any(row.get("element") != i or row.get("type") != "WEDGE15" or
           row.get("location") != "integration_average" for i, row in enumerate(rows)):
        raise ValueError("WEDGE15 VTU: inconsistent cell identities or field locations.")
    fields = []
    for key, label in (("stress", "AverageStress"), ("strain", "AverageEngineeringStrain")):
        values = np.asarray([row[key] for row in rows], dtype=float)
        if values.shape != (len(rows), 6):
            raise ValueError(f"WEDGE15 VTU requires six {key} components per cell.")
        fields.append(
            f'        <DataArray type="Float64" Name="{label}" NumberOfComponents="6" '
            f'format="ascii">{_prism_array(values)}</DataArray>'
        )
    return fields


class _Displaced(Protocol):
    dofs: DofManager
    displacements: np.ndarray


def _displacement_vectors(result: object, model: FiniteElementModel) -> np.ndarray:
    state = cast(_Displaced, result)  # guarded by write()
    dofs = state.dofs
    values = np.asarray(state.displacements, dtype=float)
    vectors: np.ndarray = np.zeros((model.node_count, 3), dtype=float)
    for node in range(model.node_count):
        for component, dof in enumerate(TRANSLATION_DOFS):
            if dofs.has(node, dof):
                vectors[node, component] = values[dofs.index(node, dof)]
    return vectors.ravel()


def _displacement_magnitudes(result: object, model: FiniteElementModel) -> np.ndarray:
    return np.linalg.norm(_displacement_vectors(result, model).reshape((model.node_count, 3)), axis=1)


def _von_mises(result: object, model: FiniteElementModel) -> list[float]:
    values = _element_result_map(result)
    return [float(values.get(index, {}).get("von_mises", 0.0)) for index in range(len(model.elements))]


def _has_von_mises(result: object, model: FiniteElementModel) -> list[int]:
    values = _element_result_map(result)
    return [1 if "von_mises" in values.get(index, {}) else 0 for index in range(len(model.elements))]


def _cell_scalar(result: object, model: FiniteElementModel, key: str) -> list[float]:
    values = _element_result_map(result)
    return [float(values.get(index, {}).get(key, 0.0)) for index in range(len(model.elements))]


def _cell_vector(result: object, model: FiniteElementModel, key: str, size: int) -> list[float]:
    values = _element_result_map(result)
    output: list[float] = []
    for index in range(len(model.elements)):
        raw = values.get(index, {}).get(key, [])
        vector = [float(value) for value in raw[:size]] if isinstance(raw, list) else []
        vector.extend([0.0] * (size - len(vector)))
        output.extend(vector[:size])
    return output


def _shell_face_scalar(result: object, model: FiniteElementModel, face_name: str, key: str) -> list[float]:
    values = _element_result_map(result)
    output: list[float] = []
    for index in range(len(model.elements)):
        face_value = 0.0
        for face in values.get(index, {}).get("shell_faces", []):
            if face.get("face") == face_name:
                face_value = float(face.get(key, 0.0))
                break
        output.append(face_value)
    return output


def _shell_face_masks(result: object, model: FiniteElementModel, *, nodal: bool) -> list[str]:
    """Distinguish unavailable face scalars from physical zeros."""
    if not any(element.type in {"MITC3", "MITC4", "WEDGE15"} for element in model.elements):
        return []
    output = []
    rows = _nodal_result_map(result) if nodal else _element_result_map(result)
    for face in ("top", "bottom"):
        if nodal:
            name = f"HasShell{face.title()}NodalVonMises"
            mask = [int(f"shell_{face}_von_mises" in rows.get(node, {})) for node in range(model.node_count)]
        else:
            name = f"HasShell{face.title()}VonMises"
            mask = [
                int(
                    any(
                        item.get("face") == face and "von_mises" in item
                        for item in rows.get(index, {}).get("shell_faces", [])
                    )
                )
                for index in range(len(model.elements))
            ]
        output.append(f'        <DataArray type="UInt8" Name="{name}" format="ascii">{_array(mask)}</DataArray>')
    return output


def _nodal_scalar(result: object, model: FiniteElementModel, key: str) -> list[float]:
    mapped = _nodal_result_map(result)
    return [float(mapped.get(node, {}).get(key, 0.0)) for node in range(model.node_count)]


def _nodal_stress_fields(result: object, count: int) -> list[str]:
    """Pair every visual placeholder with its own availability bit."""
    rows: dict[int, dict[str, Any]] = {}
    for item in getattr(result, "nodal_results", []):
        node = item.get("node")
        if (isinstance(node, (bool, np.bool_)) or not isinstance(node, (int, np.integer))
                or not 0 <= node < count or int(node) in rows):
            raise ValueError("Invalid or duplicate VTU nodal result identifier.")
        rows[int(node)] = item

    fields = []
    for name, key, width in (
        ("NodalVonMises", "von_mises", 1),
        ("NodalStressTrace", "stress_trace", 1),
        ("NodalPrincipalStress", "principal_stress", 3),
    ):
        data = np.zeros((count, width))
        mask: np.ndarray = np.zeros(count, dtype=np.uint8)
        for node, row in rows.items():
            raw = row.get(key)
            if raw is None:
                continue
            if isinstance(raw, (tuple, list)) and any(isinstance(v, (bool, np.bool_)) for v in raw):
                raise ValueError(f"Invalid {key} at VTU node {node}.")
            values = np.asarray(raw)
            if (values.shape != (() if width == 1 else (width,))
                    or values.dtype.kind not in "iuf" or not np.isfinite(values).all()):
                raise ValueError(f"Invalid {key} at VTU node {node}.")
            data[node] = values
            if not np.isfinite(data[node]).all():
                raise ValueError(f"Unrepresentable {key} at VTU node {node}.")
            mask[node] = 1
        components = ' NumberOfComponents="3"' if width == 3 else ""
        fields.append(
            f'        <DataArray type="Float64" Name="{name}"{components} format="ascii">{_array(data.ravel())}</DataArray>'
        )
        fields.append(f'        <DataArray type="UInt8" Name="Has{name}" format="ascii">{_array(mask)}</DataArray>')
    return fields


def _element_result_map(result: object) -> dict[int, dict[str, Any]]:
    mapped: dict[int, dict[str, Any]] = {}
    for item in getattr(result, "element_results", []):
        if "element" in item:
            mapped[int(item["element"])] = item
    return mapped


def _experimental_formulation_flags(result: object, model: FiniteElementModel) -> list[int]:
    """Expose experimental element maturity in visualization output."""
    values = _element_result_map(result)
    return [int(values.get(index, {}).get("maturity") == "EXPERIMENTAL") for index in range(len(model.elements))]


def _nodal_result_map(result: object) -> dict[int, dict[str, Any]]:
    mapped: dict[int, dict[str, Any]] = {}
    for item in getattr(result, "nodal_results", []):
        if "node" in item:
            mapped[int(item["node"])] = item
    return mapped


def _array(values: Iterable[object]) -> str:
    array = np.asarray(list(values) if not isinstance(values, np.ndarray) else values)
    if array.size == 0:
        return ""
    if np.issubdtype(array.dtype, np.integer):
        return " ".join(str(int(value)) for value in array.ravel())
    return " ".join(f"{float(value):.12g}" for value in array.ravel())
