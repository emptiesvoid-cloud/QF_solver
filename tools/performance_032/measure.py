"""Measure one admitted input with an explicitly selected QF installation."""

from __future__ import annotations

import argparse
import cProfile
import hashlib
import json
import os
from pathlib import Path
import platform
import pstats
import sys
import time
import tracemalloc

import numpy as np
import psutil
import scipy
from threadpoolctl import threadpool_info

import solveur
from solveur.api.public import load_model, solve_model
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.post.stress import StressPostProcessor

# Same binary arithmetic is expected for these optimizations. No rounding.
CRITERIA = dict(
    static="exact finite signed fields and verdicts",
    force_N=1e-8,
    energy_rtol=1e-8,
    modal="exact finite frequencies and shapes",
    modes=3,
)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def observations(model, result):
    if (
        result.status != "PASS"
        or result.run_verdict.value == "FAIL"
        or result.audit is None
        or result.element_count != len(model.elements)
        or result.node_count != model.node_count
    ):
        raise ValueError(f"Incomplete or failed result {result.status}, {result.run_verdict.value}")
    meta = dict(
        status=result.status,
        verdict=result.run_verdict.value,
        method=result.method,
        mesh=result.mesh_report.status,
        checks=digest([c.to_dict() for c in result.audit.checks]),
        traceability=digest(result.audit.qualification.get("traceability", {})),
        maturity=digest(result.audit.qualification.get("maturity", {})),
        check_count=len(result.audit.checks),
        element_audits=len(result.audit.element_audits),
        post_results=len(result.audit.post_results),
        iterations=result.solver.get("iterations"),
        refinements=result.solver.get("direct_refinement_iterations"),
    )
    if model.analysis.type == "modal":
        if result.modes.shape != (result.dofs.ndof, 3) or not np.all(result.frequencies_hz > 0):
            raise ValueError("Incomplete modal result")
        return dict(
            **meta,
            frequencies=result.frequencies_hz.tolist(),
            modes=digest(result.modes.tolist()),
            eigenvalues=digest(result.eigenvalues.tolist()),
        )
    if len(result.element_results) != len(model.elements) or result.solver.get("converged") is not True:
        raise ValueError("Missing recovery or convergence")
    vectors = {}
    for row in result.audit.vectors:
        vec = np.zeros(row["size"])
        for entry in row["nonzero_entries"]:
            vec[entry["index"]] = entry["value"]
        vectors[row["name"]] = vec
    u = result.displacements
    work = float(u @ vectors["loads"])
    internal = float(u @ vectors["internal_force"])
    if not work > 0 or not np.isclose(work, internal, atol=0.0, rtol=CRITERIA["energy_rtol"]):
        raise ValueError("Static work imbalance")
    balance = vectors["loads"] + vectors["reactions"]
    for axis in ("UX", "UY", "UZ"):
        total = sum(balance[result.dofs.index(i, axis)] for i in range(model.node_count))
        if abs(total) > CRITERIA["force_N"]:
            raise ValueError(f"{axis} reaction imbalance {total}")
    return dict(
        **meta,
        u=digest(u.tolist()),
        energy_J=internal / 2,
        work_Nm=work,
        fields=digest(result.element_results),
        nodal=digest(result.nodal_results),
        equilibrium=digest(result.audit.equilibrium),
        vectors={k: digest(v.tolist()) for k, v in vectors.items()},
        residual=result.solver["relative_residual_norm"],
    )


def measured(path, section):
    start = time.perf_counter()
    model = load_model(path)
    read = time.perf_counter() - start
    if section == "assembly":
        dofs = model.dof_manager()
        assembler = GlobalAssembler()
        start = time.perf_counter()
        matrix = assembler.assemble_stiffness(model, dofs)
        return model, matrix, time.perf_counter() - start, read
    result = solve_model(model)
    if section == "post":
        post = StressPostProcessor()
        start = time.perf_counter()
        er = post.element_results(model, result.dofs, result.displacements)
        nr = post.nodal_results(model, er)
        return model, (er, nr), time.perf_counter() - start, read
    return model, result, time.perf_counter() - start, read


