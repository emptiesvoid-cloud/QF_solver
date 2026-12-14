"""Sequential Windows Job Object supervisor for five fixed algebraic stages."""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from development_autonomous_l01_windows import run  # noqa: E402

archive = ROOT / "research/l02_a1_bis/evidence/L02-A1-bis-captures.zip"
assert (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    == "ef8eea0b4bb4f326bd8a519563c7de4032db1be2d2073d20db199792553f836f"
)
out = Path(r"E:/qf_l02_a1_ter_20261214/run")
out.mkdir()
env = os.environ.copy()
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    env[key] = "1"
script = ROOT / "research/l02_a1_ter/algebra.py"
manifest = {
    "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    "script_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
    "supervisor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "max_fem_calls": 0,
    "reference_solves": 4,
    "correction_solves_max": 6,
    "per_process_seconds": 600,
    "total_seconds": 3600,
    "commit_limit": 4294967296,
    "process_limit": 256,
    "blas_threads": 1,
    "stages": [(c, p) for c in ("B", "D") for p in ("80", "120", "refine")],
}
(out / "manifest.json").write_text(json.dumps(manifest, indent=2))
start = time.monotonic()
for case, action in manifest["stages"]:
    remaining = 3600 - (time.monotonic() - start)
    if remaining <= 0:
        break
    path = out / f"{case}-{action}"
    path.mkdir()
    logs = path / "logs"
    logs.mkdir()
    result = out / f"{case}-{action}.json"
    command = [sys.executable, "-B", str(script), str(archive), case, action, str(result)]
    obs = run(
        command,
        cwd=out,
        environment=env,
        output_dir=logs,
        disk_paths=[ROOT, out],
        seconds=min(600, remaining),
        memory=4294967296,
        processes=256,
        stream_limit=8388608,
        total_limit=16777216,
        disk_floor=1073741824,
        archive_dirs=[out],
        archive_limit=268435456,
    )
    receipt = {
        "command": command,
        "supervisor": obs,
        "output_sha256": hashlib.sha256(result.read_bytes()).hexdigest() if result.exists() else None,
    }
    (path / "receipt.json").write_text(json.dumps(receipt, indent=2))
    if obs["exit_code"] != 0 or obs["stop_reason"] or obs["active_processes_after"] or not result.exists():
        break
