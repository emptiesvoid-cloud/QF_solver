"""Software-only checks of the static balance comparator."""

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("l01_balance", Path(__file__).with_name("compare_balance.py"))
assert spec is not None and spec.loader is not None
balance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(balance)


def test_balance_rejects_missing_or_perturbed_reaction():
    model = json.loads(Path(__file__).with_name("tet10_vertex.json").read_text(encoding="utf-8"))
    entries = [{"node": row["node"], "dof": dof, "value": -1000.0 if (row["node"], dof) == (0, "UX") else 0.0}
               for row in model["fixed_dofs"] for dof in row["dofs"]]
    result = {"audit": {"equilibrium": {"reactions": entries, "free_residual_norm": 0.0}}}
    balance.compare(model, result)
    entries[0]["value"] += 1.0
    with pytest.raises(ValueError, match="equilibrium limit"):
        balance.compare(model, result)
    entries.pop()
    with pytest.raises(ValueError, match="Missing reaction"):
        balance.compare(model, result)
