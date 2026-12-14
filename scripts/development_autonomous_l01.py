"""One registered, installed-wheel L01 TET4 development attempt on Windows."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import uuid
import zipfile

import development_autonomous_l01_windows as job

NODE = "tests/l01/test_native_tet4.py::test_installed_wheel_tet4"
THREADS = ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
           "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "TBB_NUM_THREADS")
FLOOR = 1024 ** 3


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def check_hash(path, expected):
    if not Path(path).is_file() or sha(path) != expected:
        raise ValueError(f"missing or changed SHA-256: {path}")


def environment_digest(root):
    root = Path(root)
    digest = hashlib.sha256()
    count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        digest.update(bytes.fromhex(sha(path)))
        count += 1
    if not count:
        raise ValueError("empty installed environment")
    return {"sha256": digest.hexdigest(), "files": count}


def check_space(paths, minimum=FLOOR, usage=shutil.disk_usage):
    observed = {str(Path(path).resolve()): usage(path).free for path in paths}
    if min(observed.values()) < minimum:
        raise ValueError(f"insufficient free disk: {observed}; requires {minimum} bytes")
    return observed


def check_identity(actual, expected):
    if actual.get("root") != expected["root"] or actual.get("branch") != expected["branch"]:
        raise ValueError("registered checkout root or branch mismatch")
    if actual.get("head") != expected["commit"] or actual.get("tree") != expected["tree"]:
        raise ValueError("registered checkout commit or tree mismatch")
    if actual.get("status_short"):
        raise ValueError("registered checkout is not clean")


def verify_wheel_installed(wheel, site):
    count = 0
    with zipfile.ZipFile(wheel) as archive:
        for info in archive.infolist():
            name = info.filename
            if not (name.startswith("solveur/") or name.startswith("qf_solver/")) or info.is_dir():
                continue
            target = Path(site, *name.split("/"))
            if not target.is_file() or hashlib.sha256(archive.read(info)).hexdigest() != sha(target):
                raise ValueError(f"installed wheel content differs: {name}")
            count += 1
    if not count:
        raise ValueError("wheel has no solver package files")
    return count


def environment(manifest, output=None):
    env = dict(os.environ)
    for key in list(env):
        if key in {"PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP", "PYTEST_ADDOPTS", "PYTEST_PLUGINS",
                   "WPC02_AR_NATIVE_OWNER_GO_TOKEN", "WPC02_AR_NATIVE_OWNER_GO_MANIFEST_SHA256",
                   "QF_SOLVER_EVIDENCE_ARCHIVE_ROOT"}:
            env.pop(key, None)
        elif "OWNER" in key and key.startswith("QF_"):
            env.pop(key, None)
    env.update({key: "1" for key in THREADS})
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                "TMP": manifest["temp_dir"], "TEMP": manifest["temp_dir"], "TMPDIR": manifest["temp_dir"],
                "MPLCONFIGDIR": manifest["cache_dir"], "QF_SOLVER_RUN_EVIDENCE": "0",
                "QF_SOLVER_RUN_RECOVERED_EVIDENCE": "0"})
    env.pop("QF_L01_EXECUTE", None)
    env.pop("QF_L01_OUTPUT_DIR", None)
    if output is not None:
        env["QF_L01_EXECUTE"] = "1"
        env["QF_L01_OUTPUT_DIR"] = str(output)
    return env


def validate(manifest, controller, target):
    if os.name != "nt" or target != NODE or manifest["nodeid"] != NODE:
        raise ValueError("unregistered platform or nodeid")
    if manifest["limits"] != {"seconds": 60, "suite_seconds": 600, "memory_bytes": 4294967296,
                              "processes": 256, "stream_bytes": 8388608, "total_bytes": 16777216,
                              "minimum_free_bytes": FLOOR}:
        raise ValueError("L01 budget mismatch")
    root = Path(manifest["source"]["root"]).resolve(strict=True)
    identity = controller._git_identity(root, expected_branch=manifest["source"]["branch"],
                                        baseline_commit=manifest["source"]["commit"])
    check_identity(identity, manifest["source"])
    if controller._native_guard_environment(os.environ)["active_markers"]:
        raise ValueError("explicit no-native marker active")
    for relative, expected in manifest["source_files_sha256"].items():
        path = (root / relative).resolve(strict=True)
        if root not in path.parents:
            raise ValueError("registered source file escapes checkout")
        check_hash(path, expected)
    wheel = Path(manifest["wheel"]["path"]).resolve(strict=True)
    check_hash(wheel, manifest["wheel"]["sha256"])
    check_hash(manifest["source_archive"]["path"], manifest["source_archive"]["sha256"])
    venv = Path(manifest["venv"]).resolve(strict=True)
    python = Path(manifest["python"]).resolve(strict=True)
    if venv not in python.parents or (venv / "pyvenv.cfg").read_text().find("include-system-site-packages = false") < 0:
        raise ValueError("registered isolated Python environment differs")
    if Path(manifest["site_packages"]).resolve() != (venv / "Lib/site-packages").resolve():
        raise ValueError("registered site-packages is outside the virtual environment")
    check_hash(venv / "pyvenv.cfg", manifest["venv_config_sha256"])
    check_hash(manifest["base_python"], manifest["base_python_sha256"])
    if environment_digest(Path(manifest["base_python"]).parent) != manifest["base_python_inventory"]:
        raise ValueError("base Python environment inventory differs")
    if environment_digest(venv) != manifest["environment_inventory"]:
        raise ValueError("installed environment inventory differs")
    installed_count = verify_wheel_installed(wheel, manifest["site_packages"])
    paths = [controller.ROOT, root, venv, Path(manifest["temp_dir"]), Path(manifest["cache_dir"]),
             Path(manifest["execution_cwd"]), Path(manifest["output_root"]), wheel.parent]
    if any(not p.is_dir() for p in paths):
        raise ValueError("a registered working directory is missing")
    if root == Path(manifest["execution_cwd"]).resolve() or root in Path(manifest["execution_cwd"]).resolve().parents:
        raise ValueError("execution working directory is inside checkout")
    return {"source_identity": identity, "free_disk_bytes": check_space(paths),
            "wheel_installed_package_files_checked": installed_count}


def supervise(command, manifest, directory, seconds, output=None):
    lim = manifest["limits"]
    root = Path(manifest["source"]["root"])
    paths = [Path(__file__).resolve().parents[1], root, Path(manifest["venv"]),
             Path(manifest["temp_dir"]), Path(manifest["cache_dir"]), Path(manifest["output_root"]),
             Path(manifest["execution_cwd"]), Path(manifest["wheel"]["path"]).parent]
    return job.run(command, cwd=manifest["execution_cwd"], environment=environment(manifest, output),
                   output_dir=directory, disk_paths=paths, seconds=seconds, memory=lim["memory_bytes"],
                   processes=lim["processes"], stream_limit=lim["stream_bytes"], total_limit=lim["total_bytes"],
                   disk_floor=lim["minimum_free_bytes"], temporary_dirs=[manifest["temp_dir"]],
                   temporary_limit=lim.get("temporary_bytes", 268435456),
                   archive_dirs=[] if output is None else [output], archive_limit=lim.get("archive_bytes", 67108864),
                   rss_soft_limit=lim.get("rss_soft_bytes", 4294967296))


def probe_command(manifest):
    code = ("import json,sys,sysconfig,importlib.metadata as m,qf_solver,solveur; "
            "print(json.dumps({'prefix':sys.prefix,'base_prefix':sys.base_prefix,'python':sys.version.split()[0],"
            "'site':sysconfig.get_paths()['purelib'],'qf_solver':qf_solver.__file__,'solveur':solveur.__file__,"
            "'versions':{n:m.version(n) for n in ['qf-solver','numpy','scipy','matplotlib','pytest','psutil']}}))")
    return [manifest["python"], "-I", "-B", "-c", code]


def pytest_command(manifest, *, collect, junit=None):
    source = Path(manifest["source"]["root"])
    node = str(source / "tests/l01/test_native_tet4.py") + "::test_installed_wheel_tet4"
    if collect:
        bootstrap = ("import sys,importlib.machinery\nfrom pathlib import Path\nclass ForbidSolver:\n"
                     " def find_spec(self, fullname, path=None, target=None):\n"
                     "  if fullname.split('.')[0] in ('solveur','qf_solver'):\n"
                     "   raise RuntimeError('solver import during collection: '+fullname)\n"
                     "class CheckOrigins:\n"
                     " def pytest_collection_finish(self, session):\n"
                     "  for name in ('solveur','qf_solver'):\n"
                     "   spec=importlib.machinery.PathFinder.find_spec(name,sys.path)\n"
                     "   if spec is None or not Path(spec.origin).resolve().is_relative_to(Path(sys.prefix).resolve()):\n"
                     "    raise RuntimeError('pytest would import outside the venv: '+name)\n"
                     "sys.meta_path.insert(0, ForbidSolver())\nimport pytest\n"
                     "raise SystemExit(pytest.main(sys.argv[1:],plugins=[CheckOrigins()]))")
        cmd = [manifest["python"], "-I", "-B", "-c", bootstrap]
    else:
        cmd = [manifest["python"], "-I", "-B", "-m", "pytest"]
    cmd += ["-q", "-p", "no:cacheprovider", "-o", "pythonpath=", "--rootdir", str(source),
            "--basetemp", manifest["pytest_temp_collect" if collect else "pytest_temp_run"]]
    if collect:
        cmd.append("--collect-only")
    if junit:
        cmd.append("--junitxml=" + str(junit))
    return cmd + [node]


def main(argv, controller, registration):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("preflight", "test"))
    parser.add_argument("--worktree", required=True, choices=("l01_tet4",))
    parser.add_argument("--target", required=True)
    parser.add_argument("--preflight-id", required=True)
    parser.add_argument("--reason")
    args = parser.parse_args(argv)
    if not args.preflight_id.startswith("pf-") or len(args.preflight_id) != 15 or any(c not in "0123456789abcdef" for c in args.preflight_id[3:]):
        raise ValueError("preflight id must be pf- followed by 12 hex digits")
    root = controller.ROOT
    module = Path(__file__).resolve()
    check_hash(module, registration["module_sha256"])
    check_hash(Path(job.__file__), registration["windows_adapter_sha256"])
    check_hash(root / "scripts/ci_windows_job_synthetic.py", registration["windows_api_sha256"])
    manifest_path = (root / registration["manifest_path"]).resolve(strict=True)
    if root.resolve() not in manifest_path.parents:
        raise ValueError("manifest outside controller")
    check_hash(manifest_path, registration["manifest_sha256"])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["controller_origin_sha256"] != registration["controller_origin_sha256"]:
        raise ValueError("controller origin mismatch")
    if manifest.get("attempt_number") != 2 or manifest.get("attempt_basis") != "launcher_correction":
        raise ValueError("L01 retry must identify its launcher correction and new attempt")
    previous_receipt = root / ".codex/development-runs/l01_tet4/attempt-0001/receipt.json"
    check_hash(previous_receipt, manifest["predecessor_receipt_sha256"])
    previous_log = previous_receipt.parent / "supervisor/stdout.log"
    check_hash(previous_log, manifest["predecessor_stdout_sha256"])
    previous = json.loads(previous_receipt.read_text(encoding="utf-8"))
    if (previous.get("state") != "FAIL" or previous.get("files_sha256")
            or "Solver imports must come from the virtual environment" not in previous_log.read_text(encoding="utf-8")):
        raise ValueError("L01 predecessor does not match the recorded pre-solve failure")
    expected_junit = root / ".codex/development-runs/l01_tet4/attempt-0002/junit.xml"
    if (manifest["preflight_probe_command"] != probe_command(manifest)
            or manifest["preflight_collection_command"] != pytest_command(manifest, collect=True)
            or manifest["native_command"] != pytest_command(manifest, collect=False, junit=expected_junit)):
        raise ValueError("manifest command differs from registered command")
    checked = validate(manifest, controller, args.target)
    store = root / ".codex/development-runs/l01_tet4"
    store.mkdir(parents=True, exist_ok=True)
    preflight_dir = store / "preflight" / args.preflight_id
    provenance = {"controller_identity": controller._git_identity(root), "policy_sha256": sha(controller.POLICY_PATH),
                  "runner_sha256": sha(root / "scripts/development_autonomous.py"),
                  "manifest_sha256": sha(manifest_path), "module_sha256": sha(module),
                  "windows_adapter_sha256": sha(Path(job.__file__))}
    if provenance["controller_identity"]["status_short"]:
        raise ValueError("controller checkout is not clean")
    if args.action == "preflight":
        preflight_dir.mkdir(parents=True, exist_ok=False)
        probe_dir = preflight_dir / "probe"
        collect_dir = preflight_dir / "collect"
        probe_dir.mkdir()
        collect_dir.mkdir()
        probe_cmd = probe_command(manifest)
        probe = supervise(probe_cmd, manifest, probe_dir, 60)
        if probe["exit_code"] or probe["stop_reason"]:
            raise ValueError(f"installed-origin probe failed: {probe}")
        observed = json.loads((probe_dir / "stdout.log").read_text(encoding="utf-8"))
        if observed != manifest["runtime"]:
            raise ValueError(f"installed environment differs: {observed}")
        collect_cmd = pytest_command(manifest, collect=True)
        collected = supervise(collect_cmd, manifest, collect_dir, 60)
        text = (collect_dir / "stdout.log").read_text(encoding="utf-8")
        if collected["exit_code"] or collected["stop_reason"] or NODE not in text or "1 test collected" not in text:
            raise ValueError(f"exact node collection failed: {collected}: {text}")
        receipt = {"schema": "l01-preflight-v1", "state": "PREFLIGHT_PASS", "bodies_executed": False,
                   "preflight_id": args.preflight_id, "nodeid": args.target, "checked": checked,
                   "provenance": provenance, "runtime": observed, "probe_command": probe_cmd,
                   "probe": probe, "collect_command": collect_cmd, "collection": collected}
        controller._atomic_json(preflight_dir / "preflight.json", receipt)
        controller._atomic_json(preflight_dir / "preflight.sha256.json", {"sha256": sha(preflight_dir / "preflight.json")})
        print(json.dumps({"state": "PREFLIGHT_PASS", "receipt": str(preflight_dir / "preflight.json")}))
        return 0
    if not args.reason or len(args.reason.strip()) < 8:
        raise ValueError("a short diagnostic reason is required")
    receipt_path = preflight_dir / "preflight.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    sidecar = json.loads((preflight_dir / "preflight.sha256.json").read_text(encoding="utf-8"))
    if (sidecar["sha256"] != sha(receipt_path) or receipt["state"] != "PREFLIGHT_PASS"
            or receipt["nodeid"] != args.target or receipt["provenance"] != provenance):
        raise ValueError("preflight receipt does not match the frozen registration")
    with controller._exclusive_file_lock(store / "l01.lock"):
        attempt = store / "attempt-0002"
        attempt.mkdir(exist_ok=False)
        run_dir = attempt / "supervisor"
        run_dir.mkdir()
        output = Path(manifest["output_root"]) / ("tet4-" + uuid.uuid4().hex)
        output.mkdir()
        cmd = pytest_command(manifest, collect=False, junit=attempt / "junit.xml")
        controller._atomic_json(attempt / "reservation.json", {"state": "RESERVED", "nodeid": args.target,
            "attempt_basis": manifest["attempt_basis"], "predecessor_receipt_sha256": manifest["predecessor_receipt_sha256"],
            "reason": args.reason, "preflight_sha256": sha(receipt_path), "provenance": provenance,
            "command": cmd, "primary_output": str(output)})
        result = supervise(cmd, manifest, run_dir, 60, output)
        files = {path.name: sha(path) for path in output.iterdir() if path.is_file()}
        state = "PASS" if result["exit_code"] == 0 and not result["stop_reason"] else "FAIL"
        record = {"schema": "l01-attempt-v1", "state": state, "nodeid": args.target,
                  "command": cmd, "primary_output": str(output), "files_sha256": files,
                  "supervisor": result, "preflight_sha256": sha(receipt_path), "provenance": provenance}
        controller._atomic_json(attempt / "receipt.json", record)
        print(json.dumps({"state": state, "receipt": str(attempt / "receipt.json"), "output": str(output)}))
        return 0 if state == "PASS" else 1
