"""Run one bounded external-audit development test against a frozen source snapshot."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HISTORICAL = {
    "historical_beam_modes": ("tests/unit/test_beam2_element.py", "test_beam2_modal_bending_and_torsion_match_slender_beam_references"),
    "historical_beam_post": ("tests/unit/test_beam2_element.py", "test_beam2_postprocessing_reports_local_end_equilibrium"),
    "historical_beam_load": ("tests/unit/test_beam2_element.py", "test_beam2_uniform_line_load_matches_timoshenko_cantilever_solution"),
    "historical_hex8_modes": ("tests/unit/test_hex8_element.py", "test_hex8_stiffness_mass_and_rigid_modes"),
    "historical_hex8_affine": ("tests/unit/test_hex8_element.py", "test_hex8_affine_field_has_constant_strain_at_all_gauss_points"),
    "historical_hex8_inverted": ("tests/unit/test_hex8_element.py", "test_hex8_rejects_inverted_geometry_and_invalid_reference_point"),
    "historical_modal_policy": ("tests/unit/test_aq09_modal_production_contract.py", "test_modal_validation_policy_is_opt_in_and_route_scoped"),
    "historical_modal_scale": ("tests/unit/test_aq09_modal_production_contract.py", "test_production_contract_preserves_scale_invariant_ratio"),
    "historical_linear_guard": ("tests/unit/test_da005_residual_contracts.py", "test_direct_solver_rejects_residual_hidden_by_dot_product_cancellation"),
}
CASES = (
    "beam_torsion", "beam_axial_bending", "beam_shear", "beam_export",
    "material_objectivity", "material_tangent", "material_linear",
    "modal_boundary", "modal_model", "modal_bad_pairs", "modal_mass_and_spectrum",
    "residual_free_dofs", "residual_roundoff", "hex8_eas_bending",
    "mitc4_warp_guard", "rotor_gyro_scope", "hex8_geometry", "hex8_benchmark", "hex20_model", "modal_rigid_guard",
) + tuple(HISTORICAL)
MAX_SECONDS = 60
MAX_ATTEMPTS = 100
MAX_TOTAL_SECONDS = 1800
TEST_NAME = "test_external_audit_031.py"
PROFILE = {
    ("solveur.elements.beam.beam2", "Beam2Element.local_stiffness"): "beam_stiffness",
    ("solveur.elements.beam.beam2", "Beam2Element.local_mass"): "beam_mass",
    ("solveur.elements.solid.hex8", "Hex8Element.stiffness"): "hex8_stiffness",
    ("solveur.elements.solid.hex8", "Hex8Element.mass"): "hex8_mass",
    ("solveur.elements.solid.hex8_eas_experimental", "Hex8EASExperimentalElement.stiffness"): "hex8_eas_stiffness",
    ("solveur.core.assembly.assembler", "GlobalAssembler.assemble_stiffness_and_mass"): "global_stiffness_mass",
    ("solveur.core.assembly.assembler", "GlobalAssembler.assemble_stiffness"): "global_stiffness",
    ("scipy.linalg._decomp", "eigh"): "dense_eigensolve",
    ("scipy.sparse.linalg._eigen.arpack.arpack", "eigsh"): "sparse_eigensolve",
    ("scipy.sparse.linalg._dsolve.linsolve", "spsolve"): "sparse_solve",
    ("numpy.linalg._linalg", "solve"): "dense_solve",
    ("numpy.linalg.linalg", "solve"): "dense_solve",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(root: Path, test: Path, launcher: Path) -> dict[str, object]:
    files = sorted((root / "src").rglob("*.py"))
    if not files or not (root / "src/solveur/__init__.py").is_file():
        raise ValueError("Missing source tree")
    inventory = {p.relative_to(root).as_posix(): digest(p) for p in files}
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    support = {name: digest(root / name) for name in
               ("qualification/requirements.json", "qualification/formulas.json")
               if (root / name).is_file()}
    return {"head": head, "source": inventory, "support": support,
            "historical": {path: digest(root / path) for path, _ in HISTORICAL.values()}, "test_sha256": digest(test),
            "launcher_sha256": digest(launcher)}


def child(root: Path, test: Path, case: str, counts_path: Path) -> int:
    sys.path.insert(0, str(root / "src"))
    import solveur
    if not Path(solveur.__file__).resolve().is_relative_to((root / "src").resolve()):
        raise RuntimeError("Unexpected solveur origin")
    import pytest
    counts: collections.Counter[str] = collections.Counter()

    def profile(frame, event, arg):
        if event == "call":
            key = (frame.f_globals.get("__name__"), frame.f_code.co_qualname)
            label = PROFILE.get(key)
            if label:
                counts[label] += 1

    sys.setprofile(profile)
    try:
        target = (str(root / HISTORICAL[case][0]) + "::" + HISTORICAL[case][1]
                  if case in HISTORICAL else str(test) + "::test_" + case)
        return int(pytest.main([target, "-q", "-rP", "--tb=short",
                                "--import-mode=importlib", "--confcutdir", str(test.parent),
                                "-c", os.devnull, "-p", "no:cacheprovider"]))
    finally:
        sys.setprofile(None)
        counts_path.write_text(json.dumps(dict(counts), sort_keys=True), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    freeze = sub.add_parser("freeze")
    for option in ("root", "test", "manifest"):
        freeze.add_argument("--" + option, type=Path, required=True)
    run = sub.add_parser("run")
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--case", choices=CASES, required=True)
    run.add_argument("--reason", required=True)
    internal = sub.add_parser("_child")
    for option in ("root", "test", "counts"):
        internal.add_argument("--" + option, type=Path, required=True)
    internal.add_argument("--case", choices=CASES, required=True)
    args = parser.parse_args()
    launcher = Path(__file__).resolve()
    if args.action == "_child":
        return child(args.root.resolve(), args.test.resolve(), args.case, args.counts.resolve())
    if args.action == "freeze":
        root, test, dest = args.root.resolve(), args.test.resolve(), args.manifest.resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise ValueError("Manifest already exists")
        data = {"root": str(root), "test": str(test), "launcher": str(launcher),
                "limits": {"seconds_per_test": MAX_SECONDS, "attempts": MAX_ATTEMPTS,
                           "total_seconds": MAX_TOTAL_SECONDS, "blas_threads": 1,
                           "max_beam_elements": 16, "max_hex_elements": 8,
                           "max_modal_dofs": 160, "max_shell_elements": 12}, "cases": list(CASES),
                "snapshot": snapshot(root, test, launcher)}
        dest.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        print("FROZEN", dest, data["snapshot"]["head"])
        return 0
    manifest = args.manifest.resolve()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    root, test = Path(data["root"]), Path(data["test"])
    if str(launcher) != data["launcher"] or snapshot(root, test, launcher) != data["snapshot"]:
        raise ValueError("Source, test or launcher changed after freeze")
    if data["cases"] != list(CASES) or data["limits"]["seconds_per_test"] != MAX_SECONDS:
        raise ValueError("Unexpected manifest contract")
    ledger = manifest.parent / "attempts.jsonl"
    prior = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()] if ledger.exists() else []
    if len(prior) >= MAX_ATTEMPTS or sum(row["seconds"] for row in prior) + MAX_SECONDS > MAX_TOTAL_SECONDS:
        raise ValueError("Attempt or time budget exhausted")
    if not args.reason.strip():
        raise ValueError("A diagnostic reason is required")
    number = len(prior) + 1
    stem = manifest.parent / f"attempt-{number:03d}"
    counts = stem.with_suffix(".counts.json")
    env = os.environ.copy()
    env.update({"PYTHONPATH": str(root / "src"), "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "NUMEXPR_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    command = [sys.executable, str(launcher), "_child", "--root", str(root),
               "--test", str(test), "--case", args.case, "--counts", str(counts)]
    start = time.perf_counter()
    try:
        result = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                text=True, timeout=MAX_SECONDS, check=False)
        status = "PASS" if result.returncode == 0 else "FAIL"
        output = result.stdout + result.stderr
        code = result.returncode
    except subprocess.TimeoutExpired as exc:
        status, code = "TIMEOUT", None
        output = str(exc.stdout or "") + str(exc.stderr or "")
    elapsed = time.perf_counter() - start
    stem.with_suffix(".log").write_text(output, encoding="utf-8")
    row = {"attempt": number, "manifest_sha256": digest(manifest), "head": data["snapshot"]["head"],
           "case": args.case, "reason": args.reason, "status": status, "exit_code": code,
           "seconds": round(elapsed, 6), "counts": json.loads(counts.read_text(encoding="utf-8"))
           if counts.exists() else None}
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")
    print(json.dumps(row, sort_keys=True))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
