"""Run an authorized bounded L03-B2 stage under the existing Windows Job transport."""
import hashlib
import json
import msvcrt
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
LIMIT = 2**31
TRANSPORT = {
    "development_autonomous_l01_windows.py": "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1",
    "ci_windows_job_synthetic.py": "d4a4366efa60b711e80e58ee885ed5f73e3630325213bb9736e03ec398702584",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    label, stage, *args = sys.argv[1:]
    if not label.isascii() or not label.replace("-", "").isalnum():
        raise ValueError("Invalid job label")
    if stage not in ("intake", "oracle", "independent", "native", "compare", "render", "archive", "replay"):
        raise ValueError("Unknown study stage")
    transport = REPO / "scripts"
    for name, digest in TRANSPORT.items():
        if sha(transport / name) != digest:
            raise RuntimeError(f"Supervisor source mismatch for {name}")
    sys.path.insert(0, str(transport))
    from development_autonomous_l01_windows import run

    with (ROOT / "campaign.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            jobs = ROOT / "jobs"
            previous = sum(json.loads(p.read_bytes())["elapsed_seconds"] for p in jobs.glob("*/receipt.json"))
            remaining = min(180, int(600 - previous) - 5)
            if remaining <= 0:
                raise RuntimeError("Scientific budget exhausted")
            folder = jobs / label
            logs, tmp = folder / "logs", folder / "tmp"
            logs.mkdir(parents=True)
            tmp.mkdir()
            env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
            controls = dict.fromkeys(("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
                                      "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "GOTO_NUM_THREADS",
                                      "NUMEXPR_NUM_THREADS", "OMP_THREAD_LIMIT"), "1")
            controls.update(MPLBACKEND="Agg", MPLCONFIGDIR=str(tmp), TMP=str(tmp), TEMP=str(tmp),
                            QF_L03_C_SUPERVISED="1")
            if stage != "native":
                controls["QF_SOLVER_NO_NATIVE_EXECUTION"] = "1"
            env.update(controls)
            script = HERE / (stage + ".py")
            argv = [sys.executable, "-I", "-B", str(script), *args]
            save(folder / "command.json", dict(
                argv=argv, controls=controls, previous_seconds=previous, cap_seconds=remaining,
                cap_job_commit_bytes=LIMIT, script_sha256=sha(script), transport_sha256=TRANSPORT,
            ))
            receipt = run(
                argv, cwd=ROOT, environment=env, output_dir=logs, disk_paths=[ROOT],
                seconds=remaining, memory=LIMIT, processes=8,
                stream_limit=8*2**20, total_limit=16*2**20, disk_floor=2**31,
                temporary_dirs=[tmp], temporary_limit=512*2**20, rss_soft_limit=LIMIT,
            )
            receipt.update(command_sha256=sha(folder / "command.json"),
                           logs={p.name: sha(p) for p in logs.iterdir()})
            save(folder / "receipt.json", receipt)
            print(label, receipt["elapsed_seconds"], receipt["peak_job_commit_bytes"], receipt["active_processes_after"])
            if (receipt["exit_code"] or receipt["stop_reason"] or receipt["active_processes_after"]
                    or receipt["peak_job_commit_bytes"] > LIMIT or previous + receipt["elapsed_seconds"] > 600):
                raise SystemExit(2)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
