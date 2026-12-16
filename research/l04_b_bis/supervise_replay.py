"""Run one isolated replay under the unchanged Windows Job Object adapter."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ADAPTER = {
    "development_autonomous_l01_windows.py": "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1",
    "ci_windows_job_synthetic.py": "d4a4366efa60b711e80e58ee885ed5f73e3630325213bb9736e03ec398702584",
}
THREADS = ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
LIMITS = dict(seconds=45, memory=2**31, processes=2, stream_limit=2**20, total_limit=2**21,
              disk_floor=2**30, temporary_limit=2**27, archive_limit=2**27, rss_soft_limit=2**31)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def adapter(source):
    for name, checksum in ADAPTER.items():
        assert sha(source / name) == checksum
    sys.path.insert(0, str(source))
    import development_autonomous_l01_windows as windows
    return windows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scripts", type=Path)
    parser.add_argument("python", type=Path)
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    job = Path(args.arguments[0]).resolve()
    job.mkdir()
    temp = job / "temp"
    temp.mkdir()
    logs = job / "logs"
    logs.mkdir()
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"}}
    env.update({key: "1" for key in THREADS})
    env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    command = [str(args.python.resolve()), "-I", "-B", *args.arguments[1:]]
    windows = adapter(args.scripts.resolve())
    receipt = windows.run(command, cwd=job, environment=env, output_dir=logs,
                          temporary_dirs=[temp], archive_dirs=[job], disk_paths=[job], **LIMITS)
    receipt.update(blas_threads=1, job_limits=LIMITS, host_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   command=[Path(command[0]).name, *[Path(part).name for part in command[1:]]],
                   adapter_sha256=ADAPTER,
                   logs={path.name: sha(path) for path in sorted(logs.iterdir())})
    (job / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n",
                                     encoding="utf-8", newline="\n")
    print(json.dumps(receipt))
    if receipt["exit_code"] or receipt["stop_reason"] or receipt["active_processes_after"]:
        print((logs / "stderr.log").read_text(encoding="utf-8"), file=sys.stderr)
        raise SystemExit(1)
