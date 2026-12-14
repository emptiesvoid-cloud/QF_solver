"""Exercise the complete synthetic acceptance boundary without FEM."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


comparator = load("compare_tet4")
balance = load("compare_balance")
MODEL = json.loads(Path(__file__).with_name("tet4_uniaxial.json").read_text(encoding="utf-8"))


def analytical():
    u = comparator.U
    transverse = comparator.VOLUME * comparator.LAMBDA * u
    reactions = {(0, "UX"): -1000.0, (0, "UY"): -transverse, (0, "UZ"): -transverse,
                 (2, "UX"): 0.0, (2, "UY"): transverse, (2, "UZ"): 0.0,
                 (3, "UX"): 0.0, (3, "UY"): 0.0, (3, "UZ"): transverse}
    return {"status": "PASS", "node_count": 4, "element_count": 1, "ndof": 12,
            "displacements": [{"node": n, "dofs": {"UX": u if n == 1 else 0.0, "UY": 0.0, "UZ": 0.0}} for n in range(4)],
            "element_results": [{"element": 0, "type": "TET4", "stress": [6000.0, comparator.LAMBDA * u, comparator.LAMBDA * u, 0.0, 0.0, 0.0],
                                 "strain": [u, 0.0, 0.0, 0.0, 0.0, 0.0]}],
            "audit": {"equilibrium": {"reactions": [{"node": n, "dof": d, "value": v} for (n, d), v in reactions.items()], "free_residual_norm": 0.0}}}


def check(data):
    comparator.compare(data)
    balance.compare(MODEL, data)


def test_analytical_and_one_percent():
    data = analytical()
    check(data)
    data["displacements"][1]["dofs"]["UX"] *= 1.01
    with pytest.raises(ValueError):
        check(data)


def test_individual_reaction_error_even_if_resultant_and_moment_close():
    data = analytical()
    reactions = data["audit"]["equilibrium"]["reactions"]
    for row in reactions:
        if (row["node"], row["dof"]) == (0, "UY"):
            row["value"] += 1
        if (row["node"], row["dof"]) == (2, "UY"):
            row["value"] -= 1
    with pytest.raises(ValueError, match="equilibrium limit"):
        check(data)


@pytest.mark.parametrize("case", ["missing_supports", "short_strain", "shear_strain", "support_motion", "duplicate_node"])
def test_rejects_counterexamples_with_complete_reactions(case):
    data = analytical()
    if case == "missing_supports":
        data["displacements"] = [data["displacements"][1]]
    elif case == "short_strain":
        data["element_results"][0]["strain"] = [comparator.U]
    elif case == "shear_strain":
        data["element_results"][0]["strain"][3] = 0.1
    elif case == "support_motion":
        data["displacements"][0]["dofs"] = dict(UX=123, UY=45, UZ=67)
    else:
        bad = copy.deepcopy(data["displacements"][1])
        bad["dofs"]["UX"] = -1
        data["displacements"].insert(1, bad)
    balance.compare(MODEL, data)
    with pytest.raises(ValueError):
        check(data)


@pytest.mark.parametrize("mutation", ["dof", "nonfinite", "element_id", "element_count", "stress_length", "incompatible"])
def test_rejects_invalid_structure_and_fields(mutation):
    data = analytical()
    if mutation == "dof":
        data["displacements"][0]["dofs"]["RX"] = 0.0
    elif mutation == "nonfinite":
        data["displacements"][0]["dofs"]["UX"] = float("nan")
    elif mutation == "element_id":
        data["element_results"][0]["element"] = 1
    elif mutation == "element_count":
        data["element_results"].append(copy.deepcopy(data["element_results"][0]))
    elif mutation == "stress_length":
        data["element_results"][0]["stress"].append(0.0)
    else:
        data["element_results"][0]["strain"][0] += 2e-16
    with pytest.raises(ValueError):
        check(data)
