import os
import subprocess
import sys
from pathlib import Path

from solveur.version import __version__

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 compatibility; tomllib is built in from Python 3.11.
    import tomli as tomllib


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _source_environment() -> dict[str, str]:
    environment = os.environ.copy()
    source = str(PROJECT_ROOT / "src")
    environment["PYTHONPATH"] = os.pathsep.join(
        value for value in (source, environment.get("PYTHONPATH", "")) if value
    )
    return environment


def _maintained_text_files() -> list[Path]:
    roots = [
        PROJECT_ROOT / "src" / "qf_solver",
        PROJECT_ROOT / "src" / "solveur",
        PROJECT_ROOT / "scripts",
        PROJECT_ROOT / "tests",
        PROJECT_ROOT / "docs",
        PROJECT_ROOT / "qualification",
        PROJECT_ROOT / ".github",
    ]
    suffixes = {".css", ".html", ".js", ".json", ".md", ".py", ".toml", ".txt", ".yaml", ".yml"}
    files = [
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / "DEVELOPER_GUIDE.md",
        PROJECT_ROOT / "CHANGELOG.md",
        PROJECT_ROOT / "prochaines_etapes.md",
        PROJECT_ROOT / "pyproject.toml",
        PROJECT_ROOT / "qf_solver.py",
    ]
    for root in roots:
        files.extend(
            path
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in suffixes and "generated" not in path.parts
        )
    return files


def test_pyproject_declares_installable_solver_package():
    data = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "qf-solver"
    assert project["version"] == __version__
    assert project["requires-python"] == ">=3.10"
    assert {"numpy>=1.24", "scipy>=1.15.2", "matplotlib>=3.7"} <= set(project["dependencies"])
    assert "ruff>=0.6" in project["optional-dependencies"]["dev"]
    assert project["optional-dependencies"]["hdf5"] == ["h5py>=3.10"]
    assert {"h5py>=3.10", "mpi4py>=3.1", "petsc4py>=3.20"} <= set(project["optional-dependencies"]["large"])
    assert "pypdf==6.10.0" in project["optional-dependencies"]["docs"]
    assert "platformdirs==4.9.4" in project["optional-dependencies"]["docs"]
    assert "mkdocs>=1.6,<2" in project["optional-dependencies"]["docs"]
    assert "mkdocs-material>=9.5,<10" in project["optional-dependencies"]["docs"]
    assert not any("playwright" in dependency for dependency in project["optional-dependencies"]["docs"])
    assert set(project["license-files"]) == {"LICENSE", "LICENSE-DOCS", "NOTICE", "THIRD_PARTY_LICENSES.md"}
    assert project["scripts"]["qf-solver"] == "solveur.cli.main:main"
    assert "qf-solver-docs" not in project["scripts"]
    assert "solveur-ef" not in project["scripts"]
    assert project["scripts"]["mitc4-solver"] == "solveur.compat.mitc4.cli:main"
    assert data["tool"]["ruff"]["line-length"] == 120
    assert "F" in data["tool"]["ruff"]["lint"]["select"]


