"""Synthetic controller checks; no FEM imports or solve calls."""
import json
import os
from pathlib import Path
import sys

import psutil
import pytest

pytest.importorskip("msvcrt", reason="Windows Job Object adapter")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import development_autonomous_l01 as control
import development_autonomous_l01_windows as job


def test_wrong_checkout_and_nodeid():
    expected = {"root": "E:/correct", "branch": "b", "commit": "a", "tree": "t"}
    with pytest.raises(ValueError, match="root or branch"):
        control.check_identity({"root": "E:/wrong", "branch": "b"}, expected)
    with pytest.raises(ValueError, match="nodeid"):
        control.validate({}, None, "tests/wrong.py::test_wrong")


def test_wrong_hash_and_low_space(tmp_path):
    sample = tmp_path / "sample"
    sample.write_text("safe")
    with pytest.raises(ValueError, match="SHA-256"):
        control.check_hash(sample, "0" * 64)
    class Usage:
        free = 1024 ** 3 - 1
    with pytest.raises(ValueError, match="insufficient free disk"):
        control.check_space([tmp_path], usage=lambda path: Usage())


def run_job(tmp_path, code, *, seconds=5, stream_limit=65536):
    logs = tmp_path / "logs"
    logs.mkdir()
    return job.run([sys.executable, "-c", code, str(tmp_path)], cwd=tmp_path, environment=dict(os.environ),
                   output_dir=logs, disk_paths=[tmp_path], seconds=seconds, memory=268435456,
                   processes=4, stream_limit=stream_limit, total_limit=stream_limit * 2, disk_floor=1024**3)


def test_job_success_and_capture(tmp_path):
    receipt = run_job(tmp_path, "print('synthetic')")
    assert receipt["exit_code"] == 0 and receipt["active_processes_after"] == 0
    assert (tmp_path / "logs/stdout.log").read_text().strip() == "synthetic"


def test_job_timeout_kills_descendant_and_produces_receipt(tmp_path):
    code = ("import pathlib,subprocess,sys,time; "
            "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(20)']); "
            "(pathlib.Path(sys.argv[1])/'child.pid').write_text(str(p.pid)); time.sleep(20)")
    receipt = run_job(tmp_path, code, seconds=1)
    (tmp_path / "receipt.json").write_text(json.dumps(receipt))
    assert receipt["stop_reason"] == "WALL_TIMEOUT_EXCEEDED"
    assert receipt["active_processes_after"] == 0
    assert not psutil.pid_exists(int((tmp_path / "child.pid").read_text()))
    assert json.loads((tmp_path / "receipt.json").read_text()) == receipt


def test_job_output_capture_is_capped(tmp_path):
    receipt = run_job(tmp_path, "import sys,time;sys.stdout.write('x'*200000);sys.stdout.flush();time.sleep(2)",
                      stream_limit=4096)
    assert receipt["stop_reason"] == "CAPTURED_OUTPUT_LIMIT_EXCEEDED"
    assert (tmp_path / "logs/stdout.log").stat().st_size == 4096
    assert receipt["active_processes_after"] == 0


def test_job_enforces_process_limit(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    base = Path(sys.base_prefix) / "python.exe"
    code = ("import subprocess,sys; "
            "exec(\"try:\\n subprocess.Popen([sys.executable,'-c','pass'])\\n"
            "except OSError:\\n print('process-refused')\\nelse:\\n raise SystemExit(4)\")")
    receipt = job.run([str(base), "-c", code], cwd=tmp_path, environment=dict(os.environ), output_dir=logs,
                      disk_paths=[tmp_path], seconds=5, memory=268435456, processes=1, stream_limit=65536,
                      total_limit=131072, disk_floor=1024**3)
    assert receipt["exit_code"] == 0
    assert "process-refused" in (logs / "stdout.log").read_text()
    assert receipt["active_processes_after"] == 0


def test_job_enforces_memory_limit(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    base = Path(sys.base_prefix) / "python.exe"
    code = "import sys; exec(\"try:\\n b=bytearray(256*1024*1024)\\nexcept MemoryError:\\n print('memory-refused')\\nelse:\\n raise SystemExit(4)\")"
    receipt = job.run([str(base), "-c", code], cwd=tmp_path, environment=dict(os.environ), output_dir=logs,
                      disk_paths=[tmp_path], seconds=5, memory=64*1024*1024, processes=2, stream_limit=65536,
                      total_limit=131072, disk_floor=1024**3)
    assert receipt["exit_code"] == 0
    assert "memory-refused" in (logs / "stdout.log").read_text()
    assert receipt["job_commit_limit_bytes"] == 64*1024*1024


def test_job_samples_rss_and_archive(tmp_path):
    logs, archive = tmp_path / "logs", tmp_path / "archive"
    logs.mkdir()
    archive.mkdir()
    code = "import pathlib,sys,time; pathlib.Path(sys.argv[1]).write_bytes(b'x'*8192); time.sleep(.4)"
    receipt = job.run([sys.executable, "-c", code, str(archive / "sample")], cwd=tmp_path,
                      environment=dict(os.environ), output_dir=logs, disk_paths=[tmp_path], seconds=5,
                      memory=268435456, processes=4, stream_limit=65536, total_limit=131072,
                      disk_floor=1024**3, archive_dirs=[archive])
    assert receipt["exit_code"] == 0
    assert receipt["peak_sampled_rss_bytes"] > 0
    assert receipt["peak_sampled_archive_bytes"] >= 8192
