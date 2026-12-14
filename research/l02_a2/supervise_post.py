"""Run frozen postprocessing once within the existing L02-A2 series."""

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

root = Path("E:/qf_l02_a2_20261214_r1")
source = Path(__file__).resolve().parent / "postprocess.py"
script = root / "postprocess-frozen.py"
shutil.copyfile(source, script)
assert script.read_bytes() == source.read_bytes()
manifest = {
    "sha256": sha256(script.read_bytes()).hexdigest(),
    "supervisor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    "campaign_manifest_sha256": sha256((root / "manifest.json").read_bytes()).hexdigest(),
}
(root / "postprocess-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
with zipfile.ZipFile(root / "postprocess-sources.zip", "x", zipfile.ZIP_DEFLATED) as z:
    z.write(script, "postprocess.py")
    z.write(Path(__file__), "supervise_post.py")
    z.write(root / "postprocess-manifest.json", "manifest.json")
remaining = 3600 - (time.monotonic() - json.loads((root / "series.json").read_bytes())["start_monotonic"])
if not 0 < remaining <= 3600:
    raise ValueError("series deadline expired")
out = root / "postprocess"
out.mkdir()
logs = out / "logs"
logs.mkdir()
temp = out / "tmp"
temp.mkdir()
env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[name] = "1"
env.update(TEMP=str(temp), TMP=str(temp), MPLCONFIGDIR=str(temp))
cmd = [r"E:/qf_l02_a1_20261214/venv/Scripts/python.exe", "-I", "-B", str(script), str(root), str(out)]
obs = run(
    cmd,
    cwd=root,
    environment=env,
    output_dir=logs,
    disk_paths=[ROOT, root],
    seconds=min(600, remaining),
    memory=4294967296,
    processes=256,
    stream_limit=8388608,
    total_limit=16777216,
    disk_floor=1073741824,
    temporary_dirs=[temp],
    archive_dirs=[out],
    archive_limit=268435456,
)
receipt = {
    "command": cmd,
    "supervisor": obs,
    "files_sha256": {
        p.relative_to(out).as_posix(): sha256(p.read_bytes()).hexdigest() for p in out.rglob("*") if p.is_file()
    },
    "series_seconds": time.monotonic() - json.loads((root / "series.json").read_bytes())["start_monotonic"],
}
(out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(
    json.dumps(
        {"exit_code": obs["exit_code"], "stop_reason": obs["stop_reason"], "series_seconds": receipt["series_seconds"]}
    )
)
if obs["exit_code"] or obs["stop_reason"] or obs["active_processes_after"]:
    sys.exit(1)
