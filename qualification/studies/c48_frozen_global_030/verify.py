"""Verify the frozen observation registry against its checked-in evidence extracts."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def digest(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def verify():
    record = read("registry.json")
    require(record["proposed_maturity"] == "QUALIFIED_BOUNDED"
            and record["decision_state"] == "PENDING_OWNER", "Owner decision")
    for path, pin in record["evidence_sha256"].items():
        require(digest(path) == pin, path)
    for name, producer in record["producers"].items():
        ledger, receipt, artifacts = (read(producer[k]) for k in ("ledger", "receipt", "artifacts"))
        require(ledger["used"] == ledger["max"] == 1
                and ledger["status"] == receipt["status"] == "COMPLETE"
                and ledger["manifest_sha256"] == receipt["manifest_sha256"] == producer["manifest_sha256"]
                and digest(producer["receipt"]) == ledger["receipt_sha256"]
                and digest(producer["artifacts"]) == receipt["artifact_sha256"]
                and len(artifacts) == receipt["files"] and receipt["accepted"] == 471
                and receipt["exit_code"] == 0 and not receipt["budget_stop"], name)

    summary = read("evidence/summary.json")
    agreed = read("evidence/global-agreement.json")
    levels = [v["step"] for v in record["covered_levels"]]
    require(levels == summary["levels"] == [0, 12, 437, 453, 463, 471], "comparison levels")
    require(agreed["sol_global"] == agreed["terra_global"] == summary["global_QF"] == "PASS"
            and not agreed["disagreements"] and agreed["guard_certified_same"], "independent global verdict")
    excerpt = read("evidence/levels.json")
    require(excerpt["path_rows"] == 472 and excerpt["selected"] == record["covered_levels"]
            and excerpt["sealed_curve_sha256"] == record["full_replay"]["sealed_curve_sha256"],
            "sealed path level excerpt")
    expected = Counter((step, name) for name, check in record["acceptance"]["observables"].items()
                       for step in check["levels"])
    rows = agreed["mechanical_checks"]
    require(expected == Counter((r["step"], r["observable"]) for r in rows), "check coverage")
    require(len(rows) == summary["checks"] == record["acceptance"]["checks"]
            == record["acceptance"]["passed"] == 91, "check count")
    for row in rows:
        check = record["acceptance"]["observables"][row["observable"]]
        sol = row["sol"]
        bound = check["atol"] + check["rtol"] * abs(sol["reference"])
        require(math.isfinite(bound) and bound == sol["limit"]
                and 0 <= sol["error"] <= bound
                and row["same_verdict"] and sol["passes"] and row["terra"]["passes"], row)
    local = record["excluded"]["cross_trajectory_cauchy"]
    require(local["verdict"] == summary["local_QF"] == agreed["sol_local"] == "FAIL"
            and agreed["local_counts_agree"] is True and agreed["terra_local"] is False
            and local["outside_by_level"] == summary["local_outside_by_level"]
            == agreed["terra_local_by_level"] == [0, 0, 570352, 578368, 579919, 580271]
            and local["terminal_max_delta_Pa"] == agreed["terra_terminal_local"]["max_abs_Pa"],
            "local exclusion")
    print("Both sealed receipts, 91 covered comparisons and the separate local FAIL verified.")


if __name__ == "__main__":
    verify()
