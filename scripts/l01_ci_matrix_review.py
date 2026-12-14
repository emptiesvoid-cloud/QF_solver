"""Independently review L01 primary outputs and compare installed-wheel cells."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

import l01_ci_manifest as registration

ROOT = Path(__file__).resolve().parents[1]
LIMIT, DT, TIME_LIMIT = 1e-8, 2e-5, 1e-14
E, NU, RHO, FORCE, U0 = 210e9, 0.3, 7800.0, 1000.0, 1e-4
LAME = E * NU / ((1 + NU) * (1 - 2 * NU))
MU = E / (2 * (1 + NU))
MODULUS = LAME + 2 * MU
K, MASS = MODULUS / 6, RHO / 60
OMEGA, ENERGY = math.sqrt(K / MASS), K * U0**2 / 2
SCALES = {"displacement": U0, "velocity": U0 * OMEGA, "acceleration": U0 * OMEGA**2,
          "total_energy": ENERGY}


def finite(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError("a finite numeric primary value is required")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non-finite primary value")
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"non-finite JSON: {value}")))


def verify_output_hashes(directory, expected):
    receipt = directory / "receipt.json"
    files = {path.relative_to(directory).as_posix(): registration.sha(path)
             for path in directory.rglob("*") if path.is_file() and path != receipt}
    if files != expected:
        raise ValueError("case primary output or log hash differs")


def load_review(name):
    path = ROOT / "tests/l01" / f"review_{name}_primary.py"
    spec = importlib.util.spec_from_file_location(f"l01_independent_{name}", path)
    if spec is None or spec.loader is None:
        raise ValueError("cannot load independent primary reviewer")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add_nodal(features, data, scale):
    seen = set()
    for row in data["displacements"]:
        node = row["node"]
        if type(node) is not int or node in seen:
            raise ValueError("invalid or duplicate nodal identifier")
        seen.add(node)
        for dof, value in row["dofs"].items():
            features[f"displacement/{node}/{dof}"] = finite(value) / scale


def features(case, data):
    """Produce signed dimensionless primary quantities fixed before the CI run."""
    if data.get("status") != "PASS":
        raise ValueError("primary numerical status is not PASS")
    values = {}
    if case in ("tet4_uniaxial", "tet10_vertex", "mitc4_membrane"):
        scale = {"tet4_uniaxial": FORCE / K, "tet10_vertex": 10 * FORCE / MODULUS,
                 "mitc4_membrane": 0.02}[case]
        add_nodal(values, data, scale)
        seen = set()
        for row in data["audit"]["equilibrium"]["reactions"]:
            key = row["node"], row["dof"]
            if key in seen:
                raise ValueError("duplicate reaction")
            seen.add(key)
            values[f"reaction/{key[0]}/{key[1]}"] = finite(row["value"]) / (2 if case == "mitc4_membrane" else FORCE)
        element = data["element_results"][0]
        if case == "tet4_uniaxial":
            for name, norm in (("strain", scale), ("stress", FORCE * 6)):
                for index, value in enumerate(element[name]):
                    values[f"{name}/{index}"] = finite(value) / norm
        elif case == "tet10_vertex":
            for point in element["integration_points"]:
                for name, norm in (("strain", scale), ("stress", MODULUS * scale)):
                    for index, value in enumerate(point[name]):
                        key = f"point/{point['index']}/{name}/{index}"
                        if key in values:
                            raise ValueError("duplicate integration point")
                        values[key] = finite(value) / norm
        else:
            for name, norm in (("membrane_strain", 0.02), ("membrane_force", 2)):
                for index, value in enumerate(element[name]):
                    values[f"{name}/{index}"] = finite(value) / norm
    elif case in ("tet4_modal", "tet4_modal_three"):
        modes = data["modes"]
        if len(modes) != (1 if case == "tet4_modal" else 3):
            raise ValueError("unexpected mode count")
        vectors = []
        for index, mode in enumerate(modes):
            values[f"frequency/{index}"] = finite(mode["frequency_hz"]) / (OMEGA / (2 * math.pi))
            values[f"eigenvalue/{index}"] = finite(mode["eigenvalue"]) / (OMEGA**2)
            rows = {r["node"]: r["dofs"] for r in mode["shape"]}
            if len(rows) != len(mode["shape"]) or 1 not in rows:
                raise ValueError("invalid modal nodes")
            dofs = ("UX",) if case == "tet4_modal" else ("UX", "UY", "UZ")
            vectors.append([finite(rows[1][name]) for name in dofs])
        for i, left in enumerate(vectors):
            for j, right in enumerate(vectors):
                values[f"mass_gram/{i}/{j}"] = MASS * math.fsum(a * b for a, b in zip(left, right))
        if case == "tet4_modal_three":
            # Compare the doublet's mass-weighted projector, never its arbitrary basis vectors.
            for i in range(3):
                for j in range(3):
                    values[f"doublet_projector/{i}/{j}"] = MASS * math.fsum(v[i] * v[j] for v in vectors[:2])
    elif case in ("tet4_newmark", "tet4_restart"):
        rows = data["solver"]["time_history"]
        expected = 40 if case == "tet4_newmark" else 1000
        if len(rows) != expected:
            raise ValueError("unexpected continuous history length")
        for step, row in enumerate(rows, 1):
            if type(row["step"]) is not int or row["step"] != step or abs(finite(row["time"]) - step * DT) > TIME_LIMIT:
                raise ValueError("history step or time differs")
            for name in ("displacement", "velocity"):
                values[f"history/{step}/{name}"] = finite(row["probes"]["vertex_ux"][name]) / SCALES[name]
            values[f"history/{step}/energy"] = finite(row["total_energy"]) / ENERGY
    else:
        raise ValueError("unknown cross-platform case")
    return values


def differences(reference, observed):
    if set(reference) != set(observed) or not reference:
        raise ValueError("primary feature identities differ")
    groups = {}
    for key in reference:
        group = key.split("/", 1)[0]
        error = abs(finite(reference[key]) - finite(observed[key]))
        groups[group] = max(groups.get(group, 0.0), error)
    if any(value > LIMIT for value in groups.values()):
        raise ValueError(f"cross-platform primary mismatch: {groups}")
    return groups


def independent_restart(primary):
    full, resumed = read(primary / "continuous-result.json"), read(primary / "resumed-result.json")
    report = read(primary / "restart-comparison.json")
    checkpoint = primary / "state.npz"
    digest = registration.sha(checkpoint)
    if digest != report["checkpoint_sha256"] or (primary / "interrupted-result.json").exists():
        raise ValueError("checkpoint identity or interruption differs")
    if not report.get("interruption_process_ids") or report.get("interrupted_exit_code") == 0:
        raise ValueError("no stopped intermediate process is attested")
    with np.load(checkpoint, allow_pickle=False) as archive:
        if set(archive.files) != {"metadata_json", "displacement", "velocity", "acceleration"}:
            raise ValueError("unexpected checkpoint fields")
        metadata = json.loads(str(archive["metadata_json"].item()))
        vectors = {name: archive[name].tolist() for name in ("displacement", "velocity", "acceleration")}
    step = metadata["completed_step"]
    if type(step) is not int or not 0 < step < 1000 or report["restart_step"] != step:
        raise ValueError("invalid intermediate checkpoint step")
    if (metadata.get("schema_version") != 1 or finite(metadata["time_step"]) != DT
            or abs(finite(metadata["time"]) - step * DT) > TIME_LIMIT
            or finite(metadata["beta"]) != 0.25 or finite(metadata["gamma"]) != 0.5):
        raise ValueError("checkpoint integrator identity differs")
    signature = metadata.get("model_signature", "")
    if (not signature.startswith("qf-newmark-resume/v2:") or len(signature) != 85
            or any(c not in "0123456789abcdef" for c in signature.split(":", 1)[1])):
        raise ValueError("checkpoint model signature differs")
    original, suffix = full["solver"]["time_history"], resumed["solver"]["time_history"]
    if (full.get("status") != "PASS" or resumed.get("status") != "PASS"
            or len(original) != 1000 or len(suffix) != 1000 - step
            or full["solver"].get("restart_used") is not False
            or full["solver"].get("history_is_partial") is not False
            or resumed["solver"].get("restart_used") is not True
            or resumed["solver"].get("restart_step") != step
            or resumed["solver"].get("history_is_partial") is not True):
        raise ValueError("resume history identity or length differs")
    for rows, first in ((original, 1), (suffix, step + 1)):
        for expected, row in enumerate(rows, first):
            if type(row["step"]) is not int or row["step"] != expected or abs(finite(row["time"]) - expected * DT) > TIME_LIMIT:
                raise ValueError("history has a missing, repeated or mistimed step")
            for name in ("displacement", "velocity", "acceleration"):
                finite(row["probes"]["vertex_ux"][name])
            finite(row["total_energy"])
    errors = {}
    for name in ("displacement", "velocity", "acceleration"):
        if len(vectors[name]) != 12:
            raise ValueError("checkpoint vector dimensions differ")
        checked = [finite(value) for value in vectors[name]]
        errors["checkpoint_" + name] = abs(checked[3] - original[step - 1]["probes"]["vertex_ux"][name]) / SCALES[name]
    for name in ("displacement", "velocity", "total_energy"):
        def value(row):
            return finite(row[name] if name == "total_energy" else row["probes"]["vertex_ux"][name])
        errors[name] = max(abs(value(row) - value(original[row["step"] - 1])) / SCALES[name] for row in suffix)
    if any(not math.isfinite(value) or value > LIMIT for value in errors.values()):
        raise ValueError(f"independent restart review failed: {errors}")
    return {"checkpoint_sha256": digest, "restart_step": step, "compared_steps": len(suffix),
            "normalized_errors": errors, "limit": LIMIT}


def independent(case, primary):
    if case == "invalid_connectivity":
        data = read(primary / "rejection.json")
        if data.get("state") != "EXPECTED_REJECTION" or data.get("solve_called") is not False:
            raise ValueError("public rejection was not established")
        return data, None
    if case == "tet4_restart":
        return independent_restart(primary), read(primary / "continuous-result.json")
    data = read(primary / "result.json")
    model = read(ROOT / "tests/l01" / f"{case}.json")
    if case == "tet4_uniaxial":
        reviewed = load_review("tet4").review(model, data)
        limits = {"ux_relative_error": LIMIT, "maximum_stress_error_pa": 6000 * LIMIT,
                  "maximum_strain_compatibility_error": 1e-16, "maximum_support_displacement_m": 1e-16,
                  "maximum_reaction_error_n": FORCE * LIMIT, "free_residual_n": FORCE * LIMIT}
        if any(finite(reviewed[name]) > threshold for name, threshold in limits.items()):
            raise ValueError("independent TET4 accuracy check failed")
        if any(math.hypot(*(finite(x) for x in reviewed[name])) / FORCE > LIMIT for name in ("resultant_n", "moment_nm")):
            raise ValueError("independent TET4 balance check failed")
        energy = finite(reviewed["reference_energy_j"])
        if any(abs(finite(reviewed[name]) - energy) / energy > LIMIT
               for name in ("reconstructed_energy_j", "external_work_half_j")):
            raise ValueError("independent TET4 energy check failed")
    else:
        reviewed = load_review("remaining").review(case, model, data)
        errors = [finite(value) for key, value in reviewed.items() if key.endswith("_error")]
        if not errors or any(value < 0 or value > LIMIT for value in errors):
            raise ValueError(f"independent {case} review failed")
    if reviewed.get("status") != "PASS":
        raise ValueError("independent review did not observe a numerical PASS")
    return reviewed, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or output == ROOT or ROOT in output.parents:
        raise ValueError("matrix review output must be new and outside checkout")
    output.mkdir()
    results, vectors = [], {}
    failure = None
    try:
        manifest_raw = None
        for cell in registration.CELLS:
            artifact = args.artifacts / ("l01-result-" + cell)
            raw = (artifact / "l01-manifest/manifest.json").read_bytes()
            if manifest_raw is None:
                manifest_raw = raw
                manifest = json.loads(raw)
                manifest_hash = hashlib.sha256(raw).hexdigest()
            elif raw != manifest_raw:
                raise ValueError("matrix cells do not share the exact manifest")
            suite = read(artifact / "l01-suite/suite.json")
            if (suite["state"] != "PASS" or suite["manifest_sha256"] != manifest_hash
                    or suite["source_commit"] != manifest["sha"] or suite["source_tree"] != manifest["merge_tree"]
                    or f"{suite['cell_os']}__{suite['cell_python']}" != cell or len(suite["records"]) != 16
                    or suite["elapsed_seconds_both_wheels"] > 600):
                raise ValueError(f"suite identity or completeness differs for {cell}")
            expected = {(wheel, case) for wheel in ("direct", "from-sdist") for case in registration.CASES}
            seen = set()
            for item in suite["records"]:
                label, case = item["wheel_path"], item["case"]
                if (label, case) not in expected or (label, case) in seen or item["state"] != "PASS":
                    raise ValueError(f"missing, repeated or failed case in {cell}")
                seen.add((label, case))
                directory = artifact / "l01-suite" / label / case
                receipt_path = directory / "receipt.json"
                if registration.sha(receipt_path) != item["receipt_sha256"]:
                    raise ValueError("case receipt hash differs")
                receipt = read(receipt_path)
                if (receipt["state"] != "PASS" or receipt["nodeid"] != registration.CASES[case]
                        or receipt["cell"] != cell or receipt["wheel_path"] != label
                        or receipt["wheel_sha256"] != manifest["wheels"][cell][label]["sha256"]
                        or receipt["source_commit"] != manifest["sha"] or receipt["source_tree"] != manifest["merge_tree"]
                        or receipt["manifest_sha256"] != manifest_hash
                        or receipt["input_working_sha256_before"] != receipt["input_working_sha256_after"]):
                    raise ValueError("case receipt identity differs")
                verify_output_hashes(directory, receipt["outputs_sha256"])
                review, data = independent(case, directory / "primary")
                entry = {"cell": cell, "wheel_path": label, "case": case, "review": review,
                         "run_verdict": data.get("run_verdict") if data else None}
                if data is not None:
                    vectors[(cell, label, case)] = features(case, data)
                results.append(entry)
            if seen != expected:
                raise ValueError("matrix cell lacks required paths or cases")
        for entry in results:
            case = entry["case"]
            if case != "invalid_connectivity":
                entry["cross_platform_normalized_errors"] = differences(
                    vectors[("ubuntu-latest__3.13", "direct", case)],
                    vectors[(entry["cell"], entry["wheel_path"], case)])
    except (OSError, KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        failure = f"{type(exc).__name__}: {exc}"
    report = {"schema": "qf-l01-ci-matrix-review-v1", "state": "FAIL" if failure else "PASS",
              "failure": failure, "cross_platform_limit": LIMIT, "baseline": "ubuntu-latest__3.13/direct",
              "results": results}
    (output / "matrix.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    junit = ET.Element("testsuite", name="l01-independent-matrix-review", tests=str(len(results) + bool(failure)),
                       failures=str(bool(failure)).lower().replace("true", "1").replace("false", "0"))
    for entry in results:
        ET.SubElement(junit, "testcase", classname=entry["cell"] + "/" + entry["wheel_path"], name=entry["case"])
    if failure:
        ET.SubElement(ET.SubElement(junit, "testcase", name="matrix_complete"), "failure", message=failure)
    ET.ElementTree(junit).write(output / "junit.xml", encoding="utf-8", xml_declaration=True)
    print(json.dumps({"state": report["state"], "report": str(output / "matrix.json")}))
    return 0 if not failure else 1


if __name__ == "__main__":
    raise SystemExit(main())
