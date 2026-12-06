"""Rebuild both fixed J7 witnesses using only the installed wheel and compare the public readback."""

import argparse
from dataclasses import replace
from decimal import Decimal as D, localcontext
from hashlib import sha256
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch

import numpy as np
import scipy
from threadpoolctl import threadpool_info, threadpool_limits

import qf_solver
import solveur
from qf_solver.experimental import j7_distorted, j7_regular
from solveur.experimental.j7_distorted import operator, result, solver, words
from solveur.experimental.j7_restitution import refine

ARMS = ("centre", "mean")
DIST = Path(".codex/development-runs/worktrees/j7_distorted_product/dev-j7-distorted-product-v1")
HIST = Path(".codex/development-runs/worktrees/j7_distorted_volume/dev-j7-distorted-volume-v1")
PROOF = Path("research/j7_distorted_product/controller/official-result.json")
HIST_PROOF = Path("research/j7_distorted_mean/confirmation/PHYSICAL_RESULTS.json")
CONFIRMED = "9dfbae48beca38f93db1c280f869c16f80c0edd2"
REPORT = "efdfb17d2152f0df92d07487debfe924df4bea96"
MANIFEST = "7dcd0f1af8bed566b8bd48960f7950ac322792f1e6b7d3b4ef1f981830912a75"
FACE_ORACLE = Path("research/j7_distorted_mean/face_oracle.py")
REFERENCES = {
    PROOF: "798143622b9f63c56fecf91a10b468bf694e939eac497ac603130d6f2e59205e",
    HIST_PROOF: "670063eee656ea7840ad430abe44f9b5f7e78a11a6c7f78ab7112dcfc94157f3",
    FACE_ORACLE: "8f1613519e010c153c094cbbd7de6b547ca792fb3cf785db2994919e1c012a46",
}
REGULAR_PUBLIC = "da837e4e0a7b376d0983e401d4daa52ad4da1a3e8a0cff66d59d7086d3634209"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(a):
    return sha256(a.tobytes()).hexdigest()


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def pair(w):
    return {"hi": digest(w.hi), "lo": digest(w.lo)}


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, allow_nan=False, indent=2)
        out.write("\n")


def runtime():
    package = distribution("qf-solver")
    location = Path(package.locate_file("")).resolve()
    require(location.is_relative_to(Path(sys.prefix).resolve()), "QF Solver is outside the virtual environment")
    require(sys.flags.isolated and Path.cwd() == Path(__file__).resolve().parent, "run the copied script with -I")
    modules = (qf_solver, solveur, j7_distorted, j7_regular, operator, result, solver, words, refine)
    files = [Path(m.__file__).resolve() for m in modules]
    require(all(p.is_relative_to(location) for p in files), "QF Solver imports escaped the wheel")
    pools = [
        {k: p[k] for k in ("internal_api", "version", "architecture", "num_threads")}
        for p in threadpool_info()
        if p["user_api"] == "blas"
    ]
    require(all(p["num_threads"] == 1 for p in pools), "expected one BLAS thread")
    return dict(
        python=sys.version.split()[0],
        numpy=np.__version__,
        scipy=scipy.__version__,
        version=package.version,
        blas=pools,
        site_packages=str(location),
        modules={str(p.relative_to(location)).replace(os.sep, "/"): file_hash(p) for p in files},
    )


def mesh():
    x = np.array(
        [
            (20.0 * i / 4, j / 2, 0.04 * (k / 2) + 0.006 * ((20.0 * i / 4) / 20.0) * (j / 2 - 0.5))
            for k in range(3)
            for j in range(3)
            for i in range(5)
        ]
    )
    offsets = np.array([0, 1, 6, 5, 15, 16, 21, 20], dtype="<i8")
    cells = np.stack([15 * k + 5 * j + i + offsets for k in range(2) for j in range(2) for i in range(4)])
    return x, cells


def state_words(state):
    return dict(k=pair(state.blocks), u=pair(state.u))


