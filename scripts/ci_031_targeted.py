"""Isolated corrective checks on the frozen 0.3.1 checkout. No aggregate release credit."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import ci_031_composition as c
from ci_031_convergence import REVISED

PARENT = "581fd0ce860df3aa8728be7246999e8c563864b2"
PRIOR = (52002665546, 52003979789, 52004938752, 52048707377)
WITNESSES = [
    "tests/integration/test_api_and_cli.py::test_rbe2_example_runs_through_api_cli_audit_and_vtu_export",
    "tests/unit/test_modal_two_dof_independent_oracle.py::test_two_dof_eigenvalues_match_independent_characteristic_polynomial",
    "tests/verification/test_mitc4_harmonic_vnv.py::test_mitc4_harmonic_matches_modal_closed_form_and_static_limit",
    "tests/verification/test_mitc4_modal_plate_vnv.py::test_mitc4_plate_first_four_modes_converge_to_navier_reference",
]
PHASE = "targeted-corrections-2"
PURPOSE = "Test corrected oracles, independently solve the six dynamic points, measure TET10 sparse work and compare the spectrum"


def cases():
    p = c.plan()
    c.require(set(WITNESSES) <= set(p["select"]["engineering"]), "witness drift")
    return dict(zip(["rbe2", "oracle", "harmonic", "navier", "mesh02", "mesh12"],
                    WITNESSES + [p["select"]["benchmark"][i] for i in (1, 11)], strict=True))


def constraints(key):
    stage = c.limits("benchmark" if key.startswith("mesh") else "engineering")
    stage["stage"] = PHASE+"-"+key
    stage["limits"]["seconds"] = 420 if key == "mesh12" else 210
    return stage


def manifest(head, run_id, fast):
    p = c.plan()
    c.require(type(run_id) is int and run_id > 0 and run_id not in PRIOR
              and c.git(c.ROOT, "show", "-s", "--format=%P", head).decode().split() == [PARENT], "history")
    limits = {k: constraints(k) for k in cases()}
    total = sum(v["limits"]["seconds"] for v in limits.values())
    c.require(total <= 1800 and len(cases()) == len(set(cases().values())) == 6, "scope")
    return dict(repository=c.REPOSITORY, event="workflow_dispatch", ref=c.REF, sha=head, parents=[PARENT],
                run_id=run_id, run_attempt=1, workflow=c.PRODUCER, workflow_sha256=c.digest(c.git(c.ROOT, "show", head+":"+c.PRODUCER)),
                environment=c.ENVIRONMENT, science=c.SCIENCE, tests=c.TESTS, plan_sha256=c.PIN, composition=c.LOCK,
                reference=p["reference"], governance_delta=c.transfer(head), m2j=0, caps=limits,
                transfer="ACCEPT_EXACT_SOURCE_EVIDENCE_ONLY", fast=fast, prior_failure=c.FAILED_RUN,
                tail_failure=c.TAIL_RUN, selection=cases(), revisions=REVISED, phase=PHASE, purpose=PURPOSE, ceiling=total,
                disposition="MEASUREMENTS_ONLY")


def matrix_summary(a):
    import numpy as np
    raw = a.toarray() if hasattr(a, "toarray") else np.asarray(a)
    return dict(shape=list(raw.shape), nnz=int(a.nnz if hasattr(a, "nnz") else np.count_nonzero(raw)),
                sha256=hashlib.sha256(raw.tobytes()).hexdigest(), norm=float(np.linalg.norm(raw)),
                symmetry=float(np.linalg.norm(raw-raw.T)))


def modal_record(local):
    import numpy as np
    from scipy.linalg import eigh
    k, m, x, lam = (local[i] for i in ("kff", "mff", "vectors", "values"))
    if k.shape[0] > 2600:
        return {"dimension": k.shape[0]}
    km, mm = matrix_summary(k), matrix_summary(m)
    gram = x.T @ (m @ x)
    res = np.linalg.norm(k@x - (m@x)*lam, axis=0)
    scale = np.linalg.norm(k@x, axis=0) + abs(lam)*np.linalg.norm(m@x, axis=0)
    result = dict(K=km, M=mm, values=lam.tolist(), hz=(np.sqrt(lam)/(2*np.pi)).tolist(), gram=gram.tolist(),
                  residual=res.tolist(), relative=(res/scale).tolist(), threshold=local["residual_limit"],
                  method=local["used_method"], validation=local["validation"].to_dict())
    a, b = [v.toarray() if hasattr(v, "toarray") else v for v in (k, m)]
    chol = np.linalg.cholesky(b)
    std = np.linalg.solve(chol, np.linalg.solve(chol, a).T)
    ref = eigh(std, driver="evd", eigvals_only=True)
    result.update(reference=ref[:len(lam)+1].tolist(), count_positive=int(np.sum(ref > 0)),
                  mass_condition=float(np.linalg.cond(b)), whitened_condition=float(ref[-1]/ref[0]))
    # No product decision is overridden. Retain the native refusal alongside
    # a separate check of the represented pairs at the campaign tolerance.
    from solveur.core.analyses.bounded_modal_exact import ResidualLimits, evaluate_bounded
    limits = ResidualLimits("TET10_DIAGNOSTIC_ONLY", 1e-8, 2600, 6, 600000, 7800000, 2048, 40., 768*1024**2)
    ka, ma = k.tocsr(copy=True), m.tocsr(copy=True)
    ka.sort_indices()
    ma.sort_indices()
    status = evaluate_bounded(ka, ma, lam, x, limits=limits, tolerance=1e-8, seconds=40.)
    result["diagnostic_only"] = status.to_dict()
    result["legacy"] = {key: local["diagnostics"].get(key) for key in
                        ["max_relative_residual", "mass_orthogonality_error", "stiffness_diagonal_error"]}
    return result


def observe(call, output):
    import numpy as np
    tb = call.excinfo.value.__traceback__
    while tb:
        frame = tb.tb_frame
        loc = frame.f_locals
        name = frame.f_code.co_name
        if name == "_validated_residual_metrics" and "relative_upper_bound" in loc:
            a, x, b = (loc[i] for i in ("matrix", "solution", "rhs"))
            out = dict(matrix=matrix_summary(a), method=loc["method"],
                       bound=float(loc["relative_upper_bound"]), limit=float(loc["limit"]),
                       residual=float(loc["residual"]), relative=float(loc["relative"]))
            output["linear"] = out
            if len(x) <= 300 and np.iscomplexobj(x):
                from fractions import Fraction as Q
                def parts(z):
                    return Q(float(z.real)), Q(float(z.imag))
                xx = list(map(parts, x))
                ra = rb = ab = Q(0)
                for row, y in zip(a.toarray(), b, strict=True):
                    re = im = Q(0)
                    for z, (u, v) in zip(row, xx, strict=True):
                        if z:
                            r, i = parts(z)
                            re += r*u - i*v
                            im += r*v + i*u
                    d, e = parts(y)
                    ra += (re-d)**2 + (im-e)**2
                    rb += d*d + e*e
                    ab += re*re + im*im
                out.update(exact_rhs_ratio=float(ra/rb)**0.5,
                           exact_relative=float(ra/max(rb, ab))**0.5,
                           exact_accepted=bool(ra <= Q(float(loc["limit"]))**2 * max(rb, ab)),
                           condition=float(np.linalg.cond(a.toarray())))
        if name == "solve" and "frequency_index" in loc:
            output["sweep"] = dict(index=int(loc["frequency_index"]), hz=float(loc["frequency"]),
                                   K=matrix_summary(loc["reduced_stiffness"]), M=matrix_summary(loc["reduced_mass"]))
            if len(loc["reduced_loads"]) == 240:
                from scipy.sparse.linalg import spsolve
                from solveur.core.solvers.exact_residual import exact_complex_residual
                data = []
                output["countercheck_only"] = data
                for freq in loc["frequencies"]:
                    w = 2*np.pi*freq
                    z = (loc["reduced_stiffness"] + (1j*w)*loc["reduced_damping"] -
                         (w**2)*loc["reduced_mass"]).tocsr()
                    loads = loc["reduced_loads"].astype(complex)
                    candidate = spsolve(z.tocsc(), loads)
                    ok, value = exact_complex_residual(z, loads, candidate, 1e-7, deadline=time.perf_counter()+5)
                    oracle = np.linalg.solve(z.toarray(), loads)
                    data.append(dict(hz=float(freq), exact=bool(ok), residual=str(value),
                                     norm=float(np.linalg.norm(candidate)),
                                     relative_difference=float(np.linalg.norm(candidate-oracle)/np.linalg.norm(oracle))))
        if name == "solve" and all(i in loc for i in ("validation", "vectors", "kff", "mff", "values")):
            output["modal"] = modal_record(loc)
        if name == "_point" and "size" in loc:
            output["size"] = loc["size"]
        if name == "run" and "modal" in loc and "frequency_ratios" in dir(loc.get("self")):
            output["harmonic_modes"] = list(map(float, loc["modal"].frequencies_hz))
        if name == WITNESSES[1].split("::")[1]:
            basis = loc["basis"]
            k, m, x, lam = loc["stiffness"], loc["mass"], basis.modes, basis.eigenvalues
            output["two"] = dict(values=lam.tolist(), vectors=x.tolist(), mass=(x.T@m@x).tolist(),
                                 stiffness=basis.projected_stiffness.tolist(),
                                 absolute=np.linalg.norm(k@x-(m@x)*lam, axis=0).tolist())
        if name == WITNESSES[0].split("::")[1]:
            result = loc["result"]
            output["rbe2"] = dict(equilibrium=result.audit.equilibrium, displacement=np.ravel(result.displacements).tolist(),
                                  mesh=frame.f_globals["check_mesh"](loc["model"]).status,
                                  cli=loc["completed"].returncode)
        tb = tb.tb_next


def worker(key):
    out = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    c.require(Path.cwd() == c.SOURCE and c.rev(c.SOURCE, "HEAD") == c.TESTS and out == Path(os.environ["TEMP"])
              and os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1", "worker origin")
    os.environ.update(HYPOTHESIS_STORAGE_DIRECTORY=str(out/"hypothesis"), MKL_NUM_THREADS="1")
    sys.path[:0] = [str(c.SOURCE/"src"), str(c.SOURCE)]
    from importlib.util import find_spec
    c.require(Path(find_spec("solveur").origin).resolve() == c.SOURCE/"src/solveur/__init__.py", "solver")
    import pytest
    from ci_main_reviewed_suite import ExactSuite, PartitionEvidence
    node = cases()[key]
    path = node.split("::")[0]
    if path in REVISED:
        c.require(c.sha(c.SOURCE/path) == REVISED[path], "worker test identity")
    audit = dict(node=node, peak_sampled=0, files={}, observations={})
    import threading
    stop = threading.Event()

    def sample():
        fs = os.statvfs(out)
        audit["peak_sampled"] = max(audit["peak_sampled"], (fs.f_blocks-fs.f_bavail)*fs.f_frsize)

    def poll():
        while not stop.wait(0.10):
            sample()

    class Evidence:
        def pytest_runtest_makereport(self, item, call):
            if call.excinfo is not None:
                try:
                    observe(call, audit["observations"])
                except Exception:
                    audit["observation_error"] = traceback.format_exc()[-1200:]

    watcher = threading.Thread(target=poll, daemon=True)
    watcher.start()
    try:
        code = pytest.main([node, "-q", "--tb=short", "-p", "no:cacheprovider", f"--junitxml={out/'junit.xml'}"],
                           plugins=[Evidence(), ExactSuite([node], {}), PartitionEvidence(out)])
    finally:
        stop.set()
        watcher.join()
        sample()
        for path in out.rglob("*"):
            if not path.is_symlink() and path.is_file():
                stat = path.stat()
                audit["files"][path.relative_to(out).as_posix()] = [stat.st_size, stat.st_blocks*512]
        (out/"audit.json").write_text(json.dumps(audit, default=str, allow_nan=False))
    return int(code)


def run(tmp):
    m = c.verify_signed(c.read(tmp/"admission.json"), c.plan())
    c.equal(m, manifest(c.rev(c.ROOT, "HEAD"), int(os.environ["GITHUB_RUN_ID"]), m["fast"]), "wrong admission")
    c.check_source(c.SOURCE, c.contract())
    c.save(tmp/"runtime.json", c.runtime())
    failed = []
    start = time.monotonic()
    for key, node in cases().items():
        folder = tmp/key
        stage = constraints(key)
        c.require(time.monotonic()-start+stage["limits"]["seconds"] < 7200, "wall budget")
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "worker", key]
        path = node.split("::")[0]
        dest = c.SOURCE/path
        original = dest.read_bytes()
        c.require(original == c.git(c.ROOT, "show", c.TESTS+":"+path), "unexpected baseline")
        try:
            if path in REVISED:
                replacement = (c.ROOT/path).read_bytes()
                c.require(c.digest(replacement) == REVISED[path], "unexpected patch")
                dest.write_bytes(replacement)
                c.equal(c.git(c.SOURCE, "diff", "--name-only").decode().splitlines(), [path], "overlay scope")
            code = subprocess.run(c.linux_args(stage, folder, cmd), cwd=c.SOURCE).returncode
            if path in REVISED:
                c.require(c.sha(dest) == REVISED[path], "mutation")
        finally:
            if path in REVISED:
                dest.write_bytes(original)
        c.require(code in (0, 1), "mandatory infrastructure stop")
        c.validate_supervisor(stage, c.read(folder/"supervisor.json"), expected_exit=code)
        row, = [c.decode(line) for line in (folder/"node-results.jsonl").read_bytes().splitlines()]
        c.require(row["nodeid"] == node and row["outcome"] == ("FAIL" if code else "PASS")
                  and c.read(folder/"audit.json")["node"] == node, "incomplete record")
        print(key, row["outcome"], flush=True)
        if code:
            failed.append(key)
        c.check_source(c.SOURCE, c.contract())
    c.save(tmp/"summary.json", dict(phase=PHASE, failed=failed, count=len(cases()), promotion=False))
    return int(bool(failed))


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        raise SystemExit(worker(sys.argv[2]))
    raise SystemExit(run(Path(os.environ["RUNNER_TEMP"])/"qf031-ext"))

