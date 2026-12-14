"""The registered child performs one public solve and archives its outcome."""
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import qf_solver
import solveur
from solveur.core.solvers import linear, static
from threadpoolctl import threadpool_info

from capture import Capture, digest, write_json


def run(case):
    output = Path(os.environ["L02_OUTPUT"])
    manifest_path = Path(os.environ["L02_MANIFEST"])
    reservation_path = output / "reservation.json"
    manifest = json.loads(manifest_path.read_bytes())
    reservation = json.loads(reservation_path.read_bytes())
    nodeid = manifest["nodeids"][case]
    if (case != os.environ["L02_CASE"] or reservation["case"] != case
            or nodeid != reservation["nodeid"] or nodeid != os.environ["L02_NODEID"]
            or reservation["manifest_sha256"] != digest(manifest_path)
            or reservation["model_sha256"] != digest(output / "model.json")):
        raise ValueError("case reservation identity")
    if manifest["python"].casefold() != str(Path(sys.executable).resolve()).casefold():
        raise ValueError("interpreter identity")
    site = (Path(sys.prefix) / "Lib/site-packages").resolve()
    modules = (qf_solver, solveur, linear, static)
    origins = {mod.__name__: str(Path(mod.__file__).resolve()) for mod in modules}
    if not all(Path(path).is_relative_to(site) for path in origins.values()):
        raise ValueError("unexpected installed product path")
    for path in origins.values():
        relative = Path(path).relative_to(site).as_posix()
        if digest(path) != manifest["installed_product"][relative]:
            raise ValueError(f"installed module digest mismatch: {relative}")
    model_path = output / "model.json"
    model = qf_solver.load_model(model_path)
    if {cell.type for cell in model.elements} != {"HEX8"}:
        raise ValueError("registered models require full HEX8")
    steps = 3 if case.endswith("3") else 0
    expected = dict(json.loads(model_path.read_bytes())["analysis"].get("parameters", {}))
    if (model.analysis.type != "linear_static" or model.analysis.method != "direct"
            or model.analysis.parameters != expected
            or expected.get("experimental_direct_refinement_steps", 0) != steps
            or linear.validate_residual_failure_tolerance(expected) != 1e-7):
        raise ValueError("public route or numerical settings differ from registration")
    pools = [pool for pool in threadpool_info() if pool.get("user_api") == "blas"]
    if not pools or any(pool["num_threads"] != 1 for pool in pools):
        raise ValueError("BLAS must use one thread")
    write_json(output / "identity.json", {
        "case": case, "pid": os.getpid(), "origins": origins, "python": sys.version,
        "platform": platform.platform(), "blas_pools": pools,
        "versions": {package: version(package) for package in
                     ("qf-solver", "numpy", "scipy", "pytest", "threadpoolctl", "psutil")},
        "mantissa_bits_explicit": {name: np.finfo(name).nmant for name in ("float64", "longdouble")},
        "wheel_sha256": manifest["wheel_sha256"], "model_sha256": digest(model_path),
        "reservation_sha256": digest(reservation_path), "manifest_sha256": digest(manifest_path),
        "native_api_calls_started": 1,
    })
    capture = Capture()
    start = time.monotonic()
    try:
        with capture.observe():
            result = qf_solver.solve_model(model)
    except Exception as error:
        try:
            capture.save(output, error)
        except Exception as capture_error:
            print(f"Capture persistence failed: {capture_error!r}", file=sys.stderr)
        raise
    capture.save(output)
    if len(capture.record["guards"]) != 1 or len(capture.record["reductions"]) != 1:
        raise ValueError("unexpected static path")
    primary = output / "result.json"
    qf_solver.save_result(result, primary)
    write_json(output / "api_return.json", {"status": result.status, "pid": os.getpid(),
                                          "elapsed_seconds": time.monotonic() - start,
                                          "primary_sha256": digest(primary)})
