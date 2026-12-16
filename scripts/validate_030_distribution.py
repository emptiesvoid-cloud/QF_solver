"""Build and check the unpublished 0.3.0 candidate without running a solve."""

from __future__ import annotations

import argparse
from email import policy
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from packaging.requirements import Requirement

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.3.0"
STEM = "qf_solver-0.3.0"
EXAMPLE = "examples/beam2_cantilever.json"
INVALID_EXAMPLE = "examples/invalid_inverted_tet4.json"
OBSERVATION_MODELS = {
    "qualification/studies/hex20_r4_frozen_native_030/model.json": "HEX20-R4-030-FROZEN-TWO-WORD",
    "qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json": "J7-HEX8-L1-030-D-16x2x2",
    "qualification/studies/mitc4_static_030_scordelis_lo_40x40/model.json": "MITC4-SCORD-SOFT-030-A-40x40",
}
TESTS = [
    "tests/l01/test_installed_harmonic_provenance.py::test_reduced_harmonic_hashes_packaged_preflight",
    "tests/unit/test_scordelis_lo_observation_scope.py",
    "tests/unit/test_j7_l1_observation_scope.py",
    "tests/unit/test_result_serialization_contracts.py",
    "tests/unit/test_dynamic_checkpoint.py::test_npz_checkpoint_round_trip_and_versioned_copy",
    "tests/unit/test_wp02_b_checkpoint_v2.py::test_t02b_01_v2_simple_accepted_state_round_trip",
]
MAX_MEMBER_BYTES = 16 * 1024**2
MAX_EXPANDED_BYTES = 64 * 1024**2


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def run(*args, cwd=ROOT, capture=False, code=0, env=None) -> str:
    result = subprocess.run(
        args, cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE if capture else None, timeout=600,
    )
    require(result.returncode == code, f"Exit {result.returncode}, expected {code}: {args}\n{result.stdout or ''}")
    return result.stdout.strip() if capture else ""


def validate_names(entries: list[tuple[str, int]]) -> set[str]:
    names = set()
    for name, size in entries:
        path = PurePosixPath(name)
        require(not path.is_absolute() and ".." not in path.parts and "\\" not in name, f"Unsafe path: {name}")
        require(name not in names and size <= MAX_MEMBER_BYTES, f"Duplicate or oversize member: {name}")
        names.add(name)
    require(sum(size for _, size in entries) <= MAX_EXPANDED_BYTES, "Distribution expanded size exceeds budget")
    return names


def check_inventory(actual, expected, metadata_prefix, optional=()):
    unexpected = {name for name in actual - expected if not name.startswith(metadata_prefix)} - set(optional)
    require(not unexpected and expected <= actual,
            f"Unexpected members: {sorted(unexpected)}; missing members: {sorted(expected - actual)}")


def metadata(raw: bytes, project: dict) -> dict:
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    require(msg["Name"] == "qf-solver" and msg["Version"] == VERSION, "Package name or version mismatch")
    require(msg["Requires-Python"] == project["requires-python"], "Python requirement mismatch")
    dependencies = [Requirement(value) for value in msg.get_all("Requires-Dist", [])]
    require({str(req) for req in dependencies if req.marker is None} == set(project["dependencies"]),
            "Runtime dependency metadata mismatch")
    require(set(msg.get_all("Provides-Extra", [])) == set(project["optional-dependencies"]), "Extras mismatch")
    return {"name": msg["Name"], "version": msg["Version"], "python": msg["Requires-Python"],
            "requires_dist": sorted(str(req) for req in dependencies)}