def test_locked_documentation_baseline_contains_pdf_runtime():
    requirements = {
        line.strip()
        for line in (PROJECT_ROOT / "requirements/baseline-docs.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    assert "pypdf==6.10.0" in requirements


def test_pyproject_packages_include_public_and_internal_namespaces():
    data = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    package_finder = data["tool"]["setuptools"]["packages"]["find"]
    assert package_finder["where"] == ["src"]
    assert package_finder["include"] == ["qf_solver*", "solveur*"]


def test_runtime_distribution_excludes_repository_only_trees():
    data = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    data_files = data["tool"]["setuptools"]["data-files"]
    assert set(data_files) == {
        "examples",
        "examples/contact/frictional_bstar_small_rotation",
        "examples/hex20_regular_l2",
        "examples/hex20_regular_l2/data",
        "examples/j7_hex8_l1_16",
        "examples/mitc4_harmonic_frozen",
        "examples/mitc4_static_frozen/plate20mm",
        "examples/mitc4_static_frozen/plate2mm",
        "examples/mitc4_static_frozen/scordelis_lo",
        "examples/vnv_026_g06",
        "qualification",
        "qualification/0_2_7",
        "qualification/0_2_8",
        "qualification/hex20_regular_l2",
        "requirements",
    }
    assert {
        "qualification/element_analysis_matrix.json",
        "qualification/technical_content_coverage.json",
    } <= set(data_files["qualification"])
    assert data_files["examples/vnv_026_g06"] == ["examples/vnv_026_g06/*.json"]
    assert "examples/wp_d02_dynamic_stress.py" in data_files["examples"]
    assert set(data_files["examples/contact/frictional_bstar_small_rotation"]) == {
        "examples/contact/frictional_bstar_small_rotation/model_r14_bstar_slip.json",
        "examples/contact/frictional_bstar_small_rotation/README.md",
        "examples/contact/frictional_bstar_small_rotation/run_example.py",
    }
    assert len(list((PROJECT_ROOT / "examples/vnv_026_g06").glob("*.json"))) == 4
    assert set(data_files["qualification/0_2_8"]) == {
        "qualification/0_2_8/consolidated_registry.json",
        "qualification/0_2_8/wp10_hex8_sri_owner_gate_final.json",
        "qualification/0_2_8/wp13_02d_mixed_dynamics_delivery.json",
        "qualification/0_2_8/wp13_03d_mixed_mpc_owner_delivery.json",
        "qualification/0_2_8/wp13_04d_multimaterial_owner_delivery.json",
        "qualification/0_2_8/wp13_05_inp_import_capability_record.json",
        "qualification/0_2_8/wp13_05c_registry_reconciliation_erratum.json",
        "qualification/0_2_8/wp13_06d_mixed_hdf5_capability_record.json",
        "qualification/0_2_8/wp13_07d_contact_capability_record.json",
    }
    assert set(data_files["qualification/hex20_regular_l2"]) == {
        "qualification/hex20_regular_l2/scope.json",
        "qualification/hex20_regular_l2/owner_promotion.json",
        "qualification/hex20_regular_l2/criteria.json",
        "qualification/hex20_regular_l2/verify_archived.py",
    }
    package_data = data["tool"]["setuptools"]["package-data"]
    assert "j7_hex8_l1_16_030_owner_promotion.json" in package_data["solveur.compatibility"]
    if data["project"]["version"] == "0.3.0":
        from scripts.validate_030_distribution import resolve_distribution_resources as resolve_030

        source_data, wheel_data, packaged, sdist_only = resolve_030(PROJECT_ROOT, data["tool"]["setuptools"])
        assert len(source_data) == len(wheel_data) == 103
    else:
        assert data["project"]["version"] == "0.3.2"
        from scripts.validate_031_resources import IMAGE, resolve_distribution_resources as resolve_031

        source_data, wheel_data, packaged, sdist_only = resolve_031(PROJECT_ROOT, data["tool"]["setuptools"])
        # The approved data inventory is unchanged. Check every versioned
        # destination separately from the historical resource hashes.
        prefix = "qf_solver-0.3.1.data/data/"
        assert all(path.startswith(prefix) for path in wheel_data)
        wheel_data = {"qf_solver-0.3.2.data/data/" + path[len(prefix):]: src for path, src in wheel_data.items()}
        assert len(source_data) == len(wheel_data) == 102
        assert IMAGE not in source_data
        assert not any(member.endswith("/" + IMAGE) for member in wheel_data)
    assert len(packaged) == 17
    assert sdist_only == ("scripts/check_distribution_cell.py", "scripts/check_installed_distribution.py")
    studies = {path for path in source_data if path.startswith("qualification/studies/")}
    assert studies == {
        "qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json",
        "qualification/studies/mitc4_harmonic_030_8x2/model.json",
        "qualification/studies/mitc4_static_030_scordelis_lo_40x40/model.json",
        "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs/plate20mm_40x32/model.json",
        "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs/plate2mm_40x32/model.json",
    }
    assert {name for name in packaged if name.startswith("qf_solver/docs/")} == {
        "qf_solver/docs/candidate_examples.md", "qf_solver/docs/experimental_shells.md"
    }
    assert {name for name in packaged if name.endswith(".npz")} == {"solveur/experimental/shells/hct3/data/q12.npz"}
    for path in (*source_data, *packaged):
        assert all(forbidden not in path for forbidden in ("tests/", "qualification/reviews/", "qualification/vnv/"))
        assert not path.endswith(".h5")
    assert all(not path.endswith(".npz") for path in source_data)


def test_large_container_is_optional_tooling_not_a_root_runtime_file():
    assert not (PROJECT_ROOT / "Dockerfile").exists()
    assert not (PROJECT_ROOT / "docker").joinpath("large", "Dockerfile").exists()
    assert (PROJECT_ROOT / "tools" / "containers" / "large" / "Dockerfile").is_file()


def test_maintained_sources_use_only_qf_solver_brand():
    old_brand = "SAF" + "RAN"
    old_names = (old_brand, f"{old_brand.lower()}-solveur", f"{old_brand.lower()}_solveur")
    offenders: list[str] = []
    for path in _maintained_text_files():
        content = path.read_text(encoding="utf-8", errors="replace")
        if any(old_name.lower() in content.lower() for old_name in old_names):
            offenders.append(path.relative_to(PROJECT_ROOT).as_posix())
    assert offenders == []


def test_solver_cli_module_entry_point_runs():
    completed = subprocess.run(
        [sys.executable, "-m", "solveur.cli.main", "methods"],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "linear_static:" in completed.stdout
    assert "nonlinear_static:" in completed.stdout


def test_solver_cli_module_help_runs():
    completed = subprocess.run(
        [sys.executable, "-m", "solveur.cli.main", "--help"],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "check-mesh" in completed.stdout
    assert "convert-model" in completed.stdout
    assert "generate-large-tet4-block" in completed.stdout
    assert "inspect-large" in completed.stdout
    assert "benchmark-large" in completed.stdout
    assert "large-readiness" in completed.stdout
    assert "qualify-large" in completed.stdout
    assert "verify-large" in completed.stdout
    assert "solve-large" in completed.stdout
    assert "verify-evidence" in completed.stdout
    assert "solve" in completed.stdout


def test_solver_cli_module_check_mesh_and_solve_run(tmp_path: Path):
    example = PROJECT_ROOT / "examples" / "tet4_static.json"
    mesh_report = tmp_path / "mesh_report.json"
    result_path = tmp_path / "result.json"
    check = subprocess.run(
        [
            sys.executable,
            "-m",
            "solveur.cli.main",
            "check-mesh",
            "--input",
            str(example),
            "--json-report",
            str(mesh_report),
        ],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert check.returncode == 0, check.stdout + check.stderr
    assert mesh_report.exists()
    solve = subprocess.run(
        [
            sys.executable,
            "-m",
            "solveur.cli.main",
            "solve",
            "--input",
            str(example),
            "--output",
            str(result_path),
            "--audit-gate",
            "fail",
        ],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert solve.returncode == 0, solve.stdout + solve.stderr
    assert result_path.exists()


def test_solver_cli_version_runs():
    completed = subprocess.run(
        [sys.executable, "-m", "solveur.cli.main", "--version"],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert completed.stdout.strip() == f"QF_solver {__version__}"


def test_portable_launcher_exposes_qf_solver_identity():
    portable = subprocess.run(
        [sys.executable, "qf_solver.py", "--version"],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert portable.returncode == 0, portable.stdout + portable.stderr
    assert portable.stdout.strip() == f"QF_solver {__version__}"
    assert not (PROJECT_ROOT / "main_solveur.py").exists()


def test_mitc4_cli_module_entry_point_runs():
    completed = subprocess.run(
        [sys.executable, "-m", "solveur.compat.mitc4.cli", "--help"],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "verify" in completed.stdout
    assert "scordelis" in completed.stdout


def test_mitc4_cli_version_runs():
    completed = subprocess.run(
        [sys.executable, "-m", "solveur.compat.mitc4.cli", "--version"],
        cwd=PROJECT_ROOT,
        env=_source_environment(),
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert __version__ in completed.stdout
