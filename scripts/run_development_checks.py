"""Run the closed development selections for a verified CI plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tarfile import open as open_tar
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from development_ci import ROOT, WITNESS_INPUTS, git


DOC_TESTS = (
    "tests/unit/test_pp04_public_documentation.py::test_current_public_pages_use_canonical_maturity_vocabulary",
    "tests/unit/test_pp04_public_documentation.py::test_historical_pages_are_explicitly_labeled",
    "tests/unit/test_pp06_packaging_surface.py::test_public_license_and_package_files_are_present",
)
SOFTWARE_TESTS = (
    "tests/unit/test_public_api_contract.py::test_public_facade_matches_documented_export_inventory",
    "tests/unit/test_public_api_contract.py::test_documented_input_and_serialization_exceptions",
    "tests/unit/test_compat_mitc4_cli_contracts.py::test_compat_parser_defines_all_commands_and_defaults",
    "tests/unit/test_verification_cli_contracts.py::test_contact_and_verification_all_commands_cover_success_and_error_codes",
)
NUMERICAL_TESTS = {
    "solids": (
        "tests/unit/test_hex8_sri_element.py::test_sri_affine_field_has_constant_strain_at_all_integration_points",
        "tests/unit/test_tet10_element.py::test_tet10_nonlinear_internal_force_and_tangent",
        "tests/unit/test_wedge6_kernel.py::test_shape_function_identities_and_affine_mapping",
        "tests/unit/test_solid_material.py::test_von_mises_elastoplastic_material_returns_plastic_state",
    ),
    "structures": (
        "tests/unit/test_mitc3_element.py::test_membrane_affine_field_is_recovered_exactly",
        "tests/unit/test_beam2_element.py::test_beam2_stiffness_is_symmetric_with_six_rigid_modes",
    ),
    "methods": (
        "tests/unit/test_modal_two_dof_independent_oracle.py::test_two_dof_eigenvalues_match_independent_characteristic_polynomial",
        "tests/unit/test_modal_rayleigh_projection.py::test_structured_projection_rejects_inconsistent_modal_operators",
        "tests/unit/test_mesh_validation_edge_contracts.py::test_mesh_validator_reports_dynamic_density_and_nonlinear_element_limits",
    ),
}
WITNESSES = (
    "tests/integration/test_031_solid_witnesses.py::test_static_equilibrium_or_refusal[elastic]",
    "tests/integration/test_031_solid_witnesses.py::test_tet10_newton",
)
WITNESS_LIMITS = {"wall_seconds": 30, "cpu_seconds": 60, "address_space_bytes": 2147483648, "threads": 1}
WITNESS_FIXTURE_SHA256 = "d2a9639dc33528526fffe50079bd11588e0848967ff2bb8f4f3959b42a964d51"


def run(*args: str, cwd: Path = ROOT, timeout: int = 240) -> None:
    print("+", *args, flush=True)
    subprocess.run(args, cwd=cwd, check=True, timeout=timeout)


def python(*args: str, cwd: Path = ROOT, timeout: int = 240) -> None:
    run(sys.executable, "-B", *args, cwd=cwd, timeout=timeout)


def junit_identity(node: str) -> tuple[str, str]:
    """Translate a repository-relative pytest node ID to JUnit attributes."""
    path, *parts = node.split("::")
    if not path.endswith(".py") or not parts:
        raise ValueError(f"invalid pytest node ID: {node!r}")
    return ".".join([path[:-3].replace("/", "."), *parts[:-1]]), parts[-1]


def verify_junit(nodes: tuple[str, ...], report: Path) -> None:
    results = ET.parse(report).findall(".//testcase")
    expected = Counter(junit_identity(node) for node in nodes)
    observed = Counter((row.get("classname"), row.get("name")) for row in results)
    if expected != observed or any(
        row.find(kind) is not None for row in results for kind in ("failure", "error", "skipped")
    ):
        raise ValueError(f"{report.name}: selected test identities must execute and pass")


def test_nodes(nodes: tuple[str, ...], report: Path, *, bounded: bool = False) -> None:
    runner = (
        "from pathlib import Path; import pytest, solveur, sys; "
        "assert Path(solveur.__file__).resolve().is_relative_to(Path('src/solveur').resolve()); "
        "raise SystemExit(pytest.main(sys.argv[1:]))"
    )
    args = ("-q", "-o", "junit_family=xunit2", "--junitxml", str(report), *nodes)
    if bounded:
        run(
            "timeout", "--kill-after=2s", f"{WITNESS_LIMITS['wall_seconds']}s",
            "prlimit", f"--as={WITNESS_LIMITS['address_space_bytes']}", f"--cpu={WITNESS_LIMITS['cpu_seconds']}",
            "--fsize=8388608", "--", sys.executable, "-B", "-c", runner, *args,
            timeout=WITNESS_LIMITS["wall_seconds"] + 5,
        )
    elif nodes == DOC_TESTS:
        python("-m", "pytest", *args, timeout=90)
    else:
        python("-c", runner, *args, timeout=90)
    verify_junit(nodes, report)


def check_readme_links() -> None:
    from markdown_it import MarkdownIt

    readme = ROOT / "README.md"
    for token in MarkdownIt("commonmark").parse(readme.read_text(encoding="utf-8")):
        for child in token.children or ():
            attribute = {"link_open": "href", "image": "src"}.get(child.type)
            if not attribute:
                continue
            url = urlsplit(child.attrGet(attribute) or "")
            if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
                continue
            target = (ROOT / unquote(url.path)).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                raise ValueError(f"README links to missing or out-of-tree path {url.path!r}")


def read_metadata(wheel: Path, sdist: Path) -> tuple:
    with ZipFile(wheel) as archive:
        [member] = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
        wheel_data = archive.read(member)
    with open_tar(sdist, "r:gz") as archive:
        [member] = [entry for entry in archive.getmembers() if entry.name.count("/") == 1
                    and entry.name.endswith("/PKG-INFO") and entry.isfile()]
        stream = archive.extractfile(member)
        if stream is None:
            raise ValueError("sdist PKG-INFO could not be read")
        with stream:
            sdist_data = stream.read()
    parser = BytesParser(policy=policy.default)
    return parser.parsebytes(wheel_data), parser.parsebytes(sdist_data)


def utf8_description(metadata) -> str:
    payload = metadata.get_payload(decode=True)
    if not isinstance(payload, bytes):
        raise ValueError("distribution has no readable long description")
    return payload.decode("utf-8").replace("\r\n", "\n").rstrip("\n")


def check_package(folder: Path, *, installed_check: bool) -> None:
    from packaging.utils import canonicalize_name
    from packaging.version import Version

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    readme = project["readme"]
    if readme != "README.md":
        raise ValueError("the project long description must reference README.md")
    description = (ROOT / readme).read_text(encoding="utf-8").rstrip("\n")
    python("-m", "build", "--outdir", str(folder))
    [wheel] = folder.glob("*.whl")
    [sdist] = folder.glob("*.tar.gz")
    python("-m", "twine", "check", "--strict", str(wheel), str(sdist))
    python("scripts/check_distribution.py", str(wheel), str(sdist))
    for metadata in read_metadata(wheel, sdist):
        if (
            canonicalize_name(metadata["Name"]) != canonicalize_name(project["name"])
            or Version(metadata["Version"]) != Version(project["version"])
            or metadata["Description-Content-Type"] != "text/markdown"
            or utf8_description(metadata) != description
        ):
            raise ValueError("distribution metadata differs from this checkout's pyproject.toml or README.md")
    for artifact in (wheel, sdist):
        print(f"Development build {artifact.name} ({artifact.stat().st_size} bytes) SHA-256 "
              f"{hashlib.sha256(artifact.read_bytes()).hexdigest()}", flush=True)
    if installed_check:
        # A fresh Actions runner; outside the checkout so source modules cannot shadow the wheel.
        python("-m", "pip", "install", "--no-deps", "--force-reinstall", str(wheel), cwd=folder)
        python("-I", "-c", "from solveur.cli.main import main; raise SystemExit(main(['--version']))", cwd=folder)
        python("-I", "-c", "from solveur.cli.main import main; raise SystemExit(main(['methods']))", cwd=folder)


def static_checks(plan: dict) -> None:
    paths = [path for path in plan["files"] if path.endswith(".py") and (ROOT / path).is_file()]
    for path in paths:
        compile((ROOT / path).read_bytes(), path, "exec")
    if paths:
        python("-m", "ruff", "check", "--", *paths)
    if "software" in plan["profiles"]:
        typed = [path for path in paths if path.startswith("src/")]
        python("-m", "compileall", "-q", "src")
        python("-m", "mypy", "--follow-imports=skip", *(typed or ["src/solveur/version.py"]))


def check_release_inputs(plan: dict) -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    coverage = config["tool"]["coverage"]
    if coverage["run"]["branch"] is not True or coverage["report"]["fail_under"] < 80:
        raise ValueError("the candidate must preserve the branch coverage floor of 80%")
    for path, scopes in plan["files"].items():
        file = ROOT / path
        if "qualification" in scopes and file.suffix == ".json" and file.is_file():
            json.loads(file.read_text(encoding="utf-8"))
    print("Release input preflight completed. Full qualification and publication require separate admission.")


def run_witnesses(plan: dict, folder: Path) -> None:
    identity = plan["identity"]
    if (
        os.environ.get("QF_DEVELOPMENT_FEM") != f"{identity['target']}:bounded-v1"
        or identity["event"] != "pull_request"
        or identity["attempt"] != 1
        or not plan["witness"]
        or git("rev-parse", "HEAD").decode("ascii").strip() != identity["commit"]
        or git("rev-parse", "HEAD^{tree}").decode("ascii").strip() != identity["tree"]
        or git("status", "--porcelain", "--untracked-files=normal")
        or WITNESS_INPUTS.intersection(plan["files"])
    ):
        raise ValueError("the exact bounded FEM profile is not admitted for this attempt and source")
    test_path = WITNESSES[0].split("::")[0]
    # Bind the reviewed fixture independently of the evolving product.
    if hashlib.sha256((ROOT / test_path).read_bytes()).hexdigest() != WITNESS_FIXTURE_SHA256:
        raise ValueError("bounded FEM fixture differs from the Owner-approved bytes")
    for index, node in enumerate(WITNESSES, start=1):
        admission = {"identity": identity, "nodeid": node, "limits": WITNESS_LIMITS, "state": "ADMITTED"}
        print(json.dumps(admission, sort_keys=True), flush=True)
        test_nodes((node,), folder / f"witness-{index}.xml", bounded=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument(
        "stage",
        choices=("documentation", "packaging", "software", "mechanics", "witness", "infrastructure", "release-inputs"),
    )
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    os.environ["PYTHONPATH"] = str(ROOT / "src")
    with tempfile.TemporaryDirectory(prefix="qf-development-") as directory:
        folder = Path(directory)
        if args.stage == "documentation":
            if "README.md" in plan["files"]:
                check_readme_links()
            test_nodes(DOC_TESTS, folder / "documentation.xml")
        elif args.stage == "packaging":
            check_package(folder, installed_check="software" in plan["profiles"])
        elif args.stage == "software":
            static_checks(plan)
            test_nodes(SOFTWARE_TESTS, folder / "software.xml")
        elif args.stage == "mechanics":
            nodes = tuple(node for profile in plan["mechanics"] for node in NUMERICAL_TESTS[profile])
            test_nodes(nodes, folder / "mechanics.xml")
        elif args.stage == "witness":
            run_witnesses(plan, folder)
        elif args.stage == "release-inputs":
            check_release_inputs(plan)
        elif args.stage == "infrastructure":
            if "software" not in plan["profiles"]:
                static_checks(plan)
            workflows = [name for name in plan["files"] if name.startswith(".github/workflows/")
                         and name.endswith((".yml", ".yaml")) and (ROOT / name).is_file()]
            if workflows:
                run("go", "run", "github.com/rhysd/actionlint/cmd/actionlint@v1.7.12", *workflows)
            python("-m", "unittest", "discover", "-s", "tests/development_ci", "-v")


if __name__ == "__main__":
    main()
