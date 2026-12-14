"""Software-only check of the MITC4 displacement and balance comparator."""

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("l01_mitc4", Path(__file__).with_name("compare_mitc4.py"))
assert spec is not None and spec.loader is not None
mitc4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mitc4)


def test_membrane_comparator_rejects_reaction_moment_error():
    model = json.loads(Path(__file__).with_name("mitc4_membrane.json").read_text(encoding="utf-8"))
    entries = [{"node": row["node"], "dof": dof,
                "value": -1.0 if (row["node"], dof) in {(0, "UX"), (3, "UX")} else 0.0}
               for row in model["fixed_dofs"] for dof in row["dofs"]]
    result = {"status": "PASS", "displacements": [
        {"node": 1, "dofs": {"UX": 0.02}},
        {"node": 2, "dofs": {"UX": 0.02, "UY": -0.005}},
        {"node": 3, "dofs": {"UY": -0.005}}],
        "audit": {"equilibrium": {"reactions": entries, "free_residual_norm": 0.0}}}
    mitc4.compare(model, result)
    couple = next(entry for entry in entries if entry["dof"] == "RZ")
    couple["value"] = 0.1
    with pytest.raises(ValueError, match="balance limit"):
        mitc4.compare(model, result)
