"""Replay the bounded modal checker against a Fraction oracle, without FEM."""

import argparse
from fractions import Fraction
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
from threading import Event, Thread
from time import perf_counter
from zipfile import ZipFile

import numpy as np
import psutil
from scipy.sparse import csr_matrix

from solveur.core.analyses import mitc4_modal_exact as exact
from solveur.core.analyses.modal_residual_validation import validate_modal_eigenpairs


ZIP_SHA = "2ce888890f27099de92e7a58106f3b57a62c92e32c1077e706d7e6ec3e42c5c5"
RECEIPT_SHA = "ccd351faf51e46f6704219ceb161abe18b78f2b8ab469fe5029f9b1a9e2fe925"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_trial(archive, receipt):
    data = archive.read_bytes()
    validation = receipt.read_bytes()
    if sha(data) != ZIP_SHA or sha(validation) != RECEIPT_SHA:
        raise ValueError("Sealed evidence does not match the recorded digests")
    link = json.loads(validation)["source"]
    with ZipFile(BytesIO(data)) as inputs:
        if (link["archive_sha256"] != ZIP_SHA
                or sha(inputs.read("attempt/receipt.json")) != link["attempt_receipt_sha256"]
                or sha(inputs.read("attempt/ledger.json")) != link["ledger_sha256"]):
            raise ValueError("Validation receipt does not bind to the original attempt")
        payload = {}
        for item in link["capture_inventory"]:
            name = item["path"]
            if name.startswith("case/"):
                artifact = inputs.read(f"attempt/capture/{name}")
                if len(artifact) != item["bytes"] or sha(artifact) != item["sha256"]:
                    raise ValueError(f"Capture digest mismatch: {name}")
                payload[name.removeprefix("case/")] = artifact
    with (np.load(BytesIO(payload["before.npz"]), allow_pickle=False) as before,
          np.load(BytesIO(payload["after.npz"]), allow_pickle=False) as after):
        if after["performed"].item() != 1:
            raise ValueError("Refinement coverage differs")
        return before["K"], before["M"], before["values"], before["modes"], after["values"], after["modes"]


def oracle_matrices(k, m):
    def rows(matrix):
        return [{int(j): Fraction.from_float(float(row[j])) for j in np.flatnonzero(row)} for row in matrix]

    return rows(k), rows(m)


def oracle(operators, value, vector):
    """Direct rational row products and Euclidean squared norms."""
    stiffness, mass = operators
    phi = tuple(Fraction.from_float(float(v)) for v in vector)
    eig = Fraction.from_float(float(value))
    k_phi = [sum((v * phi[j] for j, v in row.items()), Fraction()) for row in stiffness]
    lm_phi = [eig * sum((v * phi[j] for j, v in row.items()), Fraction()) for row in mass]
    numerator = sum((a - b)**2 for a, b in zip(k_phi, lm_phi))
    denominator = max(sum(a*a for a in k_phi), sum(b*b for b in lm_phi))
    return numerator / denominator, denominator


def checked_pairs(k, m, values, modes, reference, *, frozen):
    result = exact.evaluate_exact(k, m, values, modes, require_frozen_operators=frozen)
    tolerance = Fraction.from_float(exact.TOLERANCE)**2
    rows = []
    for i, (value, vector, check) in enumerate(zip(values, modes.T, result.checks, strict=True), 1):
        ratio, denominator = oracle(reference, value, vector)
        expected = "PASS_CERTIFIED" if ratio <= tolerance else "FAIL"
        assert Fraction(check.residual_ratio_squared) == ratio and check.status == expected
        trial_ratio = ratio * denominator / max(denominator, 1)
        rows.append({
            "mode": i, "ratio_squared_exact": str(ratio), "ratio": math.sqrt(float(ratio)),
            "denominator_squared": float(denominator), "trial_ratio": math.sqrt(float(trial_ratio)),
            "status_native_at_1e_8": expected, "native_model_pass_at_1e_6": ratio <= Fraction.from_float(1e-6)**2,
            "trial_pass_at_decimal_1e_8": trial_ratio <= Fraction(1, 10**16),
            "maximum_integer_bits": check.max_integer_bits,
        })
    return result, rows


