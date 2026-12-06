"""Fresh-process readback. The product JSON is the only numerical input."""

import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from qf_solver.experimental.j7_regular import load_regular_result  # noqa: E402


def digest(a):
    return hashlib.sha256(np.asarray(a, dtype="<f8").tobytes()).hexdigest()


def independent_check(result, observation):
    mech = result.mechanics
    q = np.frompyfunc(lambda v: Q(float(v)), 1, 1)
    u = q(result.displacements) + q(result.displacements_low)
    force = q(mech.load_n)
    internal = []
    for i, j in zip(mech.indptr[:-1], mech.indptr[1:]):
        # Collapse the three represented coefficients EXACTLY, not via product row arithmetic.
        internal.append(sum(sum(Q(float(c[p])) for c in mech.channels) * u[mech.indices[p]] for p in range(i, j)))
    internal = np.array(internal, dtype=object)
    represented_r = internal - force
    rounded_r = internal.astype(float) - mech.load_n
    for actual, expected in (
        (observation["internal_n"], internal.astype(float)),
        (observation["residual_n"], rounded_r),
        (observation["reactions_n"], rounded_r[mech.fixed]),
    ):
        if not np.array_equal(actual, expected):
            raise ValueError("observable vector disagrees with independent full-row evaluation")

    support = np.zeros(len(u), dtype=object)
    support[mech.fixed] = represented_r[mech.fixed]
    nodal = (force + support).reshape(-1, 3)
    resultant = nodal.sum(axis=0)
    moment = np.cross(q(mech.coordinates_m), nodal).sum(axis=0)

    def norm(a):
        return math.sqrt(float(sum(v * v for v in a)))

    exact = [float(abs(u @ represented_r) / 2), norm(represented_r[mech.free]), norm(resultant), norm(moment)]
    return {
        "rational_absolute": exact,
        "internal_rows_checked": len(internal),
        "free_rows_checked": len(mech.free),
        "support_rows_checked": len(mech.fixed),
    }


def summarize(result):
    obs = result.observables()
    return {
        "origin": result.origin,
        "status": result.status,
        "seed_sha256": result.seed_sha256,
        "state_sha256": result.state_digest(),
        "mechanics_sha256": result.mechanics.digest(),
        "public_high_sha256": digest(result.displacements),
        "public_low_sha256": digest(result.displacements_low),
        "nonzero_low_words": int(np.count_nonzero(result.displacements_low)),
        "nonzero_high_fixed": int(np.count_nonzero(result.displacements[result.mechanics.fixed])),
        "nonzero_low_fixed": int(np.count_nonzero(result.displacements_low[result.mechanics.fixed])),
        "criteria": obs["criteria"],
        "internal_sha256": digest(obs["internal_n"]),
        "full_residual_sha256": digest(obs["residual_n"]),
        "reactions_sha256": digest(obs["reactions_n"]),
        "total_force_n": obs["total_force_n"],
        "total_moment_nm": obs["total_moment_nm"],
        **independent_check(result, obs),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_json", type=Path)
    parser.add_argument("new_report", type=Path)
    args = parser.parse_args()
    state = load_regular_result(args.public_json)
    data = summarize(state)
    with args.new_report.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, indent=2, allow_nan=False)
        out.write("\n")
