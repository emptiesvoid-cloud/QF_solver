"""Read historical sidecars and compare their exact recorded scalar metrics."""

from hashlib import sha256
import json
import os
from pathlib import Path
import sys

root = Path(sys.argv[1])
output = Path(sys.argv[2])
history_root = Path(os.environ["QF_VV3D_HISTORY_ROOT"])
base = history_root / "wp12-vv3d-family-remainder"
selected = {"TET10-2", "TET10-3", "HEX8-3", "HEX20-2", "HEX20-3"}
found = {}
keys = {
    "e_u": ("displacement_l2_m_5_2", "relative_error"),
    "e_E": ("energy_error_norm_sqrt_j", "relative_error"),
    "e_s": ("scalar_energy_relative_error", "value"),
    "e_sigma": ("stress_l2_pa", "relative_error"),
}
for path in base.rglob("run.json"):
    data = json.loads(path.read_bytes())
    name = data.get("case_id", "").removeprefix("VV3D-").replace("-L", "-")
    if name not in selected:
        continue
    if data["source_fingerprint"] != "fdc76b49a21b9562dda517cecef7bf17c0a7a327f6fc1f1c6cfc7e9433c347bb":
        raise ValueError("historical family source identity")
    found[name] = (data["scientific_observables"], sha256(path.read_bytes()).hexdigest(), "family-scope run.json")
p = history_root / "wp12-vv3d-tet4-l3-optimized-diagnostic/VV3D-TET4-L3/diag-fd5eae09ff44-attempt-1/observables.json"
h = sha256(p.read_bytes()).hexdigest()
if h != "e897f561d9a70755adb67b435f8c45aa181dea8aaffdfa7600d86f4ebc5e646e":
    raise ValueError("historical TET4 sidecar digest mismatch")
found["TET4-3"] = (json.loads(p.read_bytes())["observables"], h, "optimized diagnostic sidecar")
if set(found) != selected | {"TET4-3"}:
    raise ValueError("historical sidecars incomplete")
result = {}
for name, (historical, source_hash, provenance) in sorted(found.items()):
    a3 = json.loads((root / name / "metrics.json").read_bytes())["order_12"]
    new = {
        "e_u": a3["displacement_relative_l2"],
        "e_E": a3["energy_error_relative"],
        "e_s": a3["scalar_energy_relative_error"],
        "e_sigma": a3["stress_error_relative"],
    }
    old = {key: historical[field][subkey] for key, (field, subkey) in keys.items()}
    result[name] = {
        "historical": old,
        "A3": new,
        "difference_A3_minus_historical": {k: new[k] - old[k] for k in keys},
        "historical_source_sha256": source_hash,
        "source_kind": provenance,
    }
output.write_text(json.dumps(result, indent=2) + "\n")