def snapshot(model, result, section):
    if section == "assembly":
        if not result.nnz or not np.isfinite(result.data).all():
            raise ValueError("Invalid stiffness")
        return dict(
            data=digest(result.data.tolist()),
            indices=digest(result.indices.tolist()),
            indptr=digest(result.indptr.tolist()),
            shape=result.shape,
        )
    if section == "post":
        if len(result[0]) != len(model.elements):
            raise ValueError("Incomplete recovery")
        return dict(fields=digest(result[0]), nodal=digest(result[1]))
    return observations(model, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, default=Path(os.environ.get("QF_RUN_DIR", ".")))
    parser.add_argument("--section", choices=["full", "assembly", "post"], default="full")
    parser.add_argument("--mode", choices=["timing", "profile", "allocations", "export"], default="timing")
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=1)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    env = dict(
        os=platform.platform(),
        cpu=platform.processor(),
        ram_bytes=psutil.virtual_memory().total,
        python=sys.version,
        numpy=np.__version__,
        scipy=scipy.__version__,
        pools=[
            {k: p[k] for k in ("internal_api", "version", "num_threads", "architecture") if k in p}
            for p in threadpool_info()
        ],
    )
    if not env["pools"] or any(p["num_threads"] != 1 for p in env["pools"]):
        raise ValueError("Expected single-thread BLAS")
    proc = psutil.Process()
    key = hashlib.sha256(args.input.read_bytes()).hexdigest()
    report = dict(
        input_id=key,
        settings_id=digest([args.section, args.mode, args.repeat, env["pools"]]),
        criteria_id=digest(CRITERIA),
        mode=args.mode,
        section=args.section,
        env=env,
        origin=solveur.__file__,
        samples=[],
    )
    for run in range(args.repeat):
        profile = cProfile.Profile()
        if args.mode == "allocations":
            tracemalloc.start()
        io = proc.io_counters().write_bytes
        if args.mode == "profile":
            profile.enable()
        cpu = time.process_time()
        model, result, wall, read = measured(args.input, args.section)
        cpu = time.process_time() - cpu
        profile.disable()
        mem = proc.memory_info()
        sample = dict(
            wall_s=wall,
            cpu_with_setup_s=cpu,
            read_s=read,
            rss_bytes=mem.rss,
            process_peak_bytes=getattr(mem, "peak_wset", None),
            write_bytes=proc.io_counters().write_bytes - io,
        )
        if args.mode == "allocations":
            sample["tracked_peak_bytes"] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        if args.mode == "profile":
            with (args.out / f"profile-{run}.txt").open("x", encoding="utf-8") as f:
                stats = pstats.Stats(profile, stream=f).strip_dirs()
                stats.sort_stats("cumulative").print_stats(90)
                stats.sort_stats("tottime").print_stats(40)
        if args.mode == "export":
            start = time.perf_counter()
            payload = json.dumps(result.to_dict(), allow_nan=False).encode()
            (args.out / f"result-{run}.json").write_bytes(payload)
            sample.update(export_s=time.perf_counter() - start, json_bytes=len(payload))
        if args.section == "full":
            exe = result.solver.get("execution", {})
            sample.update(assembly_s=exe.get("assembly_seconds"), linear_s=exe.get("linear_solve_seconds"))
        observed = snapshot(model, result, args.section)
        if run and report["observed"] != observed:
            raise ValueError("Non-reproducible observations")
        report.update(
            observed=observed,
            completed_work=len(model.elements),
            dofs=model.dof_manager().ndof,
            family=model.elements[0].type,
            analysis=model.analysis.type,
        )
        report["samples"].append(sample)
        print(report["family"], report["dofs"], sample, flush=True)
        del result, model
    report.update(status="success", converged=True if args.section == "full" else None)
    with (args.out / "measurement.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
