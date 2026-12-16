"""Use the baseline Windows Job Object adapter for the single Owner-authorized call."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = "5300c848c3908b248cdc355327105fc070441b3e"
TREE = "46eac8ea6a8b45223c70ced24044e03082b57d10"
SRC = "b60d0c3b331f5e320a0bf038f2606135c1926e44"
BRANCH = "emptiesvoids-cloud/l04-b-tet10"
ADAPTER = {
    "development_autonomous_l01_windows.py": "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1",
    "ci_windows_job_synthetic.py": "d4a4366efa60b711e80e58ee885ed5f73e3630325213bb9736e03ec398702584",
}
FROZEN = (
    "ANALYTICAL_REFERENCE.csv", "GEOMETRY.json", "MODEL.json", "REFUSED_GEOMETRIC_MODEL.json",
    "PROTOCOL.md", "CRITERIA.json", "prepare.py", "native.py", "supervise.py",
)
LIMITS = dict(seconds=300, memory=2**31, processes=2, stream_limit=2**20, total_limit=2**21,
              disk_floor=2**30, temporary_limit=2**27, archive_limit=2**27, rss_soft_limit=2**31)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, encoding="utf-8").strip()


def time_utc():
    return datetime.now(timezone.utc).isoformat()


def manifest(owner):
    assert git("branch", "--show-current") == BRANCH
    assert git("rev-parse", f"{BASE}^{{tree}}") == TREE and git("rev-parse", f"{BASE}:src") == SRC
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    assert not git("diff", "--name-only", BASE, "--", "src", "pyproject.toml", "requirements", "scripts")
    for name, digest in ADAPTER.items():
        assert sha(REPO / "scripts" / name) == digest
    preflight = json.loads((owner / "PREFLIGHT.json").read_bytes())
    wheel = owner / "wheel" / preflight["wheel"]
    assert sha(wheel) == preflight["wheel_sha256"]
    assert sha(owner / "source.zip") == preflight["source_archive_sha256"]
    assert sha(wheel) == "53ac837c1ed90eef324f54e6bc376dd410216b0ce64838c4ff66ac77cf31934d"
    assert sha(owner / "source.zip") == "360b28a5584cc9eb72be219f4d56a6c5d16b5a70cc26733c170b31c4abebc6fc"
    return {
        "product_sha": BASE, "product_tree": TREE, "source_tree": SRC, "branch": BRANCH,
        "preflight_sha256": sha(owner / "PREFLIGHT.json"), "wheel_sha256": sha(wheel),
        "source_archive_sha256": sha(owner / "source.zip"),
        "files": {name: sha(HERE / name) for name in FROZEN}, "adapter": ADAPTER,
        "public_solve_invocations": 1, "prescribed_levels": [0.25, 0.50, 0.75, 1.0], "blas_threads": 1,
        "dense_allowance": {"mesh_rank_reduced_54x54": 2, "audit_full_81x81": 3, "audit_reduced_54x54": 3},
        "limits": LIMITS,
    }


def supervise(owner, stage):
    seal = owner / "EXECUTION_MANIFEST.json"
    current = manifest(owner)
    if stage == "seal":
        write(seal, current)
        return
    assert current == json.loads(seal.read_bytes())
    assert stage in {"dry", "solve", "readback"}
    sys.path.insert(0, str(REPO / "scripts"))
    from development_autonomous_l01_windows import run

    job = owner / f"job-{stage}"
    if stage == "solve":
        assert not (owner / "run/native").exists()
        assert (owner / "OWNER_DENSE_AUTHORIZATION.txt").read_text(encoding="utf-8").strip() == (
            "Owner approved nonlinear_static total_lagrangian and all eight native dense conversions."
        )
        dry = json.loads((owner / "job-dry/receipt.json").read_bytes())
        assert dry["exit_code"] == 0 and not dry["stop_reason"] and dry["active_processes_after"] == 0
    if stage == "readback":
        assert (owner / "run/native/public-call.json").is_file()
    job.mkdir()
    output = job / "logs"
    temporary = job / "temp"
    output.mkdir()
    temporary.mkdir()
    if stage == "solve":
        (owner / "run/native").mkdir()

    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"}}
    threads = {key: "1" for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
                                    "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")}
    env.update(threads)
    env.update(TEMP=str(temporary), TMP=str(temporary), TMPDIR=str(temporary))
    child = [owner / "venv/Scripts/python.exe", "-I", "-B"]
    args = list(map(str, child + (["-c", "print('L04-B supervisor ready')"] if stage == "dry"
                                  else [HERE / "native.py", stage, owner])))
    command = job / "command.json"
    write(command, {"stage": stage, "utc": time_utc(), "argv": args, "manifest_sha256": sha(seal),
                    "head": git("rev-parse", "HEAD"), "head_tree": git("rev-parse", "HEAD^{tree}"),
                    "limits": LIMITS, "thread_environment": threads})
    try:
        receipt = run(args, cwd=owner / "run", environment=env, output_dir=output,
                      disk_paths=[owner], temporary_dirs=[temporary], archive_dirs=[owner / "run"], **LIMITS)
    except BaseException as exc:
        write(job / "failure.json", {"stage": stage, "utc": time_utc(), "error": repr(exc)})
        raise
    receipt.update(utc=time_utc(), command_sha256=sha(command),
                   logs={path.name: sha(path) for path in sorted(output.iterdir())})
    write(job / "receipt.json", receipt)
    if receipt["exit_code"] != 0 or receipt["stop_reason"]:
        raise SystemExit(1)
    assert receipt["active_processes_after"] == 0 and receipt["job_commit_limit_bytes"] == LIMITS["memory"]


if __name__ == "__main__":
    supervise(Path(sys.argv[1]).resolve(strict=True), sys.argv[2])
