"""Windows Job transport for this local polynomial campaign."""

import hashlib
import json
import msvcrt
import os
import shutil
import sys
import time
from contextlib import ExitStack
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import psutil
from development_autonomous_l01_windows import run

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def elapsed():
    return time.time() - json.loads((ROOT / "clock.json").read_bytes())["epoch"]


def job(name, script, *args):
    assert re_safe(name)
    assert (
        sha(REPO / "scripts/development_autonomous_l01_windows.py")
        == "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1"
    )
    assert (
        sha(REPO / "scripts/ci_windows_job_synthetic.py") == json.loads((ROOT / "clock.json").read_bytes())["adapter"]
    )
    with ExitStack() as stack:
        locks = [ROOT / "campaign.lock"]
        for pattern in ("qf_l02_b4*/campaign.lock", "qf_l02_b5*/campaign.lock", "qf_l02_cons*/campaign.lock"):
            locks.extend(sorted(ROOT.parent.glob(pattern)))
        for file in locks:
            stream = stack.enter_context(file.open("r+b" if file == locks[0] else "rb"))
            mode = msvcrt.LK_NBLCK if file == locks[0] else msvcrt.LK_NBRLCK
            msvcrt.locking(stream.fileno(), mode, 1)
        assert psutil.virtual_memory().available >= 2**31 and shutil.disk_usage(ROOT).free >= 2**31
        remaining = min(1800, int(3600 - elapsed()) - 5)
        assert remaining > 0, "Cumulative scientific budget exhausted"
        folder = ROOT / "jobs" / name
        for leaf in ("logs", "tmp"):
            (folder / leaf).mkdir(parents=(leaf == "logs"), exist_ok=False)
        environment = {
            k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")
        }
        controls = {
            k: "1"
            for k in (
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "BLIS_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
                "NUMEXPR_NUM_THREADS",
                "GOTO_NUM_THREADS",
            )
        }
        controls.update(
            MPLBACKEND="Agg", MPLCONFIGDIR=str(folder / "tmp"), TEMP=str(folder / "tmp"), TMP=str(folder / "tmp")
        )
        environment.update(controls)
        interpreter = ROOT / "venv/Scripts/python.exe" if not name.startswith("bootstrap") else Path(sys.executable)
        cmd = [str(interpreter), "-I", "-B", str(script), *map(str, args)]
        save(
            folder / "command.json",
            dict(
                argv=cmd,
                limits=dict(wall=remaining, memory=2**31, processes=256),
                controls=controls,
                elapsed=elapsed(),
                locks=[p.parent.name for p in locks],
            ),
        )
        try:
            result = run(
                cmd,
                cwd=ROOT,
                environment=environment,
                output_dir=folder / "logs",
                disk_paths=[ROOT],
                seconds=remaining,
                memory=2**31,
                processes=256,
                stream_limit=8 * 2**20,
                total_limit=16 * 2**20,
                disk_floor=2 * 2**30,
                temporary_dirs=[folder / "tmp"],
                temporary_limit=2**30,
            )
        except Exception as exc:
            save(folder / "exception.json", dict(type=type(exc).__name__, reason=str(exc)))
            raise
        result.update(
            elapsed=elapsed(),
            command_sha256=sha(folder / "command.json"),
            logs={p.name: sha(p) for p in (folder / "logs").glob("*.log")},
        )
        save(folder / "receipt.json", result)
        print(
            name,
            result["exit_code"],
            result["stop_reason"],
            result["elapsed_seconds"],
            result["peak_job_commit_bytes"],
            result["active_processes_after"],
            flush=True,
        )
        return bool(result["exit_code"] == 0 and not result["stop_reason"] and result["active_processes_after"] == 0)


def re_safe(value):
    return value and all(c.isascii() and (c.isalnum() or c == "-") for c in value)


if __name__ == "__main__":
    name, filename, *args = sys.argv[1:]
    path = (HERE / filename).resolve()
    assert path.is_relative_to(HERE) and path.suffix == ".py"
    raise SystemExit(0 if job(name, path, *args) else 2)
