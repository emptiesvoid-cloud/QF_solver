"""Separate interpreter. Re-evaluate the columns by scalar virtual powers."""

import json
from pathlib import Path
import sys
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:3])
sys.path.insert(0, str(home / "B4a"))
import independent

independent.STUDY = home / "elementary-fixture"
w = json.loads((home / "historical/witnesses.json").read_bytes())["records"]
operators = json.loads((independent.STUDY / "operators.json").read_bytes())
errors = {key: independent.element(key, record, operators[key]) for key, record in w.items()}
ok = all(max(v.values()) <= 1e-10 and v["point_m"] <= 1e-14 for v in errors.values())
assert "solveur" not in sys.modules and all(t["num_threads"] == 1 for t in threadpool_info())
result = dict(
    errors=errors, passed=ok and len(w) == 14 and all(op["passed"] for op in operators.values()), solver_imported=False
)
(out / "gateA.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(max(max(v.values()) for v in errors.values()), result["passed"])
assert result["passed"]
