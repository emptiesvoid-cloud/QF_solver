"""Exercise the two archived observations through the public entry points."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

import qf_solver
from solveur.cli.main import main
from solveur.compatibility.mitc3_public_scope import model_sha256


MODEL = (
    Path(__file__).resolve().parents[2]
    / "qualification/studies/mitc4_static_030_scordelis_lo_40x40/model.json"
)
INPUT_SHA = "effc99b2357b40b97fab58770d2c3d9ce9357471b17c7153e4d69b4b80dbe85e"
LOADED_SHA = "760cd5acd7945da23d111439d77336c04b6fad7c71dcd1064192cf65c3c4facc"


def _check(path, capsys, *, qualifies):
    api = qf_solver.qualification_scope(path)
    assert main(["qualification-scope", "--input", str(path)]) == (0 if qualifies else 1)
    assert json.loads(capsys.readouterr().out) == api
    assert api["qualified_scope"] is None
    assert api["verdict"] == "NOT_QUALIFIED_BY_SCOPE"
    return api


def test_exact_json_qualifies_only_the_two_signed_observations(capsys):
    assert sha256(MODEL.read_bytes()).hexdigest() == INPUT_SHA
    model = qf_solver.load_model(MODEL)
    assert model_sha256(model) == LOADED_SHA
    assert qf_solver.preflight_model(model).qualified_scope is None
    api = _check(MODEL, capsys, qualifies=True)
    assert api["route_status"] == "EXPERIMENTAL_ROUTE"
    observation_scope = api["observable_qualification"]
    assert observation_scope["verdict"] == "QUALIFIED_BOUNDED"
    assert observation_scope["scope"] == "SIGNED_OBSERVATIONS_ONLY"
    assert observation_scope["evidence_kind"] == "ARCHIVED_NATIVE"
    assert observation_scope["input_json_sha256"] == INPUT_SHA
    assert observation_scope["loaded_model_sha256"] == LOADED_SHA
    assert "all rotations, reactions, stresses and N/M/Q" in observation_scope["exclusions"]
    assert "convergence and any other grid or JSON" in observation_scope["exclusions"]
    assert (
        observation_scope["analysis"],
        observation_scope["method"],
        observation_scope["backend"],
    ) == (
        "linear_static",
        "direct",
        "scipy",
    )
    observations = observation_scope["observations"]
    assert [(row["point"], row["node_zero_based"]) for row in observations] == [
        ("A-", 820),
        ("A+", 860),
    ]
    for row, expected in zip(observations, [-302.60873556480374, -302.6087355722687], strict=True):
        assert (row["component"], row["frame"], row["unit"], row["signed"]) == (
            "UZ",
            "global",
            "mm",
            True,
        )
        assert row["archived_value"] == expected
        distance = max(0.0, -302.04 - expected, expected + 302.0) / 302.02
        assert row["relative_distance"] == pytest.approx(distance, abs=1e-16)
        assert distance <= 0.01
    observations[0]["node_zero_based"] = 821
    assert (
        qf_solver.qualification_scope(MODEL)["observable_qualification"]["observations"][0][
            "node_zero_based"
        ]
        == 820
    )


@pytest.mark.parametrize(
    "variant", ["format", "node", "thickness", "modulus", "load", "support", "backend", "profile"]
)
def test_valid_variants_remain_outside_the_observation_scope(variant, tmp_path, capsys):
    original = json.loads(MODEL.read_bytes())
    data = deepcopy(original)
    if variant == "node":
        data["nodes"][1][0] += 1e-5
    elif variant == "thickness":
        data["materials"]["shell"]["t"] = 0.251
    elif variant == "modulus":
        data["materials"]["shell"]["E"] *= 1.01
    elif variant == "load":
        data["distributed_loads"][0]["value"][2] = -89.0
    elif variant == "support":
        data["fixed_dofs"][0]["dofs"].append("RZ")
    elif variant == "backend":
        data["analysis"]["parameters"] = {"backend": "scipy"}
    elif variant == "profile":
        data["verification_profile"] = "quick"
    path = tmp_path / "variant.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert (model_sha256(qf_solver.load_model(path)) == LOADED_SHA) == (variant == "format")
    assert "observable_qualification" not in _check(path, capsys, qualifies=False)
