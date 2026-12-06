"""Review the 0.3.0 port using the sealed physical archive and an archived direct seed."""

import argparse
from dataclasses import fields
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from qf_solver import save_result  # noqa: E402
from qf_solver.experimental.j7_regular import load_regular_result, solve_regular_j7  # noqa: E402
from solveur.core.constraints import ConstraintReduction  # noqa: E402
from solveur.core.results import SolveResult  # noqa: E402
from solveur.experimental.j7_restitution.producer import ObservedDirect  # noqa: E402
from solveur.experimental.j7_restitution.refine import refine  # noqa: E402

SERIES = ".codex/development-runs/worktrees/j7_astra_refinement/dev-j7-astra-refinement-v1"
SEAL = "d163fba7069da60f287109bf2247fa0dc0df19e6086394b27a4eeef841d9137c"
LEGACY_CAPTURE = (
    "qf_solver_030_j7_current_20261204/.codex/development-runs/worktrees/j7_current/"
    "dev-j7-current-20261204/attempt-0001/output/numerical_state.npz"
)
LEGACY_CAPTURE_SHA = "38bf1a0172a13b1321ee78b963c0e7b79f1477a8031e78234ec46c5a82bf0bc1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def same_csr(actual, expected):
    return actual.shape == expected.shape and all(
        np.array_equal(getattr(actual, name), getattr(expected, name)) for name in ("data", "indices", "indptr")
    )


def fresh_readback(public_file, report):
    subprocess.run(
        [sys.executable, "-E", "-B", str(Path(__file__).with_name("readback.py")), str(public_file), str(report)],
        cwd=report.parent,
        check=True,
        timeout=90,
    )
    return read(report)


def verify(source):
    base = source / SERIES
    archive = base / "attempt-0001"
    files = read(archive / "archive.json")
    require(sha(archive / "archive.json") == read(base / "seal.json")["manifest_sha256"] == SEAL, "archive seal")
    require(
        files
        == {
            p.relative_to(archive).as_posix(): sha(p)
            for p in archive.rglob("*")
            if p.is_file() and p != archive / "archive.json"
        },
        "archive inventory",
    )
    require(read(archive / "identity.json")["head"] == "720579b3a5b01e86482caf7e4938fc98f898f4f0", "archive source")
    inner = archive / "autonomous-refinement"
    decision = read(inner / "outcome.json")["decision"]
    require(decision == "PASS_EXPERIMENTAL_EXACT_GATE", "unexpected archived decision")
    expected = read(inner / "guard.json")
    with np.load(inner / "trajectory.npz", allow_pickle=False) as t:
        matrix = csr_matrix((t["data"], t["indices"], t["indptr"]), shape=(432, 432))
        rhs, words = t["b"], t["x"]
    accepted, trials, candidates, stop = refine(matrix, rhs, words[0], exact_gate=True)
    require(expected == {"gate": "exact", "stop": stop, "trials": trials}, "guard ratios/decisions changed")
    require(np.array_equal(candidates, words) and np.array_equal(accepted, words[1]), "refinement drift")
    require([(r["historical"], r["exact"]) for r in trials] == [("FAIL", "FAIL"), ("FAIL", "PASS")], "regression")
    historical_out, historical_trials, _, historical_stop = refine(matrix, rhs, words[0], exact_gate=False)
    require(historical_out is None and historical_stop == "stagnation", "historical guard unexpectedly admits")
    require(historical_trials[:2] == trials, "guard operands or early decisions differ")

    old = source.parent / LEGACY_CAPTURE
    require(sha(old) == LEGACY_CAPTURE_SHA, "reference rounded stiffness archive drift")
    with np.load(old, allow_pickle=False) as operands:
        legacy_stiffness = csr_matrix(operands["stiffness_n_per_m"])

    # No new direct solve. The usual product guard still runs, on the captured seed.
    def captured_direct(self, a, b, method, parameters):
        require(same_csr(a, matrix) and np.array_equal(b, rhs), "public assembly changed A or b")
        self._validated_residual_metrics(a, b, words[0].copy(), method, parameters)
        raise AssertionError("the historical guard accepted the captured direct seed")

    # Check the other matrix as it enters reduction, before the two-word correction uses it.
    from_system = ConstraintReduction.from_system

    def checked_reduction(dofs, stiffness, loads, constraints, fixed):
        require(np.array_equal(stiffness.toarray(), legacy_stiffness.toarray()), "rounded stiffness differs")
        return from_system(dofs, stiffness, loads, constraints, fixed)

    with (
        patch.object(ObservedDirect, "solve", autospec=True, side_effect=captured_direct) as direct,
        patch.object(ConstraintReduction, "from_system", side_effect=checked_reduction) as reduction,
    ):
        result = solve_regular_j7()
        require(direct.call_count == reduction.call_count == 1, "public activation did not use the checked path")
    require(result.seed_sha256 == trials[-1]["sha256"], "public seed provenance")

    with tempfile.TemporaryDirectory() as work:
        scratch = Path(work)
        confirmed = inner / "computed-public.json"
        regenerated = scratch / "ported-public.json"
        save_result(result, regenerated)
        archived_report = fresh_readback(confirmed, scratch / "confirmed.json")
        port_report = fresh_readback(regenerated, scratch / "regenerated.json")
        require(archived_report == port_report == read(inner / "readback.json"), "public reread drift")
        require(sha(confirmed) == sha(regenerated), "public wire format drift")

        original_format = source / "research/j7_public_return/evidence"
        r2 = load_regular_result(original_format / "r2-public.json")
        require(r2.origin == "injected_offline_R2" and r2.status == "REPLAY", "diagnostic provenance changed")
        legacy = SolveResult(**{f.name: getattr(r2, f.name) for f in fields(SolveResult)})
        legacy_path = scratch / "legacy-public.json"
        save_result(legacy, legacy_path)
        legacy_sha = sha(legacy_path)
        require(
            legacy_sha
            == sha(original_format / "legacy-public.json")
            == "c98c02aba37a96b5031eaa49959ae8adb530e50772f146b11af5b80fa824f8e0",
            "default JSON format drift",
        )

    criteria = port_report["criteria"]
    expected_criteria = read(source / "research/j7_refinement/confirmation.json")["criteria"]
    require(criteria.keys() == expected_criteria.keys(), "missing or extra criteria after relecture")
    for key, row in criteria.items():
        limit = expected_criteria[key]
        require(
            row["verdict"] == "PASS"
            and row["ratio"] <= row["limit"] == limit["limit"]
            and row["denominator"] == limit["scale"]
            and row["unit"] == limit["unit"],
            f"criterion {key}",
        )
    return {
        "archive_sha256": SEAL,
        "confirmed_verdict": decision,
        "public_sha256": sha(confirmed),
        "legacy_public_sha256": legacy_sha,
        "replay": "sealed direct seed; no new direct FEM solve",
        "guards": trials,
        "historical_stop": historical_stop,
        "readback": port_report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_worktree", type=Path)
    with threadpool_limits(1):
        print(json.dumps(verify(parser.parse_args().source_worktree.resolve()), indent=2))
