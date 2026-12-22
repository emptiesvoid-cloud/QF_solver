"""Build and check the unpublished 0.3.0 candidate without running a solve."""

from __future__ import annotations

import argparse
import base64
import csv
from email import policy
from email.parser import BytesParser
import hashlib
import io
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
from packaging.utils import canonicalize_name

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


def check_inventory(actual, expected):
    unexpected = actual - expected
    require(not unexpected and expected <= actual,
            f"Unexpected members: {sorted(unexpected)}; missing members: {sorted(expected - actual)}")


def metadata(raw: bytes, project: dict) -> dict:
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    require(msg["Name"] == "qf-solver" and msg["Version"] == VERSION, "Package name or version mismatch")
    require(msg["Requires-Python"] == project["requires-python"], "Python requirement mismatch")
    dependencies = [Requirement(value) for value in msg.get_all("Requires-Dist", [])]
    require({str(req) for req in dependencies if req.marker is None} == set(project["dependencies"]),
            "Runtime dependency metadata mismatch")
    extras = project["optional-dependencies"]
    require(set(msg.get_all("Provides-Extra", [])) == set(extras), "Extras mismatch")
    require(set(msg.get_all("License-File", [])) == set(project["license-files"]), "License-file metadata mismatch")
    if isinstance(project.get("license"), str):
        require(msg["License-Expression"] == project["license"], "License expression mismatch")
    if "description" in project:
        require(msg["Summary"] == project["description"], "Summary metadata mismatch")
    require(set(msg.get_all("Project-URL", [])) == {f"{name}, {url}" for name, url in project.get("urls", {}).items()},
            "Project URL metadata mismatch")

    def identity(req):
        return canonicalize_name(req.name), str(req.specifier), frozenset(req.extras), req.url

    require(len(dependencies) == len(project["dependencies"]) + sum(len(items) for items in extras.values()),
            "Dependency metadata count mismatch")
    for extra, expected in extras.items():
        marker_text = f'extra == "{canonicalize_name(extra)}"'
        for declaration in expected:
            item = Requirement(declaration)
            matches = [req for req in dependencies if identity(req) == identity(item) and req.marker is not None
                       and marker_text in str(req.marker)]
            require(len(matches) == 1, f"Extra dependency mismatch: {extra} / {declaration}")
            for version in ("3.10", "3.11", "3.12", "3.13"):
                env = {"python_version": version, "extra": extra}
                require(matches[0].marker.evaluate(env) == (item.marker is None or item.marker.evaluate(env)),
                        f"Extra dependency marker mismatch: {extra} / {declaration}")
    return {"name": msg["Name"], "version": msg["Version"], "python": msg["Requires-Python"],
            "requires_dist": sorted(str(req) for req in dependencies)}


def _metadata_content(raw: bytes):
    """Compare all metadata fields and the description, allowing line endings only."""
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    return ([(key, str(value)) for key, value in msg.items()], msg.get_payload().replace("\r\n", "\n"))


