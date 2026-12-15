"""Record the six-case decision before M2. No native solver or matrix conversions."""

from pathlib import Path
import hashlib
import json
import sys


def read(p):
    return json.loads(p.read_bytes())


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
before = read(here / "preflight.json")
frozen = read(here / "freeze.json")
seal = sha(here / "freeze.json")
assert before["passed"] and before["wheel"] == frozen["wheel"]
assert all(sha(home / k) == v for k, v in frozen["files"].items())
assert all(sha(home / k) == v for k, v in before["retained"].items())
assert read(home / "counter/gateA.json")["passed"]
required = ["NR" + str(k) for k in range(1, 7)]
assert set(f.name for f in (home / "states").iterdir()) == set(required)
spent = 0.0
peak = 0
calls = []
for r in (home / "jobs").glob("*/receipt.json"):
    row = read(r)
    spent += row["charged_s"]
    peak = max(peak, row["peak_job_commit_bytes"])
    assert row["active_processes_after"] == 0 and not row["stop_reason"] and row["charged_s"] <= 1200
    assert row["peak_job_commit_bytes"] <= row["job_commit_limit_bytes"] == 2**32
    assert row["command_sha256"] == sha(r.with_name("command.json"))
    assert all(sha(r.parent / "logs" / name) == v for name, v in row["logs"].items())
    if row["stage"] == "native":
        calls.append(row["label"])
assert sorted(calls) == required and spent < 7200
assert abs(read(home / "jobs" / out.name / "command.json")["prior_s"] - spent) < 1e-8
decisions = {}
checks = {}
allowed = {
    ("solveur.mesh.validation_rank", 42, 72),
    ("solveur.core.solvers.policy", 235, 72),
    *(("solveur.core.audit", line, n) for line in (85, 86) for n in (72, 150)),
}
for cell in required:
    folder = home / "states" / cell
    expected = before["old_seal"] if cell in before["prior_calls"] else seal
    token = read(folder / "reservation.json")
    assert token["freeze"] == expected and token["wheel"] == before["wheel"]
    assert token["nodeid"] == frozen["models"][cell]["nodeid"]
    assert read(folder / "started.json")["public_calls"] == 1 and read(folder / "started.json")["enforce_policy"]
    imports = read(folder / "imports.json")
    assert imports["wheel"] == before["wheel"] and all(p["num_threads"] == 1 for p in imports["pools"])
    proofs = {}
    for key in (cell, "verify-" + cell, "review-" + cell):
        r = home / "jobs" / key / "receipt.json"
        assert not read(r)["exit_code"]
        proofs[key] = sha(r)
    a = read(home / ("verify-" + cell) / "result.json")
    b = read(home / ("review-" + cell) / "result.json")
    ok = a["passed"] and b["passed"] and b["agrees"] and a["comparable"] and b["comparable"]
    checks[cell] = dict(
        receipts=proofs,
        freeze=expected,
        api=a["api"],
        policy=a["policy"],
        first=a["passed"],
        second=b["passed"],
        agreement=b["agrees"],
    )
    if cell not in before["prior_calls"]:
        dense = read(folder / "dense.json")
        sites = set()
        for row in dense["calls"]:
            n, m = row["source"]
            site = (row["caller"], row["line"], n)
            assert n == m <= 150 and row["source"] == row["returned"] and site in allowed
            sites.add(site)
        assert dense["active"] and sites == allowed
        raw = read(folder / "native.json")
        rank = raw["mesh_report"]["details"]["mechanical_rank"]
        audit = raw["audit"]
        matrices = audit["matrices"]
        solver = audit["solver_selection"]
        ok = ok and rank["checked"] and rank["rank"] == 72 and rank["zero_mode_count"] == 0
        ok = ok and rank["eigenvalue_min"] > rank["tolerance"] and matrices[1]["positive_definite_estimate"]
        ok = ok and solver["matrix_contract"]["positive_definite_verified"]
        assert [x["shape"] for x in matrices] == [[150, 150], [72, 72]]
        checks[cell].update(rank=rank, matrices=matrices, solver=solver, dense=dense)
    decisions[cell] = "PASS" if ok else "FAIL"
passed = all(v == "PASS" for v in decisions.values())
report = dict(
    required=required,
    decisions=decisions,
    passed=passed,
    public_calls=len(calls),
    prior_s=spent,
    peak_bytes=peak,
    checks=checks,
    wheel=before["wheel"],
    freeze=seal,
)
(out / "gateB.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
print(decisions, passed, spent)
