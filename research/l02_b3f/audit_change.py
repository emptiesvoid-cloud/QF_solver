"""Prove the scope of the affine-input correction. Only consumes stored tables."""

import csv
import hashlib
import json
from pathlib import Path

src = Path(__file__).parent
before = Path("incidents/prior")
after = Path("out")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


fix = json.loads((src / "ERRATUM.json").read_bytes())
expected = set(fix["expected"])
result = {}
for file, old in fix["first_predictions"].items():
    assert digest(before / file) == old, file
    new = digest(after / file)
    info = {"before": old, "after": new, "identical": old == new}
    if old != new:
        with (before / file).open() as a, (after / file).open() as b:
            oldr = list(csv.DictReader(a))
            newr = list(csv.DictReader(b))
            assert len(oldr) == len(newr)
            changed = [x for x, y in zip(oldr, newr) if x != y]
            if "id" in oldr[0]:
                ids = {r["id"] for r in changed}
                assert ids <= expected, (file, ids)
                info.update(changed=len(changed), ids=sorted(ids))
            else:
                assert file in ("INDEPENDENT_CHECKS.csv", "POINT_CHECKS.csv", "WORK_CHECKS.csv")
                info["recomputed_maxima"] = True
    result[file] = info
assert set(result["POLYNOMIAL_REPRODUCTION.csv"]["ids"]) == expected
for name in [
    "PREDICTIONS",
    "VALIDATION",
    "LOCAL_PREDICTIONS",
    "HISTORICAL_SHARES",
    "TAYLOR_FIELDS",
    "TAYLOR_REMAINDERS",
    "CHANGE_H",
    "EQUILIBRIUM_CONTEXT",
    "KIRCHHOFF_COMPATIBILITY",
]:
    assert result[name + ".csv"]["identical"]
(after / "CORRECTION_AUDIT.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
print("Changed fields", result["POLYNOMIAL_REPRODUCTION.csv"]["ids"], "All unrelated rows and predictions identical.")
