"""Prepare and validate a run-bound manifest for the L01 automatic CI policy."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from ci_verify_pr_identity import check

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "tests/l01/ci-registry.json"
WORKFLOW = ".github/workflows/l01-mechanical-ci.yml"
CASES = {
    "tet4_uniaxial": "tests/l01/test_native_tet4.py::test_installed_wheel_tet4",
    "tet10_vertex": "tests/l01/test_native_remaining.py::test_installed_wheel_witness[tet10_vertex]",
    "mitc4_membrane": "tests/l01/test_native_remaining.py::test_installed_wheel_witness[mitc4_membrane]",
    "tet4_modal": "tests/l01/test_native_remaining.py::test_installed_wheel_witness[tet4_modal]",
    "tet4_modal_three": "tests/l01/test_native_remaining.py::test_installed_wheel_witness[tet4_modal_three]",
    "tet4_newmark": "tests/l01/test_native_remaining.py::test_installed_wheel_witness[tet4_newmark]",
    "tet4_restart": "tests/l01/test_restart_wheel.py::test_newmark_interruption_resume",
    "invalid_connectivity": "tests/l01/test_invalid_wheel.py::test_rejects_bad_connectivity",
}
LIMITS = {"case_seconds": 60, "suite_seconds_both_wheels": 600, "memory_bytes": 4294967296,
          "processes": 256, "linux_cpu_quota_us": 200000, "linux_cpu_period_us": 100000,
          "captured_stream_bytes": 8388608, "captured_total_bytes": 16777216,
          "minimum_free_bytes": 1073741824}
THREADS = {name: "1" for name in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "OPENBLAS_NUM_THREADS",
                                   "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
                                   "BLIS_NUM_THREADS", "TBB_NUM_THREADS")}
CRITERIA = {"nonzero_relative_max": 1e-8, "restart_history_normalized_max": 1e-8,
            "restart_time_absolute_s": 1e-14, "tet4_zero_displacement_m": 1e-16,
            "tet4_zero_strain": 1e-16, "tet4_zero_stress_pa": 1e-6, "balance_normalized_max": 1e-8,
            "cross_platform_normalized_max": 1e-8}
CELLS = tuple(f"{system}__{version}" for system in ("ubuntu-latest", "windows-latest")
              for version in ("3.10", "3.11", "3.12", "3.13"))
WHEEL_NAME = "qf_solver-0.3.0-py3-none-any.whl"


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def actual_cell():
    system = "windows-latest" if os.name == "nt" else "ubuntu-latest" if sys.platform.startswith("linux") else None
    result = f"{system}__{sys.version_info.major}.{sys.version_info.minor}"
    if result not in CELLS:
        raise ValueError("unsupported L01 operating system or Python version")
    return result


def registry(root):
    data = json.loads((root / REGISTRY).read_text(encoding="utf-8"))
    if (data.get("schema") != "qf-l01-ci-registration-v1" or data.get("scope") != "DEVELOPMENT_L01_ONLY"
            or data.get("cases") != CASES
            or data.get("limits") != LIMITS or data.get("operating_systems") != ["ubuntu-latest", "windows-latest"]
            or data.get("python_versions") != ["3.10", "3.11", "3.12", "3.13"]
            or data.get("wheel_paths") != ["direct", "from-sdist"]):
        raise ValueError("L01 registered cases, matrix or budgets differ")
    if (data.get("thread_environment") != THREADS or data.get("criteria") != CRITERIA
            or data.get("qualification") != "development only; numerical pass does not promote qualification"):
        raise ValueError("L01 numerical thread settings or prospective criteria differ")
    return data


def _git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root, text=True).strip()


def _blob_sha(root, path):
    raw = subprocess.check_output(["git", "--no-replace-objects", "show", f"HEAD:{path}"], cwd=root)
    return hashlib.sha256(raw).hexdigest()


def _files(root):
    raw = subprocess.check_output(["git", "--no-replace-objects", "ls-files", "-z", "--", "tests/l01",
                                   "scripts/l01_ci_*.py", "scripts/ci_linux*.py",
                                   "scripts/ci_windows_job_synthetic.py", "scripts/development_autonomous_l01_windows.py",
                                   "scripts/development_autonomous.py", "scripts/ci_verify_pr_identity.py", WORKFLOW], cwd=root)
    paths = sorted(raw.decode("utf-8").split("\0"))
    result = {name: _blob_sha(root, name) for name in paths if name and (root / name).is_file()}
    if REGISTRY not in result or WORKFLOW not in result:
        raise ValueError("L01 registration or workflow missing from source inventory")
    return result


def identity(root, event, runtime):
    """Construct the registered source and workflow identity for this CI run."""
    if Path(_git(root, "rev-parse", "--show-toplevel")).resolve() != root.resolve():
        raise ValueError("L01 CI checkout is not the Git root")
    data = registry(root)
    if (runtime.get("event") not in {"pull_request", "push"} or runtime.get("repository") != "emptiesvoid-cloud/QF_solver"
            or event.get("repository", {}).get("full_name") != "emptiesvoid-cloud/QF_solver"):
        raise ValueError("L01 CI event or repository is not authorized")
    merge = _git(root, "rev-parse", "HEAD")
    parents = _git(root, "show", "-s", "--format=%P", "HEAD").split()
    if runtime.get("sha") != merge:
        raise ValueError("L01 CI checkout differs from the event commit")
    run_id, attempt = int(runtime["run_id"]), int(runtime["run_attempt"])
    if run_id <= 0 or attempt <= 0:
        raise ValueError("L01 CI run and attempt must be positive")
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    if runtime["event"] == "pull_request":
        pr = event.get("pull_request", {})
        if (event.get("action") not in {"opened", "reopened", "synchronize"}
                or pr.get("base", {}).get("ref") != "0.3.0"
                or pr.get("base", {}).get("repo", {}).get("full_name") != "emptiesvoid-cloud/QF_solver"
                or pr.get("head", {}).get("repo", {}).get("full_name") != "emptiesvoid-cloud/QF_solver"):
            raise ValueError("L01 CI requires an authorized same-repository PR targeting 0.3.0")
        number, base, head = event.get("number"), pr["base"]["sha"], pr["head"]["sha"]
        if (type(number) is not int or number <= 0 or runtime.get("ref") != f"refs/pull/{number}/merge"
                or parents != [base, head]):
            raise ValueError("L01 CI PR merge identity differs from its event")
        event_identity = {"pr": number, "base_ref": "0.3.0", "base": base, "head": head}
    else:
        before = event.get("before")
        if (event.get("ref") != "refs/heads/0.3.0" or runtime.get("ref") != event.get("ref")
                or event.get("after") != merge or event.get("created") is not False
                or event.get("deleted") is not False or event.get("forced") is not False
                or not isinstance(before, str) or len(before) != 40
                or any(c not in "0123456789abcdef" for c in before) or before == "0" * 40):
            raise ValueError("L01 CI push identity is not an allowed 0.3.0 update")
        try:
            _git(root, "merge-base", "--is-ancestor", before, merge)
        except subprocess.CalledProcessError as exc:
            raise ValueError("L01 CI push previous commit is not an ancestor") from exc
        event_identity = {"pr": None, "base_ref": "0.3.0", "before": before, "tree": tree}
    if _git(root, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError("L01 CI checkout must be clean")
    return {"schema": "qf-l01-ci-manifest-v1", "event": runtime["event"], "repository": "emptiesvoid-cloud/QF_solver",
            **event_identity, "ref": runtime["ref"], "sha": merge,
            "parents": parents, "merge_tree": tree,
            "run_id": run_id, "run_attempt": attempt,
            "workflow_sha256": {name: _blob_sha(root, name) for name in (".github/workflows/quality.yml", ".github/workflows/docs-tests.yml")},
            "l01_workflow_sha256": _blob_sha(root, WORKFLOW), "source_files_sha256": _files(root),
            "registry": data,
            "command_template": ["{venv_python}", "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                 "-o", "pythonpath=", "--rootdir", "{checkout}", "--basetemp", "{case_temp}",
                                 "--junitxml={junit}", "{exact_nodeid}"],
            "authorization": "automatic L01 development CI policy; no signature or human approval claimed"}


def wheel_info(root, wheel):
    path = Path(wheel).resolve(strict=True)
    if root.resolve() in path.parents or path.name != WHEEL_NAME or not path.is_file():
        raise ValueError("L01 wheels must have the registered name and be files outside the checkout")
    return {"name": path.name, "sha256": sha(path), "bytes": path.stat().st_size}


def prepare(root, event, runtime, wheels):
    """Produce a run-bound manifest covering separately built wheels in every cell."""
    if set(wheels) != set(CELLS):
        raise ValueError("all eight separately built L01 wheel pairs are required")
    proposal = identity(root, event, runtime)
    proposal["wheels"] = {}
    for cell in CELLS:
        if set(wheels[cell]) != {"direct", "from-sdist"}:
            raise ValueError(f"both wheel paths are required for {cell}")
        proposal["wheels"][cell] = {name: wheel_info(root, path) for name, path in wheels[cell].items()}
    return proposal


def verify(root, event, runtime, proposal, direct, from_sdist, cell):
    if not isinstance(proposal, dict) or proposal.get("schema") != "qf-l01-ci-manifest-v1":
        raise ValueError("unsupported L01 CI manifest")
    check(root, event, proposal, runtime)
    expected = identity(root, event, runtime)
    wheel_records = proposal.get("wheels")
    if not isinstance(wheel_records, dict) or set(wheel_records) != set(CELLS) or cell not in CELLS:
        raise ValueError("L01 proposal does not identify all eight wheel pairs")
    for record in wheel_records.values():
        if (not isinstance(record, dict) or set(record) != {"direct", "from-sdist"}
                or not all(isinstance(item, dict) and set(item) == {"name", "sha256", "bytes"}
                           and item["name"] == WHEEL_NAME
                           and isinstance(item["sha256"], str) and len(item["sha256"]) == 64
                           and all(c in "0123456789abcdef" for c in item["sha256"])
                           and type(item["bytes"]) is int and item["bytes"] > 0 for item in record.values())):
            raise ValueError("invalid wheel metadata in L01 proposal")
    if ({key: value for key, value in proposal.items() if key != "wheels"} != expected
            or wheel_records[cell] != {"direct": wheel_info(root, direct), "from-sdist": wheel_info(root, from_sdist)}):
        raise ValueError("L01 CI proposal differs from checkout, registration, wheel, or runtime")
    return proposal


def runtime():
    return {"event": os.environ.get("GITHUB_EVENT_NAME"), "repository": os.environ.get("GITHUB_REPOSITORY"),
            "ref": os.environ.get("GITHUB_REF"), "sha": os.environ.get("GITHUB_SHA"),
            "run_id": os.environ.get("GITHUB_RUN_ID"), "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("--direct", type=Path)
    parser.add_argument("--from-sdist", type=Path)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--cell", choices=CELLS)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(argv)
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    if args.action == "prepare":
        if args.artifacts is None:
            raise ValueError("wheel artifact root is required")
        wheels = {cell: {label: args.artifacts / ("l01-wheels-" + cell) / label / WHEEL_NAME
                         for label in ("direct", "from-sdist")} for cell in CELLS}
        proposal = prepare(ROOT, event, runtime(), wheels)
        with args.manifest.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(proposal, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({"state": "PREPARED", "sha256": sha(args.manifest)}))
        return 0
    raw = args.manifest.read_bytes()
    manifest = json.loads(raw)
    if args.direct is None or args.from_sdist is None or args.cell is None:
        raise ValueError("both wheels and the exact matrix cell are required")
    verify(ROOT, event, runtime(), manifest, args.direct, args.from_sdist, args.cell)
    digest = sha(args.manifest)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as stream:
            stream.write(f"manifest_sha256={digest}\n")
    print(json.dumps({"state": "VERIFIED_AUTOMATIC_L01", "sha256": digest}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        print(f"L01 CI identity refused: {exc}", file=sys.stderr)
        raise SystemExit(2)