def _source_file(source: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    require(relative == path.as_posix() and not path.is_absolute() and ".." not in path.parts
            and "\\" not in relative, f"Unsafe source path: {relative}")
    result = source.joinpath(*path.parts)
    require(result.is_file() and not result.is_symlink() and result.resolve().is_relative_to(source.resolve()),
            f"Declared distribution resource missing or unsafe: {relative}")
    return result


def resolve_distribution_resources(source: Path, setuptools: dict) -> tuple[dict, dict, dict, tuple[str, ...]]:
    """Resolve only the finite inventory reviewed on R3; a glob is not an allowance."""
    inventory_path = source / "scripts/distribution_030_inventory.json"
    contract = json.loads(inventory_path.read_text(encoding="utf-8"))
    require(set(contract) == {"schema", "reference_commit", "data_files", "package_data", "sdist_only", "pinned_sha256"}
            and contract["schema"] == "qf-030-reviewed-distribution-inventory/1"
            and contract["reference_commit"] == "b0319c09a755bd8655261a1dfb9a2410c7ff84de",
            "Invalid reviewed 0.3.0 distribution inventory")
    allowed_scripts = ("scripts/check_distribution_cell.py", "scripts/check_installed_distribution.py")
    require(tuple(contract["sdist_only"]) == allowed_scripts, "Wrong sdist-only scripts")
    data_config, package_config = setuptools["data-files"], setuptools["package-data"]
    require(set(data_config) == set(contract["data_files"]), "Data-file destinations differ from reviewed inventory")
    require(set(package_config) == set(contract["package_data"]), "Package-data families differ from reviewed inventory")

    def matches(base: Path, patterns: list[str], relative_base: Path) -> list[str]:
        found = set()
        for pattern in patterns:
            paths = [p for p in base.glob(pattern) if p.is_file()]
            require(bool(paths), f"Declared distribution resource missing: {pattern}")
            for path in paths:
                relative = path.relative_to(relative_base).as_posix()
                _source_file(source, path.relative_to(source).as_posix())
                require(relative not in found, f"Resource declared more than once: {relative}")
                found.add(relative)
        return sorted(found)

    source_data, wheel_data, package_data = {}, {}, {}
    for location, patterns in data_config.items():
        entry = contract["data_files"][location]
        require(set(entry) == {"patterns", "files"} and patterns == entry["patterns"],
                f"Unreviewed data-file patterns: {location}")
        paths = matches(source, patterns, source)
        require(paths == entry["files"], f"Data-file members differ from reviewed inventory: {location}")
        for path in paths:
            member = f"{STEM}.data/data/{location}/{PurePosixPath(path).name}"
            require(member not in wheel_data, f"Duplicate wheel data destination: {member}")
            wheel_data[member] = _source_file(source, path)
            source_data[path] = wheel_data[member]
    for package, patterns in package_config.items():
        entry = contract["package_data"][package]
        require(set(entry) == {"patterns", "files"} and patterns == entry["patterns"],
                f"Unreviewed package-data patterns: {package}")
        base = source / "src" / Path(package.replace(".", "/"))
        paths = matches(base, patterns, base)
        require(paths == entry["files"], f"Package-data members differ from reviewed inventory: {package}")
        for path in paths:
            member = f"{package.replace('.', '/')}/{path}"
            require(member not in package_data, f"Duplicate package-data member: {member}")
            package_data[member] = _source_file(source, f"src/{member}")
    for path, digest in contract["pinned_sha256"].items():
        require(hashlib.sha256(_source_file(source, path).read_bytes()).hexdigest() == digest,
                f"Frozen distribution resource differs: {path}")
    for path in allowed_scripts:
        _source_file(source, path)
    return source_data, wheel_data, package_data, allowed_scripts


def _verify_record(archive: zipfile.ZipFile, names: set[str]) -> None:
    record = f"{STEM}.dist-info/RECORD"
    rows = list(csv.reader(io.StringIO(archive.read(record).decode("utf-8"), newline="")))
    require(all(len(row) == 3 for row in rows) and len(rows) == len(names)
            and len({row[0] for row in rows}) == len(rows) and {row[0] for row in rows} == names,
            "Wheel RECORD inventory mismatch")
    for name, binding, size in rows:
        if name == record:
            require((binding, size) == ("", ""), "Wheel RECORD must not hash itself")
            continue
        data = archive.read(name)
        encoded = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
        require((binding, size) == ("sha256=" + encoded, str(len(data))), f"Wheel RECORD mismatch: {name}")


def inspect_distributions(source: Path, sdist: Path, wheels: tuple[Path, Path]) -> tuple[dict, list[dict]]:
    config = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))
    project = config["project"]
    require(project["version"] == VERSION, "This contract is specific to the 0.3.0 candidate")
    source_data, wheel_data, package_data, sdist_only = resolve_distribution_resources(
        source, config["tool"]["setuptools"]
    )
    code = {
        file.relative_to(source / "src").as_posix(): file
        for package in ("solveur", "qf_solver")
        for file in (source / "src" / package).rglob("*.py")
    }
    require(bool(code), "No source modules for distribution")
    for name in code:
        _source_file(source, f"src/{name}")
    runtime = {**code, **package_data, **wheel_data}
    require(len(runtime) == len(code) + len(package_data) + len(wheel_data), "Overlapping runtime members")
    base_files = {"pyproject.toml", "MANIFEST.in", "README.md", "CHANGELOG.md", "CITATION.cff",
                  *project["license-files"], *sdist_only}
    source_files = {**source_data, **{f"src/{name}": file for name, file in {**code, **package_data}.items()},
                    **{name: _source_file(source, name) for name in base_files}}
    sdist_generated = {"PKG-INFO", "setup.cfg", *(f"src/qf_solver.egg-info/{name}" for name in
                       ("PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt", "requires.txt", "top_level.txt"))}

    with tarfile.open(sdist) as archive:
        members = [member for member in archive if not member.isdir()]
        require(all(member.isfile() for member in members), "Source distribution contains a non-file member")
        names = validate_names([(member.name, member.size) for member in members])
        require(all(name.startswith(STEM + "/") for name in names), "Unexpected sdist root")
        names = {name.removeprefix(STEM + "/") for name in names}
        check_inventory(names, set(source_files) | sdist_generated)
        for name, path in source_files.items():
            require(archive.extractfile(f"{STEM}/{name}").read() == path.read_bytes(),
                    f"Sdist source bytes differ: {name}")
        source_meta = archive.extractfile(f"{STEM}/PKG-INFO").read()
        egg_meta = archive.extractfile(f"{STEM}/src/qf_solver.egg-info/PKG-INFO").read()
        require(_metadata_content(source_meta) == _metadata_content(egg_meta), "Sdist metadata copies differ")
        egg_info = {name: archive.extractfile(f"{STEM}/src/qf_solver.egg-info/{name}").read().replace(b"\r\n", b"\n")
                    for name in ("entry_points.txt", "top_level.txt")}
        listed = archive.extractfile(f"{STEM}/src/qf_solver.egg-info/SOURCES.txt").read().decode("utf-8").splitlines()
        require(len(listed) == len(set(listed)) and set(listed) == names - {"PKG-INFO", "setup.cfg"},
                "Sdist SOURCES inventory differs")
        info = metadata(source_meta, project)
        sdist_count = len(names)

    dist_info = f"{STEM}.dist-info/"
    wheel_generated = {dist_info + name for name in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD")}
    licenses = {dist_info + "licenses/" + name: _source_file(source, name) for name in project["license-files"]}
    payloads = []
    for wheel in wheels:
        require(wheel.name == f"{STEM}-py3-none-any.whl", f"Unexpected wheel tag: {wheel.name}")
        with zipfile.ZipFile(wheel) as archive:
            names = validate_names([(item.filename, item.file_size) for item in archive.infolist() if not item.is_dir()])
            check_inventory(names, set(runtime) | set(licenses) | wheel_generated)
            require(archive.testzip() is None, "Wheel CRC check failed")
            _verify_record(archive, names)
            for name, path in {**runtime, **licenses}.items():
                require(archive.read(name) == path.read_bytes(), f"Wheel source bytes differ: {name}")
            wheel_meta = archive.read(dist_info + "METADATA")
            require(metadata(wheel_meta, project) == info and _metadata_content(wheel_meta) == _metadata_content(source_meta),
                    "Wheel metadata differs")
            for name, original in egg_info.items():
                require(archive.read(dist_info + name).replace(b"\r\n", b"\n") == original,
                        f"Wheel and sdist entry metadata differ: {name}")
            wheel_tags = archive.read(dist_info + "WHEEL").decode("utf-8").splitlines()
            require("Root-Is-Purelib: true" in wheel_tags and "Tag: py3-none-any" in wheel_tags,
                    "Wheel tags differ")
            payloads.append({name: hashlib.sha256(archive.read(name)).hexdigest() for name in runtime})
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
