"""Exercise interruption and exit-status handling without a solver or FEM."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys

import psutil
import pytest


path = Path(__file__).with_name("test_restart_wheel.py")
spec = importlib.util.spec_from_file_location("l01_restart_wheel", path)
assert spec is not None and spec.loader is not None
restart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(restart)


def test_interruption_preserves_exit_code_and_stops_descendant():
    code = ("import subprocess,sys,time; "
            "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); "
            "print(p.pid,flush=True); time.sleep(30)")
    process = subprocess.Popen([sys.executable, "-u", "-c", code], stdout=subprocess.PIPE, text=True)
    child_pid = None
    try:
        child_pid = int(process.stdout.readline().strip())
        pids, code = restart.interrupt_process_tree(process)
        assert process.pid in pids and child_pid in pids
        assert code != 0 and process.returncode == code
        assert not any(psutil.pid_exists(pid) for pid in pids)
    finally:
        if child_pid is not None:
            try:
                child = psutil.Process(child_pid)
                child.kill()
                child.wait(timeout=5)
            except psutil.NoSuchProcess:
                pass
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        process.stdout.close()


def test_interruption_rejects_already_completed_process():
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    assert process.wait(timeout=5) == 0
    with pytest.raises(RuntimeError, match="already exited"):
        restart.interrupt_process_tree(process)
