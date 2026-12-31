"""CSV exports for solved finite element results."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np

from solveur.core.dofs import DOF_ORDER, TRANSLATION_DOFS
from solveur.core.model import FiniteElementModel
from solveur.core.result_serialization import safe_legacy_history, max_signature_component


class CsvResultWriter:
    """Write tabular result and audit data for spreadsheets or scripts."""

    def write(self, result: object, directory: str | Path, model: FiniteElementModel | None = None) -> dict[str, Path]:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        written = {"element_results": target / "element_results.csv"}
        if hasattr(result, "displacements"):
            written["nodal_displacements"] = target / "nodal_displacements.csv"
            self._write_nodal_displacements(result, written["nodal_displacements"], model)
        self._write_table(getattr(result, "element_results", []), written["element_results"])
        payload = result.to_dict() if hasattr(result, "to_dict") else {}
        time_history = payload.get("time_history", payload.get("solver", {}).get("time_history", []))
        if time_history:
            dofs = getattr(result, "dofs", None)
            if dofs is None:
                raise ValueError("CSV history export requires its DOF map.")
            time_history = safe_legacy_history(dofs, list(time_history))
        if time_history:
            written["time_history"] = target / "time_history.csv"
            self._write_table(time_history, written["time_history"])
        if hasattr(result, "to_dict"):
            from solveur.core.analyses.residual_flexibility_results import ResidualFlexibilityHarmonicResult
            from solveur.core.results import _reduced_complex_nodal_state

            signature = getattr(result, "dof_signature", None)
            dofs = getattr(result, "dofs", None)
            if dofs is not None:
                signature = tuple((int(node), tuple(names)) for node, names in sorted(dofs.node_dofs.items()))
            if isinstance(result, ResidualFlexibilityHarmonicResult):
                signature = result.wp05_result.dof_signature
                frequency_response = [
                    {"index": i, "frequency_hz": float(frequency), "omega_rad_s": float(2 * np.pi * frequency),
                     "max_displacement_amplitude": max_signature_component(signature, response),
                     "max_rotation_amplitude": max_signature_component(signature, response, rotation=True),
                     "displacements": _reduced_complex_nodal_state(signature, response)}
                    for i, (frequency, response) in enumerate(zip(result.frequencies_hz, result.responses, strict=True))
                ]
            else:
                frequency_response = payload.get("frequency_response", [])
            if frequency_response:
                written["frequency_response"] = target / "frequency_response.csv"
                self._write_table(_frequency_rows(frequency_response, signature), written["frequency_response"])
        nodal_results = getattr(result, "nodal_results", [])
        if nodal_results:
            written["nodal_results"] = target / "nodal_results.csv"
            self._write_table(nodal_results, written["nodal_results"])
        audit = getattr(result, "audit", None)
        if audit is not None:
            audit_data = audit.to_dict()
            written["audit_checks"] = target / "audit_checks.csv"
            self._write_table(audit_data.get("checks", []), written["audit_checks"])
            if audit_data.get("post_results"):
                written["post_results"] = target / "post_results.csv"
                self._write_table(audit_data["post_results"], written["post_results"])
        return written

    @staticmethod
    def _write_nodal_displacements(result: object, path: Path, model: FiniteElementModel | None) -> None:
        dofs = getattr(result, "dofs", None)
        displacements = getattr(result, "displacements", None)
        if dofs is None or displacements is None:
            raise ValueError("CSV displacement export requires a static displacement result.")
        values = np.asarray(displacements, dtype=float)
        rows: list[dict[str, Any]] = []
        for node, names in sorted(dofs.node_dofs.items()):
            row: dict[str, Any] = {"node": int(node)}
            if model is not None:
                x, y, z = model.nodes[int(node)]
                row.update({"x": float(x), "y": float(y), "z": float(z)})
            for dof in DOF_ORDER:
                row[dof] = float(values[dofs.index(node, dof)]) if dof in names else ""
            translation = [float(row[dof]) for dof in TRANSLATION_DOFS if row.get(dof) != ""]
            row["translation_magnitude"] = float(np.linalg.norm(translation)) if translation else 0.0
            rows.append(row)
        CsvResultWriter._write_table(rows, path)

    @staticmethod
    def _write_table(rows: list[dict[str, Any]], path: Path) -> None:
        flattened = [_flatten_row(row) for row in rows]
        columns: list[str] = []
        for row in flattened:
            for key in row:
                if key not in columns:
                    columns.append(key)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(flattened)


def _flatten_row(row: dict[str, Any]) -> dict[str, Any]:
    flattened: dict[str, Any] = {}
    for key, value in row.items():
        _flatten_value(str(key), value, flattened)
    return flattened


def _flatten_value(prefix: str, value: Any, output: dict[str, Any]) -> None:
    if isinstance(value, dict):
        for subkey, subvalue in value.items():
            _flatten_value(f"{prefix}_{subkey}", subvalue, output)
        return
    if isinstance(value, (list, tuple)):
        if all(isinstance(item, (int, float, str, bool)) or item is None for item in value):
            for index, item in enumerate(value):
                output[f"{prefix}_{index}"] = item
        else:
            output[prefix] = json.dumps(value)
        return
    output[prefix] = value


def _frequency_rows(response: list[dict[str, Any]], signature: tuple[tuple[int, tuple[str, ...]], ...] | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    expected = None if signature is None else {(node, name) for node, names in signature for name in names}
    if signature is not None and expected is not None and (len(expected) != sum(len(names) for _, names in signature) or any(name not in DOF_ORDER for _, name in expected)):
        raise ValueError("Frequency response has an invalid DOF signature.")
    for item in response:
        amplitudes: dict[tuple[int, str], float] = {}
        entries = []
        for node in item.get("displacements", []):
            for name, values in node.get("dofs", {}).items():
                key = (node["node"], name)
                if name not in DOF_ORDER or key in amplitudes or (expected is not None and key not in expected):
                    raise ValueError("Frequency response contains an unknown or duplicate DOF.")
                if any(key in values for key in ("node", "dof", "index", "frequency_hz", "omega_rad_s", "max_displacement_amplitude", "max_rotation_amplitude")):
                    raise ValueError("Frequency response contains conflicting reserved fields.")
                value = float(values["amplitude"])
                if not np.isfinite(value) or value < 0:
                    raise ValueError("Frequency amplitudes must be finite and non-negative.")
                if "real" in values and "imag" in values and not np.isclose(value, abs(complex(values["real"], values["imag"])), rtol=1e-14, atol=0):
                    raise ValueError("Frequency amplitude contradicts its complex components.")
                amplitudes[key] = value
                entries.append((node["node"], name, values))
        complete = expected is not None and set(amplitudes) == expected
        max_translation = max((v for (_, n), v in amplitudes.items() if n in TRANSLATION_DOFS), default=0.0) if complete else None
        max_rotation = max((v for (_, n), v in amplitudes.items() if n in DOF_ORDER[3:]), default=0.0) if complete else None
        if complete and "max_rotation_amplitude" in item:
            for field, actual in (("max_displacement_amplitude", max_translation), ("max_rotation_amplitude", max_rotation)):
                if actual is None or not np.isclose(float(item[field]), actual, rtol=1e-14, atol=0):
                    raise ValueError("Frequency aggregate contradicts its component amplitudes.")
        base = {
            "index": item["index"],
            "frequency_hz": item["frequency_hz"],
            "omega_rad_s": item["omega_rad_s"],
            "max_displacement_amplitude": max_translation,
            "max_rotation_amplitude": max_rotation,
        }
        for node, dof, values in entries:
            rows.append({"node": node, "dof": dof, **base, **{key: values[key] for key in ("real", "imag", "amplitude", "phase_degrees") if key in values}})
    return rows