def counterexamples():
    cases = {}
    tol = exact.TOLERANCE
    for name, eps, status in (
        ("previous_binary64", np.nextafter(tol, 0), "PASS_CERTIFIED"),
        ("equality", tol, "PASS_CERTIFIED"),
        ("next_binary64", np.nextafter(tol, np.inf), "FAIL"),
        ("residual_far_above", 2 * tol, "FAIL"),
        ("residual_far_below", tol / 2, "PASS_CERTIFIED"),
    ):
        k = np.array([[1., 0.], [0., 0.]])
        m = np.array([[1., -eps], [0., 0.]])
        vectors = np.full((2, 1), 2.**-10)  # Makes the trial floor observable.
        values = np.ones(1)
        result, rows = checked_pairs(csr_matrix(k), csr_matrix(m), values, vectors, oracle_matrices(k, m), frozen=False)
        native = validate_modal_eigenpairs(csr_matrix(k), csr_matrix(m), values, vectors, tol)
        assert result.status == native.status == status
        assert native.checks[0].residual_ratio_squared == rows[0]["ratio_squared_exact"]
        assert rows[0]["ratio"] == eps
        cases[name] = {"eps_hex": float(eps).hex(), **rows[0]}
    k = csr_matrix([[1., np.nextafter(0., 1.)], [0., 1.]])
    m = csr_matrix(np.eye(2))
    values, modes = np.ones(1), np.ones((2, 1))
    time = exact.evaluate_exact(k, m, values, modes, seconds=0)
    integer = exact.evaluate_exact(k, m, values, modes)
    oversized = exact.evaluate_exact(k, m, values, np.ones((401, 1)))
    k_large = csr_matrix(np.ones((200, 200)))
    terms = exact.evaluate_exact(k_large, k_large, values, np.ones((200, 1)))
    for result, reason in ((time, "witness_time_budget"), (integer, "witness_integer_budget"),
                           (oversized, "witness_size_budget"), (terms, "witness_term_budget")):
        assert result.status == "INCONCLUSIVE" and result.reason == reason and not result.checks
        cases[reason] = result.status
    return cases


def measure(k, m, values, modes):
    process = psutil.Process()
    durations, peaks = [], []
    for _ in range(7):
        rss_start = process.memory_info().rss
        samples = [rss_start]
        stop = Event()

        def watch():
            while not stop.wait(.002):
                samples.append(process.memory_info().rss)

        poller = Thread(target=watch)
        poller.start()
        start = perf_counter()
        try:
            result = exact.validate_witness(k, m, values, modes, method="eigh", iterations=1)
            durations.append(perf_counter() - start)
        finally:
            stop.set()
            poller.join()
        assert result.status == "PASS_CERTIFIED"
        samples.append(process.memory_info().rss)
        peaks.append({"rss_start_bytes": rss_start, "rss_peak_observed_bytes": max(samples),
                      "rss_peak_delta_bytes": max(samples) - rss_start})
    return {"seconds_per_model": durations, "rss_samples_by_model": peaks,
            "operation_estimate_per_model": result.operation_count}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    k, m, old_values, old_modes, new_values, new_modes = read_trial(args.archive, args.receipt)
    reference = oracle_matrices(k, m)
    k, m = csr_matrix(k), csr_matrix(m)
    before, initial = checked_pairs(k, m, old_values, old_modes, reference, frozen=True)
    after, refined = checked_pairs(k, m, new_values, new_modes, reference, frozen=True)
    assert before.status == "FAIL" and [c.status for c in before.checks] == ["FAIL"] + ["PASS_CERTIFIED"] * 3
    assert after.status == "PASS_CERTIFIED"
    assert all(a["ratio"] < b["ratio"] for a, b in zip(refined, initial))
    output = {"archive_sha256": ZIP_SHA, "prior_validation_receipt_sha256": RECEIPT_SHA,
              "checker_sha256": sha(Path(exact.__file__).read_bytes()), "tolerance_hex": exact.TOLERANCE.hex(),
              "frozen_initial": initial, "frozen_refined": refined, "counterexamples": counterexamples(),
              "cost": measure(k, m, new_values, new_modes)}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