def inspect_distributions(source: Path, sdist: Path, wheels: tuple[Path, Path]) -> tuple[dict, list[dict]]:
    config = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))
    project = config["project"]
    require(project["version"] == VERSION, "This contract is specific to the 0.3.0 candidate")
    setuptools = config["tool"]["setuptools"]
    code = {
        file.relative_to(source / "src").as_posix()
        for package in ("solveur", "qf_solver")
        for file in (source / "src" / package).rglob("*.py")
    }
    package_data = {
        f"{package.replace('.', '/')}/{name}"
        for package, names in setuptools["package-data"].items()
        for name in names
    }
    source_data = set()
    wheel_data = set()
    for location, patterns in setuptools["data-files"].items():
        for pattern in patterns:
            matches = list(source.glob(pattern))
            require(bool(matches), f"Declared distribution resource missing: {pattern}")
            for match in matches:
                source_data.add(match.relative_to(source).as_posix())
                wheel_data.add(f"{STEM}.data/data/{location}/{match.name}")

    with tarfile.open(sdist) as archive:
        members = [member for member in archive if not member.isdir()]
        require(all(member.isfile() for member in members), "Source distribution contains a non-file member")
        names = validate_names([(member.name, member.size) for member in members])
        require(all(name.startswith(STEM + "/") for name in names), "Unexpected sdist root")
        names = {name.removeprefix(STEM + "/") for name in names}
        expected = source_data | {f"src/{name}" for name in code | package_data} | {
            "pyproject.toml", "MANIFEST.in", "README.md", "CHANGELOG.md", "CITATION.cff", "PKG-INFO",
            *project["license-files"],
        }
        check_inventory(names, expected, "src/qf_solver.egg-info/", ("setup.cfg",))
        info = metadata(archive.extractfile(f"{STEM}/PKG-INFO").read(), project)
        sdist_count = len(names)

    payloads = []
    for wheel in wheels:
        require(wheel.name == f"{STEM}-py3-none-any.whl", f"Unexpected wheel tag: {wheel.name}")
        with zipfile.ZipFile(wheel) as archive:
            names = validate_names([(item.filename, item.file_size) for item in archive.infolist() if not item.is_dir()])
            expected = code | package_data | wheel_data
            check_inventory(names, expected, f"{STEM}.dist-info/")
            require(metadata(archive.read(f"{STEM}.dist-info/METADATA"), project) == info, "Wheel metadata differs")
            payloads.append({name: hashlib.sha256(archive.read(name)).hexdigest() for name in expected})
    require(payloads[0] == payloads[1], "Direct wheel and wheel from sdist differ in runtime payload bytes")
    return info, [
        {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size,
         "checked_payload_members": count}
        for path, count in zip((sdist, *wheels), (sdist_count, len(payloads[0]), len(payloads[1])), strict=True)
    ]


PROBE = """
import importlib.metadata
import json
from pathlib import Path
import sys
import qf_solver
import solveur

mode, path = sys.argv[1:]
if mode == "identity":
    prefix = Path(sys.prefix).resolve()
    assert sys.prefix != sys.base_prefix and not Path.cwd().is_relative_to(Path(path))
    origins = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    assert all(Path(origin).is_relative_to(prefix) for origin in origins.values())
    assert qf_solver.__version__ == importlib.metadata.version("qf-solver") == "0.3.0"
    print(json.dumps({"origins": origins, "prefix": str(prefix), "cwd": str(Path.cwd()),
                      "python": sys.version, "version": qf_solver.__version__,
                      "dependencies": {name: importlib.metadata.version(name)
                                       for name in ("numpy", "scipy", "matplotlib", "pytest")}}))
elif mode == "methods":
    print(json.dumps(qf_solver.list_methods()))
elif mode == "mesh":
    print(qf_solver.check_mesh(qf_solver.load_model(path)).status)
elif mode == "scope":
    print(json.dumps(qf_solver.qualification_scope(path)))
"""


