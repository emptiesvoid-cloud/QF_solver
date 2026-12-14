"""Owner-authorized continuation of L02-A1; exact nodes and fresh reservations."""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile

from development_autonomous_l02_a1 import (
    BASE, TREE, GUARDS, digest, environment, exclusive, git, read, require,
    series_remaining, supervised, write,
)

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ROOT / "research/l02_a1"
BENCH = ROOT / "research/l02_a1_bis"
REVIEWED = "7160e7e164adbd81e9134fcf95f7f074d9ab2da0"
BRANCH = "emptiesvoid-cloud/l02-a1-bis-capture"
WHEEL_HASH = "c9d77d5826e0b99c4572634b68bde8b6eb8f52e98f5cde736fd55175c7650b94"
ARCHIVE_HASH = "481287b6d5d55d2219b002d01fd805ed389f2e362c501457c721b62fabaf4ad2"
MODELS = {"B": ("hex8_16.json", "fb9ca6808ec32bfb6729aad42db7a7dd49f0501509ab3d6e38164daeac4c5277"),
          "D": ("j7_4.json", "c3356558b6f3594679490dab647c589a7b1ff33f48fef66d4ccaf9a830630c58")}
TEST = "tests/l02_a1_bis/test_capture.py"
NODES = {case: f"{TEST}::test_{case.lower()}" for case in ("B0", "D0", "B3", "D3")}
SYNTHETIC = [f"{TEST}::test_capture_preserves_guard"] + [
    f"tests/l01/test_controller_synthetic.py::{name}" for name in (
        "test_job_timeout_kills_descendant_and_produces_receipt",
        "test_job_enforces_memory_limit", "test_job_enforces_process_limit")]
BUDGETS = {"seconds_per_case": 600, "series_seconds": 3600, "job_commit_bytes": 4 * 1024**3,
           "job_processes": 256, "blas_threads": 1, "minimum_free_bytes": 1024**3,
           "stream_bytes": 8 * 1024**2, "total_output_bytes": 16 * 1024**2,
           "temporary_soft_bytes": 256 * 1024**2, "archive_soft_bytes": 64 * 1024**2}
FILES = [
    TEST, "tests/l01/test_controller_synthetic.py", "research/l02_a1/pytest.ini",
    "research/l02_a1/compare.py", "scripts/development_autonomous.py",
    "scripts/development_autonomous_l02_a1.py", "scripts/development_autonomous_l02_a1_bis.py",
    "scripts/development_autonomous_l01_windows.py", "scripts/ci_windows_job_synthetic.py",
    "research/l02_a1_bis/capture.py", "research/l02_a1_bis/run_case.py",
    "research/l02_a1_bis/diagnose.py",
]


def model_bytes(case):
    name, expected = MODELS[case[0]]
    path = HISTORICAL / "models" / name
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, "historical model digest: " + name)
    if case.endswith("0"):
        return data
    model = json.loads(data)
    model["analysis"].setdefault("parameters", {})["experimental_direct_refinement_steps"] = 3
    return (json.dumps(model, indent=2, allow_nan=False) + "\n").encode()


def registration(python, wheel, historical, output):
    require(digest(wheel) == WHEEL_HASH, "frozen wheel hash")
    require(digest(historical) == ARCHIVE_HASH, "historical archive hash")
    with zipfile.ZipFile(wheel) as archive:
        installed = {name: sha256(archive.read(name)).hexdigest() for name in archive.namelist()
                     if name.startswith(("qf_solver/", "solveur/")) and not name.endswith("/")}
    return {
        "schema": "qf-l02-a1-bis-v1", "root": str(ROOT), "branch": BRANCH,
        "baseline_commit": BASE, "baseline_tree": TREE, "reviewed_evidence_head": REVIEWED,
        "python": str(Path(python).resolve()), "wheel": str(Path(wheel).resolve()),
        "historical_archive": str(Path(historical).resolve()), "output_root": str(Path(output).resolve()),
        "wheel_sha256": WHEEL_HASH, "historical_archive_sha256": ARCHIVE_HASH,
        "installed_product": installed, "nodeids": NODES, "budgets": BUDGETS,
        "max_native_calls": 4, "attempts_per_node": 1, "automatic_retries": 0,
        "residual_failure_tolerance": 1e-7, "j7_balance_limit": 1e-10,
        "refinement_steps": 3, "qualification": "NOT_PROMOTED",
        "models_sha256": {case: sha256(model_bytes(case)).hexdigest() for case in NODES},
        "sources_sha256": {name: digest(ROOT / name) for name in FILES},
    }