def produce(arm, directory):
    x, cells = mesh()
    require(np.count_nonzero(x[:, 0] == 0.0) * 3 == 27 and x.size == 135, "distorted witness size")
    system = dict(coordinates=digest(x), connectivity=digest(cells))
    trace = []
    build_blocks = solver.element_blocks
    correct = solver.corrected_displacement

    def observe_blocks(coordinates, connectivity, formulation):
        # Record the actual dev/vol arrays from the unmodified element computation.
        def returned(frame, event, output):
            if event == "return" and frame.f_code is build_blocks.__code__ and output is not None:
                system.update(
                    deviatoric=pair(frame.f_locals["dev"]), volumetric=pair(frame.f_locals["vol"]), blocks=pair(output)
                )

        previous = sys.getprofile()
        sys.setprofile(returned)
        try:
            return build_blocks(coordinates, connectivity, formulation)
        finally:
            sys.setprofile(previous)

    def observe_solve(k, force, fixed):
        free = ~fixed
        system.update(
            global_K=pair(k),
            reduced_A=pair(k[np.ix_(free, free)]),
            force=digest(force),
            fixed=digest(fixed),
            reduced_b=digest(force[free]),
        )
        displacement, residuals = correct(k, force, fixed)
        trace.extend(residuals)
        return displacement, residuals

    with (
        patch.object(solver, "element_blocks", observe_blocks),
        patch.object(solver, "corrected_displacement", observe_solve),
    ):
        state = j7_distorted.solve_distorted_j7(x, cells, formulation=arm)
    path = directory / "state.npz"
    state.save(path)
    return dict(
        pid=os.getpid(),
        system=system,
        solver_trace_N=trace,
        corrections=len(trace) - 1,
        words=state_words(state),
        observables=state.observables(),
        state_sha256=file_hash(path),
    )


def affine(state):
    x = words.Words.of(state.coordinates) * (words.Words.of(1.0) / words.Words.of(1e6))
    internal = words.matvec(state.blocks, x[state.cells].reshape(16, 1, 24))
    nodal = words.Words.of(np.zeros((45, 3)))
    for cell, element_force in zip(state.cells, internal):
        nodal[cell] = nodal[cell] + element_force.reshape(8, 3)
    return dict(
        affine_N=internal.hi.tolist(),
        affine_lo_N=internal.lo.tolist(),
        assembled_affine_N=nodal.hi.tolist(),
        assembled_affine_lo_N=nodal.lo.tolist(),
    )


def readback(arm, directory):
    path = directory / "state.npz"
    state = j7_distorted.DistortedResult.load(path)
    require(state.arm == arm and not state.single_word_assembly, "public formulation or arithmetic")
    fixed = np.repeat(state.coordinates[:, 0] == 0.0, 3)
    require(
        not (state.u.hi[fixed].any() or state.u.lo[fixed].any()) and np.count_nonzero(state.u.lo) == 108,
        "prescribed DOF or missing low word",
    )
    obs = state.observables()
    high_only = replace(state, u=words.Words.of(state.u.hi)).observables()
    require(
        obs["reaction_lo_N"] != high_only["reaction_lo_N"] and obs["cuts"] != high_only["cuts"],
        "the displacement low word did not affect reactions and cuts",
    )
    return dict(
        pid=os.getpid(),
        words=state_words(state),
        observables=obs,
        state_sha256=file_hash(path),
        low_nonzero=int(np.count_nonzero(state.u.lo)),
        **affine(state),
        high_only_residual_N=high_only["criteria"]["dof_equilibrium_residual_relative"]["numerator"],
    )


def regular(directory, action):
    path = directory / "regular.json"
    if action == "produce":
        trace = []
        original = refine.refine

        def observe(*args, **kwargs):
            result = original(*args, **kwargs)
            trace.extend(result[1])
            return result

        with patch.object(refine, "refine", observe):
            state = j7_regular.solve_regular_j7()
        qf_solver.save_result(state, path)
    else:
        state = j7_regular.load_regular_result(path)
        trace = []
    require(len(state.mechanics.free) == 432 and len(state.mechanics.fixed) == 27, "regular system size")
    return dict(
        pid=os.getpid(),
        origin=state.origin,
        trials=trace,
        seed=state.seed_sha256,
        words=dict(hi=digest(state.displacements), lo=digest(state.displacements_low)),
        observables=state.observables(),
        state_sha256=file_hash(path),
    )


