"""Compare complete reports from the same benchmark, one process per file."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def validate(report, input_id):
    """Reject missing evidence and mixed settings before comparing any times."""
    section = report["section"]
    samples = report["samples"]
    work = report["completed_work"]
    pools = report["env"]["pools"]
    if (
        report["mode"] != "timing" or report["status"] != "success"
        or not samples or type(work) is not int or work <= 0 or report["dofs"] <= 0
        or report["input_id"] != input_id or not report["criteria_id"]
        or not pools or any(pool["num_threads"] != 1 for pool in pools)
        or report["settings_id"] != digest([section, "timing", len(samples), pools])
        or any(not math.isfinite(s["wall_s"]) or s["wall_s"] <= 0 for s in samples)
    ):
        raise ValueError("Incomplete run, mismatched input or invalid timing settings")
    observed = report["observed"]
    if section == "full":
        if (
            report["converged"] is not True or observed["status"] != "PASS"
            or observed["verdict"] not in ("PASS", "WARNING")
            or observed["check_count"] <= 0 or observed["element_audits"] != work
        ):
            raise ValueError("Failed or incomplete solve")
        required = {"checks", "traceability", "maturity", "method", "mesh"}
        if report["analysis"] == "modal":
            required.update(("modes", "eigenvalues", "frequencies"))
            if len(observed["frequencies"]) != 3 or min(observed["frequencies"]) <= 0:
                raise ValueError("Incomplete modal result")
        elif report["analysis"] == "linear_static":
            required.update(("fields", "nodal", "u", "equilibrium", "energy_J", "work_Nm", "residual"))
            if observed["post_results"] != work or not {
                "loads", "reactions", "displacements", "internal_force", "residual"
            }.issubset(observed["vectors"]):
                raise ValueError("Incomplete static result")
        else:
            raise ValueError("Unsupported analysis")
    elif section == "assembly":
        required = {"shape", "data", "indices", "indptr"}
    elif section == "post":
        required = {"fields", "nodal"}
    else:
        raise ValueError("Unknown section")
    if any(observed.get(key) in (None, "") for key in required):
        raise ValueError("Missing comparison data")
    # Canonical serialization rejects non-finite numbers, including in nested lists.
    return digest({k: report[k] for k in (
        "input_id", "settings_id", "criteria_id", "env", "family", "analysis",
        "section", "dofs", "completed_work", "observed"
    )})


def compare(model, reference, candidate):
    if not reference or len(reference) != len(candidate):
        raise ValueError("Use balanced, nonempty process groups")
    input_id = hashlib.sha256(model.read_bytes()).hexdigest()
    if len({validate(r, input_id) for r in reference + candidate}) != 1:
        raise ValueError("Work, environment, protocol or numerical observations differ")

    def summarize(group):
        values = [sample["wall_s"] for run in group for sample in run["samples"]]
        return dict(n=len(values), median=statistics.median(values), minimum=min(values), maximum=max(values))

    ref, trial = summarize(reference), summarize(candidate)
    return dict(reference_s=ref, candidate_s=trial, speedup=ref["median"] / trial["median"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--reference", type=Path, nargs="+", required=True)
    parser.add_argument("--candidate", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    paths = args.reference + args.candidate
    if len(set(p.resolve() for p in paths)) != len(paths):
        raise ValueError("Repeated report path")

    def read(paths):
        return [json.loads(p.read_text(encoding="utf-8")) for p in paths]

    print(json.dumps(compare(args.model, read(args.reference), read(args.candidate)), indent=2))


if __name__ == "__main__":
    main()
