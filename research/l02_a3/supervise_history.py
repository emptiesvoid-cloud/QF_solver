"""Freeze and supervise one bounded historical comparison."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from development_autonomous_l01_windows import run  # noqa: E402

root = Path("E:/qf_l02_a3_20261214/campaign")
source = Path(__file__).resolve().parent / "compare_history.py"
frozen = root / "history-frozen.py"
shutil.copyfile(source, frozen)
manifest = {
    "script_sha256": sha256(frozen.read_bytes()).hexdigest(),
    "supervisor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    "campaign_manifest_sha256": sha256((root / "manifest.json").read_bytes()).hexdigest(),
}
(root / "history-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
with zipfile.ZipFile(root / "history-sources.zip", "x", zipfile.ZIP_DEFLATED) as z:
    z.write(frozen, "compare_history.py")
    z.write(Path(__file__), "supervise_history.py")
    z.write(root / "history-manifest.json", "manifest.json")
start = json.loads((root / "series.json").read_bytes())["start_monotonic"]
remaining = 7200 - (time.monotonic() - start)
if not 0 < remaining <= 7200:
    raise ValueError("series expired")
out = root / "history"
out.mkdir()
logs = out / "logs"
logs.mkdir()
tmp = out / "tmp"
tmp.mkdir()
environment = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    environment[key] = "1"
environment.update(TEMP=str(tmp), TMP=str(tmp), MPLCONFIGDIR=str(tmp))
cmd = [
    r"E:/qf_l02_a3_20261214/venv/Scripts/python.exe",
    "-I",
    "-B",
    str(frozen),
    str(root),
    str(out / "comparison.json"),
]
obs = run(
    cmd,
    cwd=root,
    environment=environment,
    output_dir=logs,
    disk_paths=[ROOT, root],
    seconds=min(1200, remaining),
    memory=4294967296,
    processes=256,
    stream_limit=8388608,
    total_limit=16777216,
    disk_floor=1073741824,
    temporary_dirs=[tmp],
    archive_dirs=[out],
    archive_limit=268435456,
)
files = {p.relative_to(out).as_posix(): sha256(p.read_bytes()).hexdigest() for p in out.rglob("*") if p.is_file()}
(out / "receipt.json").write_text(
    json.dumps(
        {"command": cmd, "supervisor": obs, "files_sha256": files, "series_seconds": time.monotonic() - start}, indent=2
    )
    + "\n"
)
print(
    json.dumps(
        {"exit_code": obs["exit_code"], "stop_reason": obs["stop_reason"], "series_seconds": time.monotonic() - start}
    )
)
if obs["exit_code"] or obs["stop_reason"] or obs["active_processes_after"]:
    sys.exit(1)