def check_install(wheel: Path, cwd: Path, fixtures: Path, env: dict) -> dict:
    cwd.mkdir()
    prefix = cwd / "venv"
    run(sys.executable, "-I", "-m", "venv", prefix, cwd=cwd, env=env)
    bin_dir = prefix / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    cli = bin_dir / ("qf-solver.exe" if os.name == "nt" else "qf-solver")

    def command(*args, code=0):
        return run(*args, cwd=cwd, env=env, capture=True, code=code)

    def api(mode, path=""):
        return command(python, "-I", "-c", PROBE, mode, str(path))

    run(python, "-I", "-m", "pip", "install", wheel, "pytest==8.4.1", cwd=cwd, env=env)
    identity = json.loads(api("identity", ROOT))
    dependencies = command(python, "-I", "-m", "pip", "check")
    require(VERSION in command(cli, "--version"), "Installed console version mismatch")
    help_text = command(cli, "--help")
    require(all(name in help_text for name in ("methods", "check-mesh", "qualification-scope")), "CLI help incomplete")
    methods = json.loads(api("methods"))
    require(bool(methods) and command(cli, "methods").splitlines() ==
            [f"{analysis}: {', '.join(choices)}" for analysis, choices in methods.items()], "Method inventory differs")
    for example, expected in ((EXAMPLE, "PASS"), (INVALID_EXAMPLE, "FAIL")):
        path = fixtures / example
        status = api("mesh", path)
        require(status == expected, f"Unexpected mesh status for {example}: {status}")
        if expected == "PASS":
            require("MESH STATUS: PASS" in command(cli, "check-mesh", "--input", path), "CLI mesh validation failed")

    scopes = {}
    for model, scope_id in OBSERVATION_MODELS.items():
        path = fixtures / model
        report = json.loads(command(cli, "qualification-scope", "--input", path))
        require(report == json.loads(api("scope", path)), f"API and CLI scope differ for {model}")
        require(report["qualified_scope"] is None and report["observable_qualification"]["scope_id"] == scope_id,
                f"Wrong observation scope for {model}")
        variant = cwd / "reformatted.json"
        variant.write_text(json.dumps(json.loads(path.read_bytes())) + "\n\n", encoding="utf-8")
        refused = json.loads(command(cli, "qualification-scope", "--input", variant, code=1))
        require(refused == json.loads(api("scope", variant)) and "observable_qualification" not in refused,
                f"Out-of-scope variant admitted for {model}")
        scopes[model] = scope_id

    tests = command(python, "-I", "-m", "pytest", "-c", fixtures / "pytest.ini", "-q",
                    *(str(fixtures / node) for node in TESTS))
    print(tests, flush=True)
    return {**identity, "pip_check": dependencies, "methods": methods, "observation_scopes": scopes,
            "out_of_scope_exit": 1, "mesh_statuses": ["PASS", "FAIL"], "pytest": tests}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", required=True, help="exact source commit checked out")
    parser.add_argument("--output", required=True, type=Path, help="new directory outside the checkout")
    args = parser.parse_args()
    sha = run("git", "rev-parse", "HEAD", capture=True)
    require(sha == args.sha, "Checked out source SHA mismatch")
    require(not run("git", "status", "--porcelain", "--untracked-files=all", capture=True), "Checkout is dirty")
    output = args.output.resolve()
    require(not output.is_relative_to(ROOT), "Output must be outside the checkout")
    output.mkdir()
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("PYTHON")}
    env.update(PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_CACHE_DIR="1", PYTHONNOUSERSITE="1",
               PYTHONUTF8="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")

    with tempfile.TemporaryDirectory(prefix="qf-030-", dir=output) as temp:
        staging = Path(temp)
        source = staging / "source"
        source.mkdir()
        run("git", "checkout-index", "--all", f"--prefix={source.as_posix()}/")
        fixtures = staging / "fixtures"
        for relative in (EXAMPLE, INVALID_EXAMPLE, *OBSERVATION_MODELS, *(node.split("::")[0] for node in TESTS)):
            file = fixtures / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / relative, file)
        (fixtures / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        direct = output / "direct"
        rebuilt = output / "from-sdist"
        run(sys.executable, "-I", "-m", "build", "--wheel", "--sdist", "--outdir", direct, source, env=env)
        sdist = direct / f"{STEM}.tar.gz"
        run(sys.executable, "-I", "-m", "pip", "wheel", "--no-deps", "--wheel-dir", rebuilt, sdist,
            cwd=staging, env=env)
        wheels = tuple(folder / f"{STEM}-py3-none-any.whl" for folder in (direct, rebuilt))
        info, artifacts = inspect_distributions(source, sdist, wheels)
        report = {"source_sha": sha, "source_tree": run("git", "rev-parse", "HEAD^{tree}", capture=True),
                  "platform": platform.platform(), "metadata": info, "artifacts": artifacts, "installs": {}}
        report_path = output / "report.json"
        for wheel, label in zip(wheels, ("direct", "from-sdist"), strict=True):
            report["installs"][label] = check_install(wheel, staging / label, fixtures, env)
            report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(report_path, flush=True)


if __name__ == "__main__":
    main()