def archive(root, arm, base, expected):
    dest = root / base / arm / "attempt-0001"
    inventory = {
        p.relative_to(dest).as_posix(): file_hash(p)
        for p in dest.rglob("*")
        if p.is_file() and p.name != "archive.json"
    }
    archive_path = dest / "archive.json"
    require(
        file_hash(archive_path) == expected == read(dest.parent / "seal.json")["sha256"]
        and read(archive_path) == inventory,
        "archive reference: " + arm,
    )
    return dest


def compare_affine(path, rr, oracle):
    def decimals(a):
        return np.vectorize(D.from_float, otypes=[object])(np.asarray(a, dtype=float))

    def norm(a):
        return sum(t * t for t in a.flat).sqrt()

    with np.load(path, allow_pickle=False) as data, localcontext() as ctx:
        ctx.prec = 80
        face, exterior = oracle(decimals(data["coordinates"]), data["cells"], 1 / (1 - 2 * D.from_float(0.495)))
        calculated = decimals(rr["affine_N"]) + decimals(rr["affine_lo_N"])
        assembled = decimals(rr["assembled_affine_N"]) + decimals(rr["assembled_affine_lo_N"])
        errors = [norm(a - b) for a, b in zip(calculated, face.reshape(16, 24))]
        rel = [err / norm(b) for err, b in zip(errors, face.reshape(16, 24))]
        return dict(
            element_error_N=list(map(float, errors)),
            max_element_N=float(max(errors)),
            max_element_relative=float(max(rel)),
            assembled_error_N=float(norm(assembled - exterior)),
        )


def check_j7(obs, decision_field):
    require(
        len(obs["criteria"]) == 4
        and all(c["ratio"] <= 1e-10 and c[decision_field] == "PASS" for c in obs["criteria"].values()),
        "J7 thresholds",
    )


def exercise(source, directory, wheel):
    directory.mkdir()
    for arm in (*ARMS, "regular"):
        for action in ("produce", "readback"):
            subprocess.run(
                [sys.executable, "-I", "-B", __file__, action, arm, str(directory)], cwd=Path.cwd(), check=True
            )
    compare(source, directory, wheel)


