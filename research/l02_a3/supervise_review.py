"""Supervise scalar Q8 replays sequentially under the A3 series budget."""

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

campaign = Path("E:/qf_l02_a3_20261214/campaign")
source = Path(__file__).resolve().parent / "review.py"
frozen = campaign / "review-frozen.py"
shutil.copyfile(source, frozen)
manifest = {
    "source_sha256": sha256(frozen.read_bytes()).hexdigest(),
    "supervisor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    "campaign_manifest_sha256": sha256((campaign / "manifest.json").read_bytes()).hexdigest(),
}
(campaign / "review-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
with zipfile.ZipFile(campaign / "review-sources.zip", "x", zipfile.ZIP_DEFLATED) as z:
    z.write(frozen, "review.py")
    z.write(Path(__file__), "supervise_review.py")
    z.write(campaign / "review-manifest.json", "manifest.json")
start = json.loads((campaign / "series.json").read_bytes())["start_monotonic"]
for name in ("TET10-2", "HEX20-2", "TET4-3", "TET10-3", "HEX8-3", "HEX20-3"):
    case = campaign / name
    receipt = json.loads((case / "receipt.json").read_bytes())
    if receipt["supervisor"]["exit_code"] or not (case / "metrics.json").exists():
        continue
    for n in ("metrics.json", "primary.npz"):
        if sha256((case / n).read_bytes()).hexdigest() != receipt["files_sha256"][n]:
            raise ValueError("primary hash mismatch: " + name + "/" + n)
    remaining = 7200 - (time.monotonic() - start)
    if not 0 < remaining <= 7200:
        raise ValueError("series budget exhausted")
    attempt = campaign / ("review-" + name)
    attempt.mkdir()
    logs = attempt / "logs"
    logs.mkdir()
    tmp = attempt / "tmp"
    tmp.mkdir()
    environment = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    for key in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "BLIS_NUM_THREADS",
    ):
        environment[key] = "1"
    environment.update(TEMP=str(tmp), TMP=str(tmp), MPLCONFIGDIR=str(tmp))
    cmd = [
        r"E:/qf_l02_a3_20261214/venv/Scripts/python.exe",
        "-I",
        "-B",
        str(frozen),
        str(campaign),
        name,
        str(attempt / "review.json"),
    ]
    obs = run(
        cmd,
        cwd=campaign,
        environment=environment,
        output_dir=logs,
        disk_paths=[ROOT, campaign],
        seconds=min(1200, remaining),
        memory=4294967296,
        processes=256,
        stream_limit=8388608,
        total_limit=16777216,
        disk_floor=1073741824,
        temporary_dirs=[tmp],
        archive_dirs=[attempt],
        archive_limit=268435456,
    )
    files = {
        p.relative_to(attempt).as_posix(): sha256(p.read_bytes()).hexdigest() for p in attempt.rglob("*") if p.is_file()
    }
    (attempt / "receipt.json").write_text(
        json.dumps(
            {"command": cmd, "supervisor": obs, "files_sha256": files, "series_seconds": time.monotonic() - start},
            indent=2,
        )
        + "\n"
    )
    print(json.dumps({"case": name, "review_exit": obs["exit_code"], "stop_reason": obs["stop_reason"]}), flush=True)
    if obs["active_processes_after"] or obs["stop_reason"]:
        raise ValueError("review supervision failure")
