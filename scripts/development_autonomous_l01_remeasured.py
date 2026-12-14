"""Registered installed-wheel L01 witnesses, one exact case per attempt."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import hashlib
import subprocess
import uuid

import development_autonomous_l01 as common

CASES = ("tet4_uniaxial", "tet10_vertex", "mitc4_membrane", "tet4_modal", "tet4_modal_three", "tet4_newmark", "tet4_restart")
NODES = {case: f"tests/l01/test_native_remaining.py::test_installed_wheel_witness[{case}]" for case in CASES if case not in {"tet4_uniaxial", "tet4_restart"}}
NODES["tet4_uniaxial"] = "tests/l01/test_native_tet4.py::test_installed_wheel_tet4"
NODES["tet4_restart"] = "tests/l01/test_restart_wheel.py::test_newmark_interruption_resume"


def command(manifest, controller_root, case, collect):
    local = dict(manifest)
    local["pytest_temp_collect"] = str(Path(manifest["temp_dir"]) / f"collect-{case}")
    local["pytest_temp_run"] = str(Path(manifest["temp_dir"]) / f"run-{case}")
    junit = controller_root / ".codex/development-runs/l01_remeasured" / case / "attempt-0001/junit.xml"
    cmd = common.pytest_command(local, collect=collect, junit=None if collect else junit)
    path, function = NODES[case].split("::", 1)
    cmd[-1] = str(Path(manifest["source"]["root"]) / path) + "::" + function
    return cmd


def validate(manifest, controller, case):
    if os.name != "nt" or case not in CASES or manifest["nodes"] != NODES:
        raise ValueError("unregistered platform, case or nodeid")
    expected_limits = {"seconds": 60, "suite_seconds": 600, "memory_bytes": 4294967296,
                       "processes": 256, "stream_bytes": 8388608, "total_bytes": 16777216,
                       "minimum_free_bytes": common.FLOOR, "temporary_bytes": 268435456,
                       "archive_bytes": 67108864, "rss_soft_bytes": 4294967296}
    if manifest["limits"] != expected_limits:
        raise ValueError("L01 budget mismatch")
    if manifest.get("attempt_basis") != "instrumentation_change":
        raise ValueError("repeat requires a classified instrumentation change")
    predecessor = manifest["predecessors"][case]
    prior_path = (controller.ROOT / predecessor["path"]).resolve(strict=True)
    if controller.ROOT.resolve() not in prior_path.parents:
        raise ValueError("predecessor receipt escaped controller")
    common.check_hash(prior_path, predecessor["sha256"])
    prior = json.loads(prior_path.read_text(encoding="utf-8"))
    if prior.get("state") != "PASS":
        raise ValueError("predecessor attempt did not finish successfully")
    prior_commit = prior["provenance"]["controller_identity"]["head"]
    prior_adapter = subprocess.check_output(
        ["git", "show", f"{prior_commit}:scripts/development_autonomous_l01_windows.py"], cwd=controller.ROOT
    )
    if hashlib.sha256(prior_adapter).hexdigest() == common.sha(Path(common.job.__file__)):
        raise ValueError("monitoring instrumentation did not change")
    root = Path(manifest["source"]["root"]).resolve(strict=True)
    identity = controller._git_identity(root, expected_branch=manifest["source"]["branch"],
                                        baseline_commit=manifest["source"]["commit"])
    common.check_identity(identity, manifest["source"])
    if controller._native_guard_environment(os.environ)["active_markers"]:
        raise ValueError("explicit no-native marker active")
    for relative, expected in manifest["source_files_sha256"].items():
        path = (root / relative).resolve(strict=True)
        if root not in path.parents:
            raise ValueError("registered source file escapes checkout")
        common.check_hash(path, expected)
    common.check_hash(manifest["source_archive"]["path"], manifest["source_archive"]["sha256"])
    wheel = Path(manifest["wheel"]["path"]).resolve(strict=True)
    common.check_hash(wheel, manifest["wheel"]["sha256"])
    venv = Path(manifest["venv"]).resolve(strict=True)
    if venv not in Path(manifest["python"]).resolve(strict=True).parents:
        raise ValueError("Python executable escaped its registered venv")
    if Path(manifest["site_packages"]).resolve() != (venv / "Lib/site-packages").resolve():
        raise ValueError("site-packages escaped its registered venv")
    common.check_hash(venv / "pyvenv.cfg", manifest["venv_config_sha256"])
    if "include-system-site-packages = false" not in (venv / "pyvenv.cfg").read_text():
        raise ValueError("virtual environment is not isolated")
    common.check_hash(manifest["base_python"], manifest["base_python_sha256"])
    if common.environment_digest(Path(manifest["base_python"]).parent) != manifest["base_python_inventory"]:
        raise ValueError("base Python environment inventory differs")
    if common.environment_digest(venv) != manifest["environment_inventory"]:
        raise ValueError("installed environment inventory differs")
    count = common.verify_wheel_installed(wheel, manifest["site_packages"])
    cwd = Path(manifest["execution_cwd"]).resolve()
    if cwd == root or root in cwd.parents:
        raise ValueError("execution working directory is inside checkout")
    paths = [controller.ROOT, root, venv, Path(manifest["temp_dir"]), Path(manifest["cache_dir"]),
             cwd, Path(manifest["output_root"]), wheel.parent]
    if any(not p.is_dir() for p in paths):
        raise ValueError("registered working directory missing")
    return {"source_identity": identity, "free_disk_bytes": common.check_space(paths),
            "wheel_installed_package_files_checked": count}


def main(argv, controller, registration):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("preflight", "test"))
    parser.add_argument("--worktree", required=True, choices=("l01_remeasured",))
    parser.add_argument("--target", required=True, choices=tuple(NODES.values()))
    parser.add_argument("--preflight-id", required=True)
    parser.add_argument("--reason")
    args = parser.parse_args(argv)
    if not args.preflight_id.startswith("pf-") or len(args.preflight_id) != 15 or any(c not in "0123456789abcdef" for c in args.preflight_id[3:]):
        raise ValueError("preflight id must be pf- followed by 12 hex digits")
    case = next(case for case, node in NODES.items() if node == args.target)
    root = controller.ROOT
    manifest_path = (root / registration["manifest_path"]).resolve(strict=True)
    if root.resolve() not in manifest_path.parents:
        raise ValueError("manifest outside controller")
    common.check_hash(manifest_path, registration["manifest_sha256"])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["commands"][case] != {"collect": command(manifest, root, case, True),
                                      "test": command(manifest, root, case, False)}:
        raise ValueError("manifest command differs from registered command")
    checked = validate(manifest, controller, case)
    store = root / ".codex/development-runs/l01_remeasured" / case
    store.mkdir(parents=True, exist_ok=True)
    preflight_dir = store / "preflight" / args.preflight_id
    provenance = {"controller_identity": controller._git_identity(root), "policy_sha256": common.sha(controller.POLICY_PATH),
                  "runner_sha256": common.sha(root / "scripts/development_autonomous.py"),
                  "manifest_sha256": common.sha(manifest_path), "module_sha256": common.sha(Path(__file__)),
                  "common_module_sha256": common.sha(Path(common.__file__)),
                  "windows_adapter_sha256": common.sha(Path(common.job.__file__))}
    if provenance["controller_identity"]["status_short"]:
        raise ValueError("controller checkout is not clean")
    if args.action == "preflight":
        preflight_dir.mkdir(parents=True, exist_ok=False)
        probe_dir = preflight_dir / "probe"
        collect_dir = preflight_dir / "collect"
        probe_dir.mkdir()
        collect_dir.mkdir()
        probe_cmd = common.probe_command(manifest)
        probe = common.supervise(probe_cmd, manifest, probe_dir, 60)
        if probe["exit_code"] or probe["stop_reason"]:
            raise ValueError(f"installed-origin probe failed: {probe}")
        observed = json.loads((probe_dir / "stdout.log").read_text(encoding="utf-8"))
        if observed != manifest["runtime"]:
            raise ValueError(f"installed environment differs: {observed}")
        collect_cmd = command(manifest, root, case, True)
        collected = common.supervise(collect_cmd, manifest, collect_dir, 60)
        output = (collect_dir / "stdout.log").read_text(encoding="utf-8")
        if collected["exit_code"] or collected["stop_reason"] or args.target not in output or "1 test collected" not in output:
            raise ValueError(f"exact node collection failed: {collected}: {output}")
        receipt = {"schema": "l01-remeasured-preflight-v1", "state": "PREFLIGHT_PASS", "bodies_executed": False,
                   "preflight_id": args.preflight_id, "nodeid": args.target, "checked": checked,
                   "provenance": provenance, "runtime": observed, "probe_command": probe_cmd,
                   "probe": probe, "collect_command": collect_cmd, "collection": collected}
        controller._atomic_json(preflight_dir / "preflight.json", receipt)
        controller._atomic_json(preflight_dir / "preflight.sha256.json", {"sha256": common.sha(preflight_dir / "preflight.json")})
        print(json.dumps({"state": "PREFLIGHT_PASS", "receipt": str(preflight_dir / "preflight.json")}))
        return 0
    if not args.reason or len(args.reason.strip()) < 8:
        raise ValueError("a short diagnostic reason is required")
    receipt_path = preflight_dir / "preflight.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    sidecar = json.loads((preflight_dir / "preflight.sha256.json").read_text(encoding="utf-8"))
    if (sidecar["sha256"] != common.sha(receipt_path) or receipt["state"] != "PREFLIGHT_PASS"
            or receipt["nodeid"] != args.target or receipt["provenance"] != provenance):
        raise ValueError("preflight receipt does not match the frozen registration")
    with controller._exclusive_file_lock(root / ".codex/development-runs/l01-remeasured.lock"):
        attempt = store / "attempt-0001"
        attempt.mkdir(exist_ok=False)
        run_dir = attempt / "supervisor"
        run_dir.mkdir()
        output = Path(manifest["output_root"]) / (case + "-" + uuid.uuid4().hex)
        output.mkdir()
        cmd = command(manifest, root, case, False)
        controller._atomic_json(attempt / "reservation.json", {"state": "RESERVED", "nodeid": args.target,
            "reason": args.reason, "attempt_basis": manifest["attempt_basis"],
            "predecessor": manifest["predecessors"][case],
            "preflight_sha256": common.sha(receipt_path), "provenance": provenance,
            "command": cmd, "primary_output": str(output)})
        result = common.supervise(cmd, manifest, run_dir, 60, output)
        files = {path.name: common.sha(path) for path in output.iterdir() if path.is_file()}
        state = "PASS" if result["exit_code"] == 0 and not result["stop_reason"] else "FAIL"
        record = {"schema": "l01-remeasured-attempt-v1", "state": state, "nodeid": args.target,
                  "command": cmd, "primary_output": str(output), "files_sha256": files,
                  "supervisor": result, "preflight_sha256": common.sha(receipt_path), "provenance": provenance}
        controller._atomic_json(attempt / "receipt.json", record)
        print(json.dumps({"state": state, "receipt": str(attempt / "receipt.json"), "output": str(output)}))
        return 0 if state == "PASS" else 1