def compare(source, directory, wheel):
    # The producing and reading processes have exited before the reference archives are opened.
    installed = json.loads(distribution("qf-solver").read_text("direct_url.json"))
    require(installed["archive_info"]["hashes"]["sha256"] == file_hash(wheel), "installed wheel identity")
    for path, digest in REFERENCES.items():
        require(
            sha256((source / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest,
            "reference provenance: " + str(path),
        )
    proof = read(source / PROOF)
    history = read(source / HIST_PROOF)
    require(proof["head"] == CONFIRMED and proof["manifest_sha256"] == MANIFEST, "prototype provenance")
    oracle = runpy.run_path(str(source / FACE_ORACLE))["integrate_boundary"]
    arms = {}
    for arm in ARMS:
        saved = read(directory / f"{arm}-produce.json")
        rr = read(directory / f"{arm}-readback.json")
        expected = proof["arms"][arm]
        old = history["arms"][arm]
        hist = archive(source, arm, HIST, old["archive_manifest_sha256"])
        hist_ratios = read(hist / "readback.json")["observables"]["criteria"]
        require(
            hist_ratios == old["observables"]["criteria"]
            and not any(c["status"] == "PASS" for c in hist_ratios.values()),
            "historical 0/4",
        )
        official = archive(source, arm, DIST, expected["archive_manifest_sha256"])
        confirmed = read(official / "read.json")
        for stage, keys in (
            ("mesh and loading", ("coordinates", "connectivity", "fixed", "force", "reduced_b")),
            ("element assembly", ("deviatoric", "volumetric", "blocks")),
            ("global assembly", ("global_K", "reduced_A")),
        ):
            require(all(saved["system"][k] == expected["production"]["system"][k] for k in keys), f"{arm}: {stage}")
        require(
            saved["solver_trace_N"] == expected["solver"]["residuals_N"]
            and saved["words"]["u"] == {n: confirmed["words"]["u_" + n] for n in ("hi", "lo")},
            arm + ": computed displacement",
        )
        require(
            rr["pid"] != saved["pid"] and rr["words"] == saved["words"] and rr["state_sha256"] == saved["state_sha256"],
            arm + ": public format or readback",
        )
        require(rr["observables"] == saved["observables"] == confirmed["observables"], arm + ": observables")
        for key in ("affine_N", "affine_lo_N", "assembled_affine_N", "assembled_affine_lo_N"):
            require(rr[key] == confirmed[key], arm + ": affine forces")
        check_j7(rr["observables"], "status")
        require(rr["high_only_residual_N"] > 1e-10, arm + ": rounding control")
        check = compare_affine(directory / arm / "state.npz", rr, oracle)
        require(check == expected["affine"], arm + ": independent affine comparison")
        arms[arm] = dict(
            historical_ratios=hist_ratios,
            historical_archive_sha256=old["archive_manifest_sha256"],
            confirmed_archive_sha256=expected["archive_manifest_sha256"],
            confirmed_result_sha256=expected["state_sha256"],
            wheel_result_sha256=rr["state_sha256"],
            npz_bytes_match=rr["state_sha256"] == expected["state_sha256"],
            producer_pid=saved["pid"],
            reader_pid=rr["pid"],
            words=rr["words"],
            system=saved["system"],
            corrections=saved["corrections"],
            solver_trace_N=saved["solver_trace_N"],
            high_only_residual_N=rr["high_only_residual_N"],
            observables=rr["observables"],
            affine=check,
        )
    reg, rr = [read(directory / f"regular-{action}.json") for action in ("produce", "readback")]
    require(
        rr["pid"] != reg["pid"]
        and rr["words"] == reg["words"]
        and rr["observables"] == reg["observables"]
        and rr["state_sha256"] == reg["state_sha256"],
        "regular: public readback",
    )
    require(reg["origin"] == rr["origin"] == "computed_refined_exact", "regular: autonomous result")
    require(rr["state_sha256"] == REGULAR_PUBLIC, "regular: output differs from integrated confirmation")
    check_j7(rr["observables"], "verdict")
    require(
        [(r["historical"], r["exact"]) for r in reg["trials"]] == [("FAIL", "FAIL"), ("FAIL", "PASS")],
        "regular: historical/exact gates",
    )
    write(
        directory / "comparison.json",
        dict(
            runtime=runtime(),
            wheel=wheel.name,
            wheel_sha256=file_hash(wheel),
            prototype_execution=CONFIRMED,
            prototype_report=REPORT,
            prototype_manifest_sha256=MANIFEST,
            arms=arms,
            regular=dict(
                trials=reg["trials"],
                origin=rr["origin"],
                words=rr["words"],
                producer_pid=reg["pid"],
                reader_pid=rr["pid"],
                sha256=rr["state_sha256"],
                observables=rr["observables"],
            ),
        ),
    )


def child(action, arm, directory):
    if arm == "regular":
        data = regular(directory, action)
    else:
        dest = directory / arm
        if action == "produce":
            dest.mkdir()
            data = produce(arm, dest)
        else:
            data = readback(arm, dest)
    write(directory / f"{arm}-{action}.json", data)


if __name__ == "__main__":
    with threadpool_limits(1):
        runtime()
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("action", choices=("exercise", "compare", "produce", "readback"))
        parser.add_argument("source_or_arm")
        parser.add_argument("new_run_directory", type=Path)
        parser.add_argument("--wheel", type=Path)
        args = parser.parse_args()
        root = args.new_run_directory.resolve()
        if args.action == "exercise":
            exercise(Path(args.source_or_arm).resolve(), root, args.wheel.resolve())
        elif args.action == "compare":
            compare(Path(args.source_or_arm).resolve(), root, args.wheel.resolve())
        else:
            child(args.action, args.source_or_arm, root)