def verify(manifest):
    m = read(manifest)
    require(m == registration(m["python"], m["wheel"], m["historical_archive"], m["output_root"]),
            "manifest, model, wheel or source identity mismatch")
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT, "canonical checkout")
    require(git("branch", "--show-current") == BRANCH, "wrong branch")
    require(git("rev-parse", f"{BASE}^{{tree}}") == TREE, "product tree")
    subprocess.run(["git", "merge-base", "--is-ancestor", REVIEWED, "HEAD"], cwd=ROOT, check=True)
    require(not git("diff", "--name-only", BASE, "HEAD", "--", "src", "pyproject.toml"),
            "bench checkout differs from frozen product")
    require(not git("status", "--porcelain", "--", "src", "pyproject.toml"), "dirty product sources")
    require(Path(m["python"]).is_file(), "missing installed interpreter")
    site = Path(m["python"]).parent.parent / "Lib/site-packages"
    for package in ("solveur", "qf_solver"):
        installed = {p.relative_to(site).as_posix() for p in (site / package).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts}
        require(installed == {name for name in m["installed_product"] if name.startswith(package + "/")},
                f"installed file inventory differs from wheel: {package}")
    for path, expected in m["installed_product"].items():
        require(digest(site / path) == expected, "installed product changed: " + path)
    for path in (ROOT, Path(m["output_root"])):
        require(shutil.disk_usage(path).free >= BUDGETS["minimum_free_bytes"], "insufficient disk space")
    for guard in GUARDS:
        require(os.environ.get(guard, "") in ("", "0", "false", "False"), "native guard active: " + guard)
    return m


def pytest_command(m, node, *flags):
    file, function = node.split("::")
    return [m["python"], "-I", "-B", "-m", "pytest", "-c", str(HISTORICAL / "pytest.ini"),
            "--rootdir", str(ROOT), "--import-mode=importlib", "-q", *flags,
            str(ROOT / file) + "::" + function]


