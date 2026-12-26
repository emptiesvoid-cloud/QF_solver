"""Run the frozen WP13 compatibility contracts under the release CI limits."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from scripts.ci_verify_pr_identity import load_approved_manifest
from scripts.ci_main_reviewed_suite import approved_main_event
from scripts.run_wp13_compatibility import load_nodeids


WP13 = "-m scripts.ci_release_compatibility --worker".split()
MIB = 1024**2
LIMITS = {"seconds": 900, "memory_bytes": 4096 * MIB, "pids": 64,
          "cpu_quota_us": 200000, "cpu_period_us": 100000}


def worker() -> int:
    import pytest
    from scripts.ci_main_reviewed_suite import ExactSuite

    nodes, _ = load_nodeids()
    junit = Path(os.environ["TEMP"]) / "junit.xml"
    return pytest.main([*nodes, "-p", "no:cacheprovider", "--durations=20",
                        f"--junitxml={junit}"], plugins=[ExactSuite(nodes)])


def receipt_status(receipt: dict, final_bytes: int, storage_limit: int, complete: bool) -> int:
    receipt["final_scratch_bytes"] = final_bytes
    receipt["verified_case_completion"] = complete
    if final_bytes > storage_limit and receipt["stop_reason"] is None:
        receipt["stop_reason"] = "FINAL_SCRATCH_LIMIT_EXCEEDED"
    if receipt["stop_reason"] or receipt["active_processes_after"]:
        return 125
    return (receipt["exit_code"] or (0 if complete else 125))


def windows_job(command: list[str], root: Path, scratch: Path, evidence: Path,
                env: dict[str, str], limits: dict, storage: int, artifact: int,
                expected_cases: int, *, cpu_cores: int | None = None,
                diagnostic_assertions: bool = False) -> int:
    # The existing Windows adapter is also used as a standalone script.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from development_autonomous_l01_windows import run, sampled_size
    finally:
        sys.path.pop(0)

    evidence.mkdir()
    status = 125
    receipt = {"stop_reason": "SUPERVISOR_ERROR"}
    try:
        job_env = env | {key: str(scratch) for key in ("TEMP", "TMP", "TMPDIR")}
        job_env.update(QF_RELEASE_EVIDENCE=str(scratch), PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                       OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        receipt = run(command, cwd=root, environment=job_env, output_dir=evidence,
                      disk_paths=(scratch.drive + "\\",), seconds=limits["seconds"],
                      memory=limits["memory_bytes"], processes=limits["pids"],
                      stream_limit=artifact // 4, total_limit=artifact // 2, disk_floor=MIB,
                      temporary_dirs=(scratch,), temporary_limit=storage,
                      archive_limit=artifact - MIB, rss_soft_limit=limits["memory_bytes"], cpu_cores=cpu_cores)
        nodes = scratch / "node-results.jsonl"
        if cpu_cores is not None and nodes.is_file() and nodes.stat().st_size <= artifact // 8:
            shutil.copyfile(nodes, evidence / nodes.name)
        junit = scratch / "junit.xml"
        complete = False
        if junit.is_file() and junit.stat().st_size <= artifact // 4:
            shutil.copyfile(junit, evidence / junit.name)
            try:
                cases = ET.parse(junit).getroot().findall(".//testcase")
                # QF031 alone can return 1 for a complete failed batch. The caller
                # reconciles each failure with the pytest report before continuing.
                failed = any(case.find("failure") is not None for case in cases)
                complete = len(cases) == expected_cases and not any(
                    case.find(tag) is not None for case in cases for tag in ("error", "skipped")
                ) and (not failed or diagnostic_assertions and receipt["exit_code"] == 1)
            except ET.ParseError:
                pass
        status = receipt_status(receipt, sampled_size((scratch,)), storage, complete)
    finally:
        receipt["supervisor_exit"] = status
        (evidence / "supervisor.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return status


def main() -> int:
    if sys.argv[1:] == ["--worker"]:
        return worker()
    try:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise ValueError("the WP13 release entry requires GitHub Actions")
        root = Path.cwd()
        manifest = load_approved_manifest(root)
        # Identity verification already binds the exact GitHub run and attempt.
        if not approved_main_event(manifest):
            raise ValueError("WP13 requires an approved main pull request or push")
        profile = f"quality-wp13-{sys.platform}-{sys.version_info.major}.{sys.version_info.minor}"
        plan = manifest["profiles"][profile]
        nodes, digest = load_nodeids()
        module = root / "scripts" / "ci_release_compatibility.py"
        if (plan["python_args"] != WP13 or plan["selection_sha256"] != digest
                or plan["entry_sha256"] != hashlib.sha256(module.read_bytes().replace(b"\r\n", b"\n")).hexdigest()):
            raise ValueError("WP13 command or frozen selection differs from the signed manifest")
        limits = plan["limits"]
        if (set(limits) != set(LIMITS) or limits["cpu_period_us"] != LIMITS["cpu_period_us"]
                or any(type(value) is not int or not 0 < value <= LIMITS[key]
                       for key, value in limits.items())):
            raise ValueError("WP13 resources exceed the signed release ceiling")
        storage, artifact = plan["release_scratch_bytes"], plan["release_artifact_bytes"]
        if (type(storage) is not int or not 64 * MIB <= storage <= 512 * MIB
                or type(artifact) is not int or not 4 * MIB <= artifact <= 32 * MIB):
            raise ValueError("invalid WP13 storage or evidence limits")
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("QF_MANIFEST_", "QF_APPROVED_"))}
        temp = Path(env["RUNNER_TEMP"]).resolve(strict=True)
        evidence = temp / "qf-release-wp13"
        command = [sys.executable, "-B", *WP13]
        if sys.platform == "win32":
            mount = temp / "qf-release-wp13-mount"
            provision = temp / "qf-release-wp13-capacity.json"
            if sys.argv[1:] == ["--capacity-mib"]:
                print(storage // MIB)
                return 0
            if sys.argv[1:]:
                raise ValueError("unexpected Windows WP13 arguments")
            disk = json.loads(provision.read_text(encoding="utf-8"))
            drive = disk["drive"]
            if not isinstance(drive, str) or len(drive) != 1 or drive not in "DEFGHIJKLMNOPQRSTUVWXYZ":
                raise ValueError("unapproved Windows scratch drive")
            scratch = Path(f"{drive}:/qf-wp13").resolve(strict=True)
            usage = shutil.disk_usage(scratch)
            if (not mount.is_dir() or not (mount / "wp13.vhd").is_file()
                    or usage.total != disk["size"] or not 0 < usage.total <= storage):
                raise ValueError("Windows scratch volume is absent or exceeds the approved capacity")
            return windows_job(command, root, scratch, evidence, env, limits, storage, artifact, len(nodes))
        if sys.platform != "linux" or sys.argv[1:]:
            raise ValueError("unexpected WP13 platform or arguments")
        launch = [sys.executable, "-B", str(root / "scripts" / "ci_linux_bounded_step.py")]
        for name, value in limits.items():
            launch.extend(("--" + name.replace("_", "-"), str(value)))
        return subprocess.run([*launch, "--scratch-bytes", str(storage), "--artifact-bytes",
                               str(artifact), "--artifact-directory", str(evidence), "--", *command],
                              env=env, check=False).returncode
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as error:
        print(f"WP13 release CI refused or interrupted: {error}", file=sys.stderr)
        return 125


if __name__ == "__main__":
    raise SystemExit(main())
