"""Run both registered L01 wheel paths within one 600-second CI suite."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import l01_ci_manifest as registration
import l01_ci_preflight as preflight
from ci_verify_pr_identity import authenticate_manifest

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--from-sdist", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cell-os", choices=("ubuntu-latest", "windows-latest"), required=True)
    parser.add_argument("--cell-python", choices=("3.10", "3.11", "3.12", "3.13"), required=True)
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("L01 mechanical CI requires the protected GitHub route")
    expected_os = "windows-latest" if os.name == "nt" else "ubuntu-latest" if sys.platform.startswith("linux") else None
    if expected_os != args.cell_os or f"{sys.version_info.major}.{sys.version_info.minor}" != args.cell_python:
        raise ValueError("runtime does not match the registered matrix cell")
    cell = f"{args.cell_os}__{args.cell_python}"
    raw = args.manifest.read_bytes()
    proposal = authenticate_manifest(raw, os.environ["QF_CI_L01_AUTH_SECRET"], os.environ["QF_CI_L01_MANIFEST_SIGNATURE"])
    digest = registration.sha(args.manifest)
    if os.environ.get("L01_AUTHORIZED_MANIFEST_SHA256") != digest:
        raise ValueError("approved manifest digest differs")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    registration.verify(ROOT, event, registration.runtime(), proposal, args.direct, args.from_sdist, cell)
    collected = json.loads(args.preflight.read_text(encoding="utf-8"))
    if (collected.get("state") != "PREFLIGHT_PASS" or collected.get("manifest_sha256") != digest
            or collected.get("cell") != cell
            or collected.get("bodies_executed") is not False):
        raise ValueError("unmatched no-FEM preflight")
    out = args.output.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        raise ValueError("suite output must be new and outside the checkout")
    preflight.free_disk([ROOT, out.parent, args.direct.parent, args.from_sdist.parent])
    out.mkdir()
    started, records = time.monotonic(), []
    budget = proposal["registry"]["limits"]["suite_seconds_both_wheels"]
    for label in proposal["registry"]["wheel_paths"]:
        wheel_dir = out / label
        wheel_dir.mkdir()
        for case, nodeid in registration.CASES.items():
            remaining = budget - (time.monotonic() - started)
            if remaining < 1:
                records.append({"case": case, "wheel_path": label, "state": "NOT_RUN_SUITE_TIMEOUT"})
                continue
            seconds = min(proposal["registry"]["limits"]["case_seconds"], int(remaining))
            case_dir = wheel_dir / case
            command = [sys.executable, "-B", str(ROOT / "scripts/development_autonomous.py"),
                       "--worktree", "l01_ci", "--target", nodeid, "--reason", "Registered installed-wheel L01 witness",
                       "--manifest", str(args.manifest), "--direct", str(args.direct), "--from-sdist", str(args.from_sdist),
                       "--cell", cell,
                       "--preflight", str(args.preflight), "--wheel-path", label, "--case-output", str(case_dir),
                       "--seconds", str(seconds)]
            try:
                child = subprocess.run(command, cwd=collected["wheel_paths"][label]["cwd"],
                                       text=True, capture_output=True, timeout=seconds + 25, check=False)
                status = "PASS" if child.returncode == 0 else "FAIL"
                entry = {"case": case, "wheel_path": label, "state": status, "exit_code": child.returncode,
                         "controller_stdout": child.stdout[-4000:], "controller_stderr": child.stderr[-4000:]}
            except subprocess.TimeoutExpired:
                entry = {"case": case, "wheel_path": label, "state": "CONTROLLER_TIMEOUT"}
            if (case_dir / "receipt.json").is_file():
                entry["receipt_sha256"] = registration.sha(case_dir / "receipt.json")
            records.append(entry)
    environment_checks = {}
    for label, item in collected["wheel_paths"].items():
        observed = preflight.inventory(Path(item["venv"]))
        environment_checks[label] = {"before": item["environment_inventory"], "after": observed,
                                     "unchanged": observed == item["environment_inventory"]}
    registration.verify(ROOT, event, registration.runtime(), proposal, args.direct, args.from_sdist, cell)
    elapsed = time.monotonic() - started
    passed = (len(records) == 16 and all(r["state"] == "PASS" for r in records)
              and all(r["unchanged"] for r in environment_checks.values()) and elapsed <= budget)
    report = {"schema": "qf-l01-ci-suite-v1", "state": "PASS" if passed else "FAIL", "cell_os": args.cell_os,
              "cell_python": args.cell_python, "source_commit": proposal["sha"], "source_tree": proposal["merge_tree"],
              "manifest_sha256": digest, "elapsed_seconds_both_wheels": elapsed, "suite_limit_seconds": budget,
              "records": records, "environment_checks": environment_checks}
    (out / "suite.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"state": report["state"], "report": str(out / "suite.json")}))
    return 0 if passed else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        print(f"L01 CI suite refused: {exc}", file=sys.stderr)
        raise SystemExit(2)