def preflight(manifest, m):
    root = Path(m["output_root"])
    work = root / "preflight"
    work.mkdir()
    temp = work / "tmp"
    temp.mkdir()
    env = environment(m, temp)
    with zipfile.ZipFile(m["historical_archive"]) as historical:
        missing = {}
        for case in "BD":
            prefix = f"source/research/l02_a1/evidence/{case}/primary/"
            names = sorted(name.removeprefix(prefix) for name in historical.namelist()
                           if name.startswith(prefix))
            require(names == ["identity.json", "reservation.json"], "unexpected B/D archive inventory")
            missing[case] = names
    outcomes = {}
    for index, (node, collecting) in enumerate([(n, True) for n in NODES.values()]
                                                + [(n, False) for n in SYNTHETIC]):
        flags = ["--collect-only"] if collecting else ["--basetemp", str(temp / str(index))]
        result = subprocess.run(pytest_command(m, node, *flags), cwd=root, env=env,
                                capture_output=True, text=True, timeout=90)
        (work / f"check-{index}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        require(result.returncode == 0, f"preflight failed: {node}\n{result.stdout}{result.stderr}")
        if collecting:
            require([line.strip() for line in result.stdout.splitlines() if "::test_" in line] == [node],
                    "node is not uniquely collectable: " + node)
        outcomes[node] = {"collected_only": collecting, "exit_code": result.returncode}
    write(root / "preflight.json", {"state": "PREFLIGHT_PASS", "manifest_sha256": digest(manifest),
                                   "checks": outcomes, "historical_primary_inventory": missing,
                                   "native_api_calls": 0})


def reserve_and_run(manifest, m, case, reason, diagnostic=False):
    root = Path(m["output_root"])
    preflight_path = root / "preflight.json"
    preflight = read(preflight_path)
    require(preflight["state"] == "PREFLIGHT_PASS" and preflight["manifest_sha256"] == digest(manifest),
            "missing or stale preflight")
    with exclusive(root / "l02-a1-bis.lock"):
        remaining = series_remaining(m, root)
        prefix = "diagnostic-" if diagnostic else ""
        attempt = root / (prefix + case)
        if diagnostic:
            prior = root / case
            receipt = read(prior / "receipt.json")
            for name in ("operands.npz", "guard.json"):
                require(digest(prior / "primary" / name) == receipt["files_sha256"]["primary/" + name],
                        "capture integrity: " + name)
        elif case.endswith("3"):
            prior = root / ("diagnostic-" + case[0] + "0")
            receipt = read(prior / "receipt.json")
            result = prior / "primary/diagnostic.json"
            require(receipt["state"] == "OBSERVED" and
                    digest(result) == receipt["files_sha256"]["primary/diagnostic.json"] and
                    read(result)["recommend_opt_in_trial"], "no supporting frozen diagnostic")
        attempt.mkdir()
        primary = attempt / "primary"
        primary.mkdir()
        temp = attempt / "tmp"
        temp.mkdir()
        reservation = {"case": case, "attempt": 1, "reason": reason, "nodeid": NODES[case],
                       "manifest_sha256": digest(manifest), "preflight_sha256": digest(preflight_path),
                       "model_sha256": m["models_sha256"][case], "native_call": not diagnostic}
        if case.endswith("3") and not diagnostic:
            reservation["supporting_diagnostic_sha256"] = digest(result)
        write(primary / "reservation.json", reservation)
        env = environment(m, temp)
        if diagnostic:
            cmd = [m["python"], "-I", "-B", str(BENCH / "diagnose.py"),
                   str(prior / "primary"), str(primary)]
        else:
            (primary / "model.json").write_bytes(model_bytes(case))
            env.update(L02_CASE=case, L02_OUTPUT=str(primary), L02_MANIFEST=str(manifest),
                       L02_NODEID=NODES[case])
            cmd = pytest_command(m, NODES[case], "--junitxml", str(attempt / "junit.xml"),
                                 "--basetemp", str(temp / "pytest"))
        observation = None
        problem = None
        try:
            observation = supervised(m, cmd, env, attempt, min(BUDGETS["seconds_per_case"], remaining))
            require(not observation["stop_reason"] and observation["active_processes_after"] == 0
                    and observation["job_commit_limit_bytes"] == BUDGETS["job_commit_bytes"]
                    and observation["active_process_limit"] == BUDGETS["job_processes"],
                    "supervisor bounds or cleanup failed")
            if diagnostic:
                require(observation["exit_code"] == 0 and (primary / "diagnostic.json").is_file(),
                        "offline diagnostic failed")
            else:
                cases = list(ET.parse(attempt / "junit.xml").getroot().iter("testcase"))
                require(len(cases) == 1 and cases[0].get("name") == NODES[case].split("::")[1]
                        and cases[0].find("skipped") is None, "native node absent or skipped")
                guard = read(primary / "guard.json")
                require(guard["guard_inputs"]["same_reduction_objects"]
                        and len(guard["guards"]) == 1 and len(guard["reductions"]) == 1
                        and guard["backends"] == ["scipy"], "unexpected static solve path")
                require(digest(primary / "operands.npz") == guard["operands_sha256"], "operands digest")
                if observation["exit_code"] == 1:
                    require(cases[0].find("failure") is not None
                            and guard["guards"][0]["decision"].startswith("REJECT_")
                            and guard["exception"]["type"].endswith(".NumericalConvergenceError")
                            and not (primary / "api_return.json").exists(), "unexpected native failure")
                else:
                    require(observation["exit_code"] == 0 and (primary / "api_return.json").is_file(),
                            "missing public result")
            verify(manifest)
        except Exception as error:
            problem = repr(error)
        record = {"case": case, "state": "FAILED" if problem else "OBSERVED", "error": problem,
                  "native_api_calls_started": int((primary / "identity.json").is_file()),
                  "supervisor": observation, "command": cmd, "manifest_sha256": digest(manifest),
                  "elapsed_series_seconds": time.monotonic() - read(root / "series.json")["series_started_monotonic"],
                  "files_sha256": {p.relative_to(attempt).as_posix(): digest(p)
                                   for p in attempt.rglob("*") if p.is_file()}}
        write(attempt / "receipt.json", record)
        print(json.dumps({"case": case, "diagnostic": diagnostic, "state": record["state"], "error": problem,
                          "receipt": str(attempt / "receipt.json")}))
        return int(problem is not None)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "preflight", "run", "diagnose"])
    parser.add_argument("--worktree", required=True, choices=["l02_a1_bis"])
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--python")
    parser.add_argument("--wheel")
    parser.add_argument("--historical")
    parser.add_argument("--target")
    parser.add_argument("--reason")
    args = parser.parse_args(argv)
    manifest = args.manifest.resolve()
    if args.action == "freeze":
        require(not manifest.exists(), "manifest already exists")
        write(manifest, registration(args.python, args.wheel, args.historical, manifest.parent))
    m = verify(manifest)
    if args.action == "preflight":
        preflight(manifest, m)
    if args.action in ("run", "diagnose"):
        require(args.target in NODES.values(), "unregistered exact nodeid")
        require(args.reason and len(args.reason.strip()) >= 8, "diagnostic reason required")
        case = next(case for case, node in NODES.items() if node == args.target)
        return reserve_and_run(manifest, m, case, args.reason, args.action == "diagnose")
    return 0
