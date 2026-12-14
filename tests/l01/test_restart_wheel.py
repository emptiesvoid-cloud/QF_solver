"""Installed-wheel Newmark interruption and resume witness."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest


@pytest.mark.skipif(os.environ.get("QF_L01_EXECUTE") != "1", reason="requires the registered L01 supervisor")
def test_newmark_interruption_resume():
    import numpy as np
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
    with np.load(checkpoint, allow_pickle=False) as archive:
        metadata = json.loads(str(archive["metadata_json"].item()))
    step = int(metadata["completed_step"])
    if not 0 < step < source["analysis"]["steps"]:
        raise RuntimeError("interrupted checkpoint is not an intermediate state")
    with (output / "resumed-stdout.log").open("wb") as stdout, (output / "resumed-stderr.log").open("wb") as stderr:
        subprocess.run(command("resumed"), cwd=Path.cwd(), stdin=subprocess.DEVNULL, stdout=stdout,
                       stderr=stderr, timeout=50, check=True)
    full = json.loads((output / "continuous-result.json").read_text(encoding="utf-8"))
    restart = json.loads((output / "resumed-result.json").read_text(encoding="utf-8"))
    if full["status"] != "PASS" or restart["status"] != "PASS":
        raise ValueError("continuous or resumed solve did not pass")
    if restart["solver"]["restart_used"] is not True or restart["solver"]["restart_step"] != step:
        raise ValueError("resumed solve did not consume the interrupted checkpoint")
    full_history = {r["step"]: r for r in full["solver"]["time_history"]}
    resumed_history = restart["solver"]["time_history"]
    if set(full_history) != set(range(1, 1001)) or [r["step"] for r in resumed_history] != list(range(step + 1, 1001)):
        raise ValueError("continuous or resumed history is incomplete")
    e, nu, rho = 210e9, 0.3, 7800.0
    modulus = e*(1-nu)/((1+nu)*(1-2*nu))
    omega = math.sqrt((modulus/6)/(rho/60))
    energy = (modulus/6)*(1e-4)**2/2
    errors = {"displacement": 0.0, "velocity": 0.0, "total_energy": 0.0}
    for row in resumed_history:
        ref = full_history[row["step"]]
        for key, scale in (("displacement", 1e-4), ("velocity", 1e-4*omega)):
            errors[key] = max(errors[key], abs(float(row["probes"]["vertex_ux"][key]) -
                                              float(ref["probes"]["vertex_ux"][key])) / scale)
        errors["total_energy"] = max(errors["total_energy"], abs(float(row["total_energy"]) -
                                                                 float(ref["total_energy"])) / energy)
    if not all(math.isfinite(value) and value <= 1e-8 for value in errors.values()):
        raise ValueError(f"restart history mismatch: {errors}")
    report = {"interruption_process_ids": pids, "interrupted_exit_code": returncode,
              "restart_step": step, "total_steps": 1000, "normalized_errors": errors, "limit": 1e-8,
              "continuous_run_verdict": full.get("run_verdict"), "resumed_run_verdict": restart.get("run_verdict")}
    (output / "restart-comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
