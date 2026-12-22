"""Collect registered L01 nodes in isolated wheel environments without solving."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import l01_ci_manifest as registration

ROOT = Path(__file__).resolve().parents[1]
COLLECT_BOOTSTRAP = (
    "import sys,importlib.machinery\nfrom pathlib import Path\nclass ForbidSolver:\n"
    " def find_spec(self,fullname,path=None,target=None):\n"
    "  if fullname.split('.')[0] in ('solveur','qf_solver'):\n"
    "   raise RuntimeError('solver import during collection: '+fullname)\n"
    "class CheckOrigins:\n"
    " def pytest_collection_finish(self,session):\n"
    "  for name in ('solveur','qf_solver'):\n"
    "   spec=importlib.machinery.PathFinder.find_spec(name,sys.path)\n"
    "   if spec is None or not Path(spec.origin).resolve().is_relative_to(Path(sys.prefix).resolve()):\n"
    "    raise RuntimeError('pytest would import outside the venv: '+name)\n"
    "sys.meta_path.insert(0,ForbidSolver())\nimport pytest\n"
    "raise SystemExit(pytest.main(sys.argv[1:],plugins=[CheckOrigins()]))"
)
PROBE = (
    "import json,sys,sysconfig,importlib.metadata as m,qf_solver,solveur; "
    "print(json.dumps({'prefix':sys.prefix,'base_prefix':sys.base_prefix,'python':sys.version.split()[0],"
    "'site':sysconfig.get_paths()['purelib'],'qf_solver':qf_solver.__file__,'solveur':solveur.__file__,"
    "'versions':{n:m.version(n) for n in ['qf-solver','numpy','scipy','matplotlib','pytest','psutil']}}))"
)


def free_disk(paths, floor=registration.LIMITS["minimum_free_bytes"], usage=shutil.disk_usage):
    result = {str(Path(path).resolve()): usage(path).free for path in paths}
    if not result or min(result.values()) < floor:
        raise ValueError(f"insufficient free disk: {result}; requires {floor} bytes")
    return result


def environment(temp, registry):
    env = dict(os.environ)
    for key in list(env):
        if (key in {"PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"}
                or key.startswith(("QF_MANIFEST_", "QF_APPROVED_", "QF_CI_L01_"))
                or key in {"WPC02_AR_NATIVE_OWNER_GO_TOKEN", "WPC02_AR_NATIVE_OWNER_GO_MANIFEST_SHA256",
                           "QF_SOLVER_EVIDENCE_ARCHIVE_ROOT"}
                or (key.startswith("QF_") and ("OWNER" in key or "QUALIFICATION" in key))):
            env.pop(key, None)
    env.update(registry["thread_environment"])
    env.update({"TMP": str(temp), "TEMP": str(temp), "TMPDIR": str(temp), "PIP_CACHE_DIR": str(temp / "pip-cache"),
                "MPLCONFIGDIR": str(temp / "matplotlib"), "PYTHONDONTWRITEBYTECODE": "1",
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "QF_SOLVER_RUN_EVIDENCE": "0",
                "QF_SOLVER_RUN_RECOVERED_EVIDENCE": "0"})
    env.pop("QF_L01_EXECUTE", None)
    env.pop("QF_L01_OUTPUT_DIR", None)
    return env


def command(python, target, scratch):
    if target not in registration.CASES.values():
        raise ValueError("unregistered L01 nodeid")
    path, function = target.split("::", 1)
    node = str(ROOT / path) + "::" + function
    return [str(python), "-I", "-B", "-c", COLLECT_BOOTSTRAP, "-q", "-p", "no:cacheprovider",
            "-o", "pythonpath=", "--rootdir", str(ROOT), "--basetemp", str(scratch), "--collect-only", node]


def inventory(root):
    root = Path(root)
    digest, count = hashlib.sha256(), 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        digest.update(bytes.fromhex(registration.sha(path)))
        count += 1
    if not count:
        raise ValueError("isolated environment inventory is empty")
    return {"sha256": digest.hexdigest(), "files": count}


def _run(args, *, cwd, env, seconds=600):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=seconds, check=False)
    if result.returncode:
        raise ValueError(f"preflight command failed ({result.returncode}): {args}: {result.stdout[-3000:]} {result.stderr[-3000:]}")
    return result.stdout


def create_environment(python, wheel, output, config):
    """Install before suite timing; record exact installed environment contents."""
    output.mkdir(parents=True, exist_ok=False)
    temp = output / "temp"
    temp.mkdir()
    env = environment(temp, config)
    venv = output / "venv"
    _run([str(python), "-I", "-m", "venv", str(venv)], cwd=output, env=env)
    vpython = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    _run([str(vpython), "-I", "-m", "pip", "install", str(wheel), "pytest==8.4.1", "psutil>=5.9"],
         cwd=output, env=env)
    probe_cmd = [str(vpython), "-I", "-B", "-c", PROBE]
    probe = json.loads(_run(probe_cmd, cwd=output, env=env, seconds=60))
    prefix = Path(probe["prefix"]).resolve()
    if (prefix != venv.resolve() or Path(probe["base_prefix"]).resolve() == prefix
            or not all(Path(probe[name]).resolve().is_relative_to(prefix) for name in ("qf_solver", "solveur"))):
        raise ValueError("installed solver origin or virtual environment differs")
    if probe["versions"]["qf-solver"] != "0.3.0":
        raise ValueError("installed solver version differs")
    checks = []
    for index, (case, nodeid) in enumerate(registration.CASES.items()):
        args = command(vpython, nodeid, output / f"collect-temp-{index}")
        text = _run(args, cwd=output, env=env, seconds=60)
        if nodeid not in text or "1 test collected" not in text:
            raise ValueError(f"registered node did not collect exactly once: {nodeid}: {text}")
        checks.append({"case": case, "nodeid": nodeid, "command": args, "collected": 1})
    return {"python": str(vpython.absolute()), "venv": str(venv.resolve()), "cwd": str(output.resolve()),
            "temp": str(temp.resolve()), "probe_command": probe_cmd, "probe": probe, "collections": checks,
            "environment_inventory": inventory(venv), "wheel_sha256": registration.sha(wheel)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--from-sdist", type=Path, required=True)
    parser.add_argument("--cell", choices=registration.CELLS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if registration.actual_cell() != args.cell:
        raise ValueError("preflight runtime differs from its registered matrix cell")
    out = args.output.resolve()
    if out == ROOT or ROOT in out.parents:
        raise ValueError("preflight output must be outside the checkout")
    if out.exists():
        raise ValueError("preflight output must be new")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    proposal = json.loads(args.manifest.read_text(encoding="utf-8"))
    registration.verify(ROOT, event, registration.runtime(), proposal, args.direct, args.from_sdist, args.cell)
    free = free_disk([ROOT, out.parent, Path(sys.executable).resolve().parent, args.direct.parent, args.from_sdist.parent])
    out.mkdir()
    checks = {label: create_environment(sys.executable, wheel, out / label, proposal["registry"])
              for label, wheel in (("direct", args.direct), ("from-sdist", args.from_sdist))}
    registration.verify(ROOT, event, registration.runtime(), proposal, args.direct, args.from_sdist, args.cell)
    result = {"schema": "qf-l01-ci-preflight-v1", "state": "PREFLIGHT_PASS", "bodies_executed": False,
              "manifest_sha256": registration.sha(args.manifest), "cell": args.cell,
              "free_disk_bytes": free, "wheel_paths": checks}
    (out / "preflight.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"state": result["state"], "receipt": str(out / "preflight.json")}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        print(f"L01 CI preflight refused: {exc}", file=sys.stderr)
        raise SystemExit(2)
