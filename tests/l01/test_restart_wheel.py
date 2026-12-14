"""Installed-wheel Newmark interruption and resume witness."""
from __future__ import annotations

import json
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest


@pytest.mark.skipif(os.environ.get("QF_L01_EXECUTE") != "1", reason="requires the registered L01 supervisor")
def test_newmark_interruption_resume():
    import psutil

    here = Path(__file__).resolve().parent
    checkout = here.parent.parent
    if Path.cwd().resolve() == checkout or checkout in Path.cwd().resolve().parents:
        raise RuntimeError("L01 must run outside its source checkout")
    output = Path(os.environ["QF_L01_OUTPUT_DIR"]).resolve(strict=True)
    if any(output.iterdir()):
        raise RuntimeError("restart output directory must be empty")
    source = json.loads((here / "tet4_newmark.json").read_text(encoding="utf-8"))
    source["analysis"]["steps"] = 1000
    checkpoint = output / "state.npz"
    continuous = json.loads(json.dumps(source))
    interrupted = json.loads(json.dumps(source))
    interrupted["analysis"].update(checkpoint_path=str(checkpoint), checkpoint_interval=1)
    resumed = json.loads(json.dumps(source))
    resumed["analysis"]["restart_from"] = str(checkpoint)
    for label, model in (("continuous", continuous), ("interrupted", interrupted), ("resumed", resumed)):
        (output / f"{label}-model.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")

    def command(label):
        return [sys.executable, "-I", "-B", str(here / "public_case.py"),
                "--model", str(output / f"{label}-model.json"), "--result", str(output / f"{label}-result.json"),
                "--identity", str(output / f"{label}-identity.json")]

    for label in ("continuous",):
        with (output / f"{label}-stdout.log").open("wb") as stdout, (output / f"{label}-stderr.log").open("wb") as stderr:
            subprocess.run(command(label), cwd=Path.cwd(), stdin=subprocess.DEVNULL, stdout=stdout,
                           stderr=stderr, timeout=50, check=True)

    with (output / "interrupted-stdout.log").open("wb") as stdout, (output / "interrupted-stderr.log").open("wb") as stderr:
        process = subprocess.Popen(command("interrupted"), cwd=Path.cwd(), stdin=subprocess.DEVNULL,
                                   stdout=stdout, stderr=stderr)
        deadline = time.monotonic() + 40
        while not checkpoint.is_file() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.005)
        if not checkpoint.is_file() or process.poll() is not None:
            raise RuntimeError("first checkpoint was not observed while the process was running")
        parent = psutil.Process(process.pid)
        tree = list(reversed(parent.children(recursive=True))) + [parent]
        pids = [p.pid for p in tree]
        for item in tree:
            try:
                item.terminate()
            except psutil.NoSuchProcess:
                pass
        _, alive = psutil.wait_procs(tree, timeout=5)
        for item in alive:
            item.kill()
        _, alive = psutil.wait_procs(alive, timeout=5)
        returncode = process.wait(timeout=5)
        if alive or returncode == 0 or (output / "interrupted-result.json").exists():
            raise RuntimeError("interruption did not stop the process tree before completion")
    checkpoint_sha256 = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    spec = importlib.util.spec_from_file_location("l01_compare_restart", here / "compare_restart.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load the restart comparator")
    comparator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(comparator)
    saved = comparator.load_checkpoint(checkpoint, checkpoint_sha256)
    if resumed["analysis"]["restart_from"] != str(checkpoint):
        raise RuntimeError("resumed model does not name the captured checkpoint")
    with (output / "resumed-stdout.log").open("wb") as stdout, (output / "resumed-stderr.log").open("wb") as stderr:
        subprocess.run(command("resumed"), cwd=Path.cwd(), stdin=subprocess.DEVNULL, stdout=stdout,
                       stderr=stderr, timeout=50, check=True)
    full = json.loads((output / "continuous-result.json").read_text(encoding="utf-8"))
    restart = json.loads((output / "resumed-result.json").read_text(encoding="utf-8"))
    comparator.load_checkpoint(checkpoint, checkpoint_sha256)
    report = comparator.compare(full, restart, saved, checkpoint_sha256)
    report.update(interruption_process_ids=pids, interrupted_exit_code=returncode, total_steps=1000)
    (output / "restart-comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
