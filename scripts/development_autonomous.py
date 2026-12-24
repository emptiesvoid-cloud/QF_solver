"""CI-only registered L01 adapter; one exact node per supervised invocation.

This separate CI entry does not replace the local development controller or
authorize qualification. Its automatic L01 workflow validates the run-bound
manifest and supplies its digest before each supervised case.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import l01_ci_manifest as registration
import l01_ci_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]
NATIVE_GUARDS = ("QF_SOLVER_NO_NATIVE_EXECUTION", "WPC01_NO_NATIVE_EXECUTION",
                 "WPC01_SPATIAL_NO_FEM_TEST", "WPC01_SPATIAL_TERMINAL_REHEARSAL")


def native_guards(environment):
    values = {}
    for index, name in enumerate(NATIVE_GUARDS):
        value = environment.get(name)
        active = (value not in (None, "", "0", "false", "False") if index < 2 else value == "1")
        values[name] = "UNSET" if value is None else "ACTIVE" if active else "INACTIVE"
    return values


def working_hashes(proposal):
    return {name: registration.sha(ROOT / name) for name in proposal["source_files_sha256"]}


def _junit_ok(path, nodeid):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    expected = nodeid.split("::", 1)[1]
    return (len(cases) == 1 and cases[0].get("name") == expected
            and all(cases[0].find(kind) is None for kind in ("failure", "error", "skipped")))


def _validate_primary(primary, target, venv):
    if target == registration.CASES["invalid_connectivity"]:
        value = json.loads((primary / "rejection.json").read_text(encoding="utf-8"))
        if value.get("state") != "EXPECTED_REJECTION" or value.get("solve_called") is not False:
            raise ValueError("public invalid-input rejection is not attested")
        identities = [value]
        results = []
    elif target == registration.CASES["tet4_restart"]:
        names = ("continuous-identity.json", "interrupted-identity.json", "resumed-identity.json")
        identities = [json.loads((primary / name).read_text(encoding="utf-8")) for name in names]
        results = [json.loads((primary / name).read_text(encoding="utf-8"))
                   for name in ("continuous-result.json", "resumed-result.json")]
        report = json.loads((primary / "restart-comparison.json").read_text(encoding="utf-8"))
        if ((primary / "interrupted-result.json").exists() or not (primary / "state.npz").is_file()
                or not 0 < report.get("restart_step", 0) < report.get("total_steps", 0)
                or report.get("checkpoint_sha256") != registration.sha(primary / "state.npz")):
            raise ValueError("restart did not establish an interrupted intermediate checkpoint")
    else:
        identities = [json.loads((primary / "identity.json").read_text(encoding="utf-8"))]
        results = [json.loads((primary / "result.json").read_text(encoding="utf-8"))]
        if not (primary / "comparison.json").is_file():
            raise ValueError("mechanical comparison report is missing")
    for identity in identities:
        origins = identity.get("origins")
        if (not isinstance(origins, dict) or set(origins) != {"qf_solver", "solveur"}
                or not all(Path(path).resolve().is_relative_to(venv) for path in origins.values())):
            raise ValueError("primary output does not attest installed package origins")
    if any(result.get("status") != "PASS" for result in results):
        raise ValueError("primary solver status is not PASS")
    if any(result.get("run_verdict") not in ("PASS", "WARNING") for result in results):
        raise ValueError("primary qualification verdict is missing or blocking")
    return {"run_verdicts": [result.get("run_verdict") for result in results],
            "qualification_warnings": [result.get("qualification_summary", {}).get("warnings", []) for result in results],
            "identities_checked": len(identities), "completed_results": len(results)}


def _linux(command, env, cwd, capture, primary, temporary, seconds, limits, disk_paths):
    env_values = [f"{name}={value}" for name, value in env.items()
                  if name in {*registration.THREADS, *NATIVE_GUARDS, "TMP", "TEMP", "TMPDIR", "MPLCONFIGDIR",
                              "PIP_CACHE_DIR", "PYTHONDONTWRITEBYTECODE",
                              "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "QF_SOLVER_RUN_EVIDENCE",
                              "QF_SOLVER_RUN_RECOVERED_EVIDENCE", "QF_L01_EXECUTE", "QF_L01_OUTPUT_DIR"}]
    capped = [command[0], "-I", "-B", str(ROOT / "scripts/l01_ci_capped_exec.py"),
              "--output", str(capture), "--primary", str(primary), "--temporary", str(temporary),
              "--stream-bytes", str(limits["captured_stream_bytes"]), "--total-bytes", str(limits["captured_total_bytes"]),
              "--minimum-free-bytes", str(limits["minimum_free_bytes"]), "--seconds", str(seconds)]
    for path in disk_paths:
        capped.extend(["--disk-path", str(path)])
    capped.extend(["--", *command])
    supervisor = [sys.executable, "-B", str(ROOT / "scripts/l01_ci_linux_bounded.py"),
                  "--seconds", str(seconds), "--memory-bytes", str(limits["memory_bytes"]),
                  "--pids", str(limits["processes"]), "--cpu-quota-us", str(limits["linux_cpu_quota_us"]),
                  "--cpu-period-us", str(limits["linux_cpu_period_us"]), "--", "/usr/bin/env", *env_values, *capped]
    result = subprocess.run(supervisor, cwd=cwd, text=True, capture_output=True, timeout=seconds + 20, check=False)
    (capture.parent / "supervisor-stdout.log").write_text(result.stdout, encoding="utf-8")
    (capture.parent / "supervisor-stderr.log").write_text(result.stderr, encoding="utf-8")
    lines = result.stdout.strip().splitlines()
    if not lines:
        raise ValueError(f"Linux supervisor produced no receipt (exit {result.returncode})")
    report = json.loads(lines[-1])
    observation = json.loads((capture / "observation.json").read_text(encoding="utf-8"))
    if (report.get("status") != "completed" or report.get("memory_limit_bytes") != limits["memory_bytes"]
            or report.get("pids_limit") != limits["processes"] or report.get("cpu_max") != "200000 100000"
            or report.get("remaining_processes") != 0 or report.get("cgroup_cleanup") != "removed"
            or report.get("timed_out") or report.get("violation") or observation.get("stop_reason")):
        raise ValueError(f"Linux cgroup did not attest its limits and cleanup: {report}")
    return {"platform": "linux", "command": supervisor, "exit_code": result.returncode,
            "hard_cgroup": report, "observations": observation}


def _windows(command, env, cwd, capture, primary, temporary, seconds, limits, disk_paths):
    from development_autonomous_l01_windows import run

    report = run(command, cwd=cwd, environment=env, output_dir=capture,
                 disk_paths=[ROOT, cwd, capture, primary, temporary, *disk_paths], seconds=seconds,
                 memory=limits["memory_bytes"], processes=limits["processes"],
                 stream_limit=limits["captured_stream_bytes"], total_limit=limits["captured_total_bytes"],
                 disk_floor=limits["minimum_free_bytes"], temporary_dirs=[temporary], archive_dirs=[primary])
    if (report["job_commit_limit_bytes"] != limits["memory_bytes"] or report["active_processes_after"] != 0
            or report["active_process_limit"] != limits["processes"] or report["stop_reason"]):
        raise ValueError(f"Windows job did not attest its limits and cleanup: {report}")
    return {"platform": "windows", "command": command, **report}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", required=True, choices=("l01_ci",))
    parser.add_argument("--target", required=True, choices=tuple(registration.CASES.values()))
    parser.add_argument("--reason", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--from-sdist", type=Path, required=True)
    parser.add_argument("--cell", choices=registration.CELLS, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--wheel-path", choices=("direct", "from-sdist"), required=True)
    parser.add_argument("--case-output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, required=True)
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_ACTIONS") != "true" or len(args.reason.strip()) < 8:
        raise ValueError("registered L01 CI requires the GitHub route and a diagnostic reason")
    if registration.actual_cell() != args.cell:
        raise ValueError("case runtime differs from its registered matrix cell")
    guards = native_guards(os.environ)
    if "ACTIVE" in guards.values():
        raise ValueError(f"native execution guard is active: {guards}")
    if not 0 < args.seconds <= registration.LIMITS["case_seconds"]:
        raise ValueError("case deadline differs from the registered envelope")
    approved = os.environ.get("L01_VALIDATED_MANIFEST_SHA256", "")
    if not approved or approved != registration.sha(args.manifest):
        raise ValueError("verified L01 manifest digest is absent or differs")
    raw = args.manifest.read_bytes()
    proposal = json.loads(raw)
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    registration.verify(ROOT, event, registration.runtime(), proposal, args.direct, args.from_sdist, args.cell)
    before = working_hashes(proposal)
    receipt = json.loads(args.preflight.read_text(encoding="utf-8"))
    entry = receipt["wheel_paths"][args.wheel_path]
    if (receipt.get("state") != "PREFLIGHT_PASS" or receipt.get("bodies_executed") is not False
            or receipt.get("cell") != args.cell
            or receipt.get("manifest_sha256") != approved
            or [item["nodeid"] for item in entry["collections"]] != list(registration.CASES.values())
            or entry["wheel_sha256"] != proposal["wheels"][args.cell][args.wheel_path]["sha256"]):
        raise ValueError("preflight receipt is missing, incomplete or does not bind this wheel and node")
    cwd, venv = Path(entry["cwd"]).resolve(strict=True), Path(entry["venv"]).resolve(strict=True)
    python, temp = Path(entry["python"]), Path(entry["temp"]).resolve(strict=True)
    if cwd == ROOT or ROOT in cwd.parents or venv not in python.absolute().parents:
        raise ValueError("registered environment or working directory is invalid")
    output = args.case_output.resolve()
    if output == ROOT or ROOT in output.parents or output.exists():
        raise ValueError("case output must be new and outside the checkout")
    disk_paths = [ROOT, cwd, venv, temp, output.parent, args.direct.parent, args.from_sdist.parent,
                  Path(sys.executable).resolve().parent]
    free_before = preflight.free_disk(disk_paths)
    output.mkdir(parents=True, exist_ok=False)
    primary, capture = output / "primary", output / "capture"
    primary.mkdir()
    capture.mkdir()
    reservation = {"state": "RESERVED", "nodeid": args.target, "wheel_path": args.wheel_path,
                   "reason": args.reason, "manifest_sha256": approved, "input_working_sha256": before}
    (output / "reservation.json").write_text(json.dumps(reservation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    path, function = args.target.split("::", 1)
    node = str(ROOT / path) + "::" + function
    case = next(name for name, value in registration.CASES.items() if value == args.target)
    junit = output / "junit.xml"
    command = [str(python), "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "pythonpath=",
               "--rootdir", str(ROOT), "--basetemp", str(temp / ("case-" + case)), "--junitxml=" + str(junit), node]
    env = preflight.environment(temp, proposal["registry"])
    env.update({"QF_L01_EXECUTE": "1", "QF_L01_OUTPUT_DIR": str(primary)})
    result, after, primary_check, failure = None, None, None, None
    try:
        if native_guards(env) != guards:
            raise ValueError("native guard states changed in the child environment")
        if sys.platform.startswith("linux"):
            result = _linux(command, env, cwd, capture, primary, temp, args.seconds,
                            proposal["registry"]["limits"], disk_paths)
        elif os.name == "nt":
            result = _windows(command, env, cwd, capture, primary, temp, args.seconds,
                              proposal["registry"]["limits"], disk_paths)
        else:
            raise ValueError("unsupported L01 CI host")
        after = working_hashes(proposal)
        registration.verify(ROOT, event, registration.runtime(), proposal, args.direct, args.from_sdist, args.cell)
        if after != before:
            raise ValueError("source/test inputs changed during the case")
        if result["exit_code"] != 0 or not _junit_ok(junit, args.target):
            raise ValueError("supervisor exit or JUnit case did not pass")
        primary_check = _validate_primary(primary, args.target, venv)
    except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
        failure = f"{type(exc).__name__}: {exc}"
    successful = failure is None
    record = {"schema": "qf-l01-ci-case-v1", "state": "PASS" if successful else "FAIL", "nodeid": args.target,
              "command": command, "wheel_path": args.wheel_path, "wheel_sha256": entry["wheel_sha256"],
              "source_commit": proposal["sha"], "source_tree": proposal["merge_tree"], "manifest_sha256": approved,
              "cell": args.cell,
              "run_id": proposal["run_id"], "run_attempt": proposal["run_attempt"], "pr": proposal["pr"],
              "workflow_sha256": proposal["l01_workflow_sha256"], "python": sys.version.split()[0],
              "platform": sys.platform, "preflight_sha256": registration.sha(args.preflight),
              "environment_inventory_before": entry["environment_inventory"], "primary_check": primary_check,
              "input_working_sha256_before": before, "input_working_sha256_after": after,
              "native_guard_states": guards, "free_disk_bytes_before": free_before,
              "failure": failure, "supervisor": result,
              "outputs_sha256": {p.relative_to(output).as_posix(): registration.sha(p)
                                 for p in output.rglob("*") if p.is_file()}}
    (output / "receipt.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"state": record["state"], "receipt": str(output / "receipt.json")}))
    return 0 if successful else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b4b":
        sys.path.insert(0, str(ROOT / "research/l02_b4b"))
        from supervise import registered_case

        raise SystemExit(registered_case(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b1":
        import development_autonomous_l02_b1

        raise SystemExit(development_autonomous_l02_b1.main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "l02-a3-bis":
        import development_autonomous_l02_a3_bis
        try:
            raise SystemExit(development_autonomous_l02_a3_bis.main(sys.argv[2:]))
        except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
            print(f"L02-A3-bis development case refused: {exc}", file=sys.stderr)
            raise SystemExit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "l02-a3":
        import development_autonomous_l02_a3
        try:
            raise SystemExit(development_autonomous_l02_a3.main(sys.argv[2:]))
        except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
            print(f"L02-A3 development case refused: {exc}", file=sys.stderr)
            raise SystemExit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b3c":
        import development_autonomous_l02_b3c

        raise SystemExit(development_autonomous_l02_b3c.main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "l02-a2":
        import development_autonomous_l02_a2
        try:
            raise SystemExit(development_autonomous_l02_a2.main(sys.argv[2:]))
        except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
            print(f"L02-A2 development case refused: {exc}", file=sys.stderr)
            raise SystemExit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b2b":
        import development_autonomous_l02_b2b
        try:
            raise SystemExit(development_autonomous_l02_b2b.main(sys.argv[2:]))
        except (OSError, KeyError, ValueError, RuntimeError, ET.ParseError, subprocess.SubprocessError) as exc:
            print(f"L02-B2b development case refused: {exc}", file=sys.stderr)
            raise SystemExit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "l02-a1-bis":
        import development_autonomous_l02_a1_bis
        try:
            raise SystemExit(development_autonomous_l02_a1_bis.main(sys.argv[2:]))
        except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
            print(f"L02-A1 bis development case refused: {exc}", file=sys.stderr)
            raise SystemExit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b3e":
        sys.path.insert(0, str(ROOT / "research" / "l02_b3e"))
        import launcher

        raise SystemExit(launcher.main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b3b":
        import development_autonomous_l02_b3b

        raise SystemExit(development_autonomous_l02_b3b.main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "l02-b4":
        import development_autonomous_l02_b4

        raise SystemExit(development_autonomous_l02_b4.main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "l02-a1":
        # Explicit local development scope; the automatic L01 route is unchanged.
        import development_autonomous_l02_a1
        try:
            raise SystemExit(development_autonomous_l02_a1.main(sys.argv[2:]))
        except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
            print(f"L02-A1 development case refused: {exc}", file=sys.stderr)
            raise SystemExit(2)
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
        print(f"L01 CI case refused: {exc}", file=sys.stderr)
        raise SystemExit(2)
