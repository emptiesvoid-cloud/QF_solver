"""Inventory archived L01 warnings and recalculate restart residuals without FEM."""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/l01/evidence"
CASES = ("tet4_uniaxial", "tet10_vertex", "mitc4_membrane", "tet4_modal", "tet4_modal_three", "tet4_newmark")


def load(relative):
    path = EVIDENCE / relative
    stored = path.read_bytes()
    raw = gzip.decompress(stored) if path.suffix == ".gz" else stored
    return json.loads(raw), {"path": relative.as_posix(), "stored_sha256": hashlib.sha256(stored).hexdigest(),
                             "primary_sha256": hashlib.sha256(raw).hexdigest()}


def item(relative, restart):
    data, identity = load(relative)
    audit = data["audit"]
    result = {"input": identity, "status": data["status"], "run_verdict": data["run_verdict"],
              "qualification_warnings": data["qualification_summary"]["warnings"],
              "audit_non_pass_checks": [check for check in audit["checks"] if check["status"] != "PASS"],
              "traceability": audit["qualification"]["traceability"]}
    if restart:
        # Unit tetrahedron, one free UX: K=E(1-nu)/(6(1+nu)(1-2nu)), M=rho/60.
        e, nu, rho = 210e9, 0.3, 7800.0
        stiffness = e * (1 - nu) / (6 * (1 + nu) * (1 - 2 * nu))
        mass = rho / 60
        def vertex(field):
            rows = {row["node"]: row["dofs"] for row in data[field]}
            if len(rows) != len(data[field]):
                raise ValueError("duplicate node")
            value = float(rows[1]["UX"])
            if not math.isfinite(value):
                raise ValueError("non-finite result")
            return value
        ku, ma = stiffness * vertex("displacements"), mass * vertex("accelerations")
        residual = math.fsum((ku, ma))
        vectors = {vector["name"]: vector for vector in audit["vectors"]}
        if len(vectors) != len(audit["vectors"]) or audit["boundary"]["free_indices"] != [3]:
            raise ValueError("unexpected dynamic audit vector or free DOF identity")
        def component(name):
            entries = vectors[name]["nonzero_entries"]
            by_index = {entry["index"]: float(entry["value"]) for entry in entries}
            if len(by_index) != len(entries) or not all(math.isfinite(value) for value in by_index.values()):
                raise ValueError("invalid dynamic audit vector")
            return by_index.get(3, 0.0)
        internal = component("final_internal_force")
        inertial = component("final_inertial_force")
        damping = component("final_damping_force")
        external = component("final_external_load")
        assembled_residual = math.fsum((internal, inertial, damping, -external))
        reported_residual = component("dynamic_residual")
        if assembled_residual != reported_residual:
            raise ValueError("serialized dynamic forces do not reproduce the serialized residual")
        result["independent_dynamic_equilibrium"] = {
            "stiffness_times_displacement_n": ku, "mass_times_acceleration_n": ma,
            "residual_n": residual, "load_reference_floor_n": 1.0,
            "audit_reported_free_relative_residual": audit["equilibrium"]["free_relative_residual"],
            "serialized_internal_force_n": internal, "serialized_inertial_force_n": inertial,
            "serialized_damping_force_n": damping, "serialized_external_load_n": external,
            "serialized_force_residual_n": assembled_residual,
            "assembled_minus_analytical_residual_n": assembled_residual - residual,
            "residual_over_internal_force": abs(residual) / max(abs(ku), abs(ma)),
            "audit_pass_limit": 1e-8, "audit_warning_limit": 1e-6,
        }
    return result


def main():
    first = {"tet4_uniaxial": Path("tet4-wheel-pilot-20261214/result.json")}
    first.update({case: Path("five-wheel-witnesses-20261214") / case / "result.json" for case in CASES[1:]})
    first.update({f"restart_{name}": Path("restart-wheel-20261214") / f"{name}-result.json.gz"
                  for name in ("continuous", "resumed")})
    second = {case: Path("remeasured-wheel-20261214") / case / "result.json.gz" for case in CASES}
    second.update({f"restart_{name}": Path("remeasured-wheel-20261214/tet4_restart") / f"{name}-result.json.gz"
                   for name in ("continuous", "resumed")})
    report = {"schema": "qf-l01-warning-primary-inventory-v1", "kind": "archive_reread_no_fem",
              "series": {name: {case: item(path, case.startswith("restart_")) for case, path in paths.items()}
                         for name, paths in (("initial", first), ("remeasured", second))}}
    json.dump(report, sys.stdout, indent=2, sort_keys=True, allow_nan=False)
    print()


if __name__ == "__main__":
    main()
