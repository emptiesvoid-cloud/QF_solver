"""Replay the compact WP13 golden numerical set through V&V harness v2."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

import numpy as np  # noqa: E402

from solveur.api import solve_model  # noqa: E402
from solveur.compatibility import CompatibilityError  # noqa: E402
from solveur.core.model import FiniteElementModel  # noqa: E402
from solveur.verification.j2_material import J2MaterialVerificationCampaign  # noqa: E402
from solveur.verification.v2 import (  # noqa: E402
    ExecutionOutput,
    VnvRunner,
    canonical_json_bytes,
    VnvExecutionError,
    VnvSchemaError,
    load_json_strict,
    replay_case,
)
from solveur.verification.wedge6_modal import modal_metrics  # noqa: E402

if __package__:
    from .wp_catalogue_contracts import bound_cases
else:
    from wp_catalogue_contracts import bound_cases


CASE_PATH = ROOT / "qualification/0_2_7/golden/cases.json"
HISTORICAL_OUTPUT = CASE_PATH.with_name("evidence.json")
DEFAULT_OUTPUT = ROOT / "output" / "wp13" / "golden-evidence.json"


def _solid_model(element_type: str) -> FiniteElementModel:
    if element_type == "TET4":
        nodes = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
        fixed = (0, 2, 3)
    elif element_type == "TET10":
        corners = np.asarray([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
        edges = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
        nodes = np.vstack([corners, [(corners[a] + corners[b]) / 2.0 for a, b in edges]]).tolist()
        fixed = (0, 2, 3, 6, 7, 9)
    elif element_type == "HEX8":
        nodes = [
            [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
            [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1],
        ]
        fixed = (0, 3, 4, 7)
    elif element_type == "HEX20":
        corners = np.asarray(
            [
                [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
                [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1],
            ],
            dtype=float,
        )
        edges = (
            (0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3),
            (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7),
        )
        nodes = np.vstack([corners, [(corners[a] + corners[b]) / 2.0 for a, b in edges]]).tolist()
        fixed = (0, 3, 4, 7, 9, 10, 15, 17)
    else:
        raise ValueError(f"Unsupported golden solid {element_type!r}.")
    return FiniteElementModel.from_raw(
        nodes=nodes,
        elements=[{"type": element_type, "nodes": list(range(len(nodes))), "material": "solid"}],
        materials={"solid": {"type": "isotropic_3d", "E": 210.0e9, "nu": 0.3, "density": 7800.0}},
        fixed_dofs=[{"node": node, "dofs": ["UX", "UY", "UZ"]} for node in fixed],
        loads=[{"node": 1, "dof": "UX", "value": 1000.0}],
    )


def _wedge_static_model() -> FiniteElementModel:
    nodes = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1]]
    return FiniteElementModel.from_raw(
        nodes=nodes,
        elements=[{"type": "WEDGE6", "nodes": list(range(6)), "material": "solid"}],
        materials={"solid": {"type": "isotropic_3d", "E": 210.0e9, "nu": 0.3, "density": 7800.0}},
        fixed_dofs=[{"node": node, "dofs": ["UX", "UY", "UZ"]} for node in range(3)],
        loads=[{"node": node, "dof": "UZ", "value": 1.0 / 3.0} for node in (3, 4, 5)],
    )


def _buckling_model() -> FiniteElementModel:
    return FiniteElementModel.from_raw(
        nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
        elements=[{"type": "TET4", "nodes": [0, 1, 2, 3], "material": "solid"}],
        materials={"solid": {"type": "isotropic_3d", "E": 1000.0, "nu": 0.3}},
        fixed_dofs=[{"node": node, "dofs": ["UX", "UY", "UZ"]} for node in (0, 2, 3)],
        loads=[{"node": 1, "dof": "UX", "value": -1.0}],
        analysis={"type": "linear_buckling", "load_increments": 4, "maximum_factor": 100.0},
    )


def _canonical_eigenvalue(value: float) -> float:
    """Remove harmless eigensolver ulps from the persisted golden record."""

    return round(float(value), 12)


def _unknown_element_model() -> FiniteElementModel:
    return FiniteElementModel.from_raw(
        # Exercise the unsupported descriptor without a repeated node or an inverted cell.
        nodes=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.5, 0.5, 1]],
        elements=[{"type": "PYRAMID5", "nodes": [0, 1, 2, 3, 4], "material": "solid"}],
        materials={"solid": {"type": "isotropic_3d", "E": 1.0, "nu": 0.3}},
    )


def _static_observables(element_type: str) -> dict[str, Any]:
    prism = element_type == "WEDGE6"
    model = _wedge_static_model() if prism else _solid_model(element_type)
    result = solve_model(model, enforce_policy=False)
    equilibrium = result.audit.equilibrium
    u = np.asarray(result.displacements, dtype=float)
    load = np.array([0., 0., 1.] if prism else [1000., 0., 0.])
    reactions = np.asarray(equilibrium["reaction_resultant"], dtype=float)
    energy = float(equilibrium["secant_internal_energy"])
    work = float(equilibrium["external_work_at_final_load"])
    if (reactions.shape != (3,) or not np.isfinite(reactions).all()
            or np.linalg.norm(reactions + load) > 1e-12 * np.linalg.norm(load)
            or not (np.isfinite(energy) and energy > 0 and np.isfinite(work) and work > 0)
            or abs(2.0 * energy - work) > 1e-12 * work or not np.linalg.norm(u) > 0):
        raise ValueError("Inconsistent static balance or work.")
    return {
        "status": str(result.status),
        "displacement_norm": float(np.linalg.norm(u)),
        "reaction_resultant": reactions.tolist(),
        "strain_energy": energy,
        "free_relative_residual": float(equilibrium["free_relative_residual"]),
        "finite": bool(np.isfinite(u).all()),
    }


def _j2_limits(*, external: bool) -> dict[str, tuple[str, float]]:
    """Named acceptance checks from the J2 material-point protocol, in MPa and strain."""
    upper, lower = "maximum", "minimum"
    limits = {
        f"consistent tangent - {state}": (upper, 1.0e-6)
        for state in ("elastic uniaxial", "plastic uniaxial", "plastic multiaxial",
                      "perfect plasticity", "plastic from committed state")
    }
    for path in ("isotropic hardening cycle", "perfect plasticity", "non-proportional cycle", "hydrostatic loading"):
        limits[f"{path} - yield consistency"] = upper, 1.0e-12
        limits[f"{path} - nonnegative dissipation"] = upper, 1.0e-12
        limits[f"{path} - monotone equivalent plastic strain"] = upper, 1.0e-14
        limits[f"{path} - previous state immutability"] = upper, 0.0
    limits.update({
        "elastic unloading preserves plastic strain": (upper, 1.0e-14),
        "reloading resumes plastic flow": (lower, 1.0e-12),
        "perfect plasticity yield plateau": (upper, 1.0e-12),
        "non-proportional path activates plasticity": (lower, 1.0e-12),
        "hydrostatic loading - no plastic strain": (upper, 1.0e-14),
        "hydrostatic loading - zero deviatoric stress": (upper, 1.0e-10),
        "uniaxial bilinear analytical strain": (upper, 1.0e-10),
        "uniaxial stress boundary condition": (upper, 1.0e-10),
    })
    if external:
        limits["Abaqus published monotonic plastic strain"] = upper, 5.0e-7
    return limits


def _j2_has_reference(case) -> bool:
    return any(ref["logical_role"] == "optional_external_comparison"
               for ref in case.execution_identity["reference_files"])


def _check_j2(checks, *, external: bool) -> None:
    limits = _j2_limits(external=external)
    if len(checks) != len(limits) or {c["name"] for c in checks} != set(limits):
        raise ValueError("Incomplete J2 material-point checks.")
    for check in checks:
        direction, threshold = limits[check["name"]]
        value = check["value"]
        if (check["status"] != "PASS" or check["limit"] != threshold or not np.isfinite(value)
                or (value > threshold if direction == "maximum" else value < threshold)):
            raise ValueError(f"Unverified J2 criterion {check['name']}.")


def _native_observations(case) -> ExecutionOutput:
    case_id = case.case_id
    if case_id.startswith("WP13-STATIC-"):
        return ExecutionOutput(_static_observables(case.element))
    if case_id == "WP13-WEDGE6-STATIC":
        return ExecutionOutput(_static_observables("WEDGE6"))
    if case_id == "WP13-WEDGE6-MODAL":
        metrics = modal_metrics(1)
        if (metrics["modal_validation_status"] != "PASS_CERTIFIED"
                or not metrics["positive_frequencies"] or not metrics["finite_frequencies"]
                or not metrics["deterministic_frequencies"] or metrics["frequency_count"] != 6):
            raise ValueError("Incomplete or inconsistent WEDGE6 modal result.")
        return ExecutionOutput(
            {
                "status": metrics["status"],
                "first_frequency_hz": metrics["frequencies_hz"][0],
                "max_relative_residual": metrics["max_relative_residual"],
                "finite_modes": metrics["finite_modes"],
                "deterministic_modes": metrics["deterministic_modes"],
            }
        )
    if case_id == "WP13-J2-SMALL-STRAIN":
        with TemporaryDirectory(prefix="qf-wp13-j2-") as directory:
            summary = J2MaterialVerificationCampaign(directory).run()
        checks = summary["checks"]
        external = summary["external_correlations"]["abaqus_published"]
        available = _j2_has_reference(case)
        if available != (external["execution_status"] != "not_available_in_checkout"):
            raise ValueError("J2 reference availability changed.")
        _check_j2(checks, external=available)
        return ExecutionOutput(
            {
                "status": summary["status"],
                "check_count": len(summary["checks"]),
                "all_checks_pass": all(check["status"] == "PASS" for check in summary["checks"]),
            }
        )
    if case_id == "WP13-BUCKLING-BOUNDED":
        result = solve_model(_buckling_model(), enforce_policy=False)
        factor = float(result.solver["critical_factor"])
        residual = float(result.solver["critical_mode_residual_relative"])
        bracket = result.solver["critical_bracket"]
        if not (0.0 < factor <= 100.0 and 0.0 <= residual <= case.oracle.tolerance
                and 0.0 <= bracket["lower"] <= factor <= bracket["upper"] <= 100.0
                and abs(factor - 63.814916650176) <= 1.0e-4 * 63.814916650176):
            raise ValueError("Unrounded buckling factor or residual outside the declared domain.")
        return ExecutionOutput(
            {
                "status": str(result.status),
                "critical_factor": _canonical_eigenvalue(result.solver["critical_factor"]),
                "critical_mode_residual_relative": _canonical_eigenvalue(result.solver["critical_mode_residual_relative"]),
                "finite": bool(np.isfinite(result.solver["critical_factor"])),
            }
        )
    if case_id == "WP13-PREFLIGHT-UNKNOWN-ELEMENT":
        model = _unknown_element_model()
        try:
            solve_model(model, enforce_policy=False)
        except CompatibilityError as exc:
            rejection = exc.result
            if (rejection.reason != "UNKNOWN_ELEMENT" or rejection.status != "UNSUPPORTED_ROUTE"
                    or rejection.analysis != "linear_static" or rejection.element_family is not None):
                raise
            raise VnvExecutionError(stage="descriptor_preflight", reason=rejection.reason,
                                    error_code=rejection.reason) from exc
        raise RuntimeError("UNKNOWN_ELEMENT was not raised.")
    raise ValueError(f"Unsupported WP13 golden case {case_id!r}.")


def _execute(case) -> ExecutionOutput:
    result = _native_observations(case)
    values = result.observables
    if set(values) != set(case.observables):
        raise ValueError("Incomplete WP13 observable set.")
    expected_status = "PASS_INTERNAL" if case.analysis == "material_point" else "PASS"
    if values["status"] != expected_status:
        raise ValueError("The WP13 computation did not complete successfully.")
    for key in ("finite", "finite_modes", "deterministic_modes", "all_checks_pass"):
        if key in values and values[key] is not True:
            raise ValueError(f"Unresolved WP13 diagnostic: {key}.")
    if case.oracle.comparison_rule == "absolute" and not values[case.oracle.observable] >= 0.0:
        raise ValueError("Invalid WP13 residual norm.")
    return result


def _source_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def run(output: Path = DEFAULT_OUTPUT) -> dict[str, int]:
    if output.exists() or output.resolve() == HISTORICAL_OUTPUT.resolve():
        raise ValueError("Preserve historical evidence. Supply a separate output path.")
    cases = bound_cases(CASE_PATH)
    source_sha = _source_sha()
    runner = VnvRunner(
        source_sha=source_sha,
        environment={"runner": "run_wp13_golden", "catalog": CASE_PATH.name, "tier": "T1"},
    )
    evidence = []
    for case in cases:
        row = runner.run(case, _execute)
        evidence.append(row.to_dict())
        if row.verdict != ("EXPECTED_FAILURE_PASS" if case.expected_failure else "PASS"):
            break
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(canonical_json_bytes(evidence))
    counts = {verdict: sum(item["verdict"] == verdict for item in evidence) for verdict in sorted({item["verdict"] for item in evidence})}
    print(f"WP13 golden evidence written to {output}: {counts}")
    return counts


def replay(output: Path = DEFAULT_OUTPUT) -> dict[str, int]:
    cases = {case.case_id: case for case in bound_cases(CASE_PATH)}
    records = load_json_strict(output)
    if not isinstance(records, list) or [item["case_id"] for item in records] != list(cases):
        raise VnvSchemaError("WP13 evidence must contain the complete ordered catalogue exactly once.")
    source_sha = _source_sha()
    outcomes: dict[str, int] = {"PASS": 0, "MISMATCH": 0}
    for record in records:
        case = cases[record["case_id"]]
        ok, status, _ = replay_case(case, _execute, record, source_sha=source_sha)
        if ok and status == "PASS":
            outcomes["PASS"] += 1
        else:
            outcomes["MISMATCH"] += 1
            print(f"Replay mismatch for {case.case_id}: {status}")
            break
    print(f"WP13 golden replay: {outcomes}")
    return outcomes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--replay", action="store_true", help="Replay evidence generated on the same source SHA.")
    args = parser.parse_args()
    result = replay(args.output) if args.replay else run(args.output)
    expected = {"PASS": 9, "MISMATCH": 0} if args.replay else {"PASS": 8, "EXPECTED_FAILURE_PASS": 1}
    return 0 if result == expected else 1


if __name__ == "__main__":
    raise SystemExit(main())
