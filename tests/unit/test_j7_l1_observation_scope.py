"""The observation lookup must neither run a solve nor extend the model scope."""

from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import pytest

import qf_solver
from solveur.cli.main import main
from solveur.compatibility.mitc3_public_scope import model_sha256


MODEL = Path(__file__).resolve().parents[2] / "qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json"
RAW = "827bd5cdad860fd9d52097f170b871be7a95a7c4d0e5d7f420769b8efb8a150a"
LOADED = "852a2b35f6909fd87f7500438a579114a84f35305859f298174c3ff39f70757e"


def _query(path, capsys, exit_code):
    report = qf_solver.qualification_scope(path)
    assert main(["qualification-scope", "--input", str(path)]) == exit_code
    assert json.loads(capsys.readouterr().out) == report
    assert report["verdict"] == "NOT_QUALIFIED_BY_SCOPE"
    assert report["qualified_scope"] is None
    return report


def test_only_signed_archived_weighted_uz_is_qualified(capsys):
    assert sha256(MODEL.read_bytes()).hexdigest() == RAW
    model = qf_solver.load_model(MODEL)
    assert model_sha256(model) == LOADED
    assert qf_solver.preflight_model(model).qualified_scope is None
    report = _query(MODEL, capsys, 0)
    assert report["route_status"] == "EXPERIMENTAL_ROUTE"
    record = report["observable_qualification"]
    assert record["scope_id"] == "J7-HEX8-L1-030-D-16x2x2"
    assert record["scope"] == "SIGNED_OBSERVATIONS_ONLY"
    assert record["evidence_kind"] == "ARCHIVED_NATIVE"
    assert record["verdict"] == "QUALIFIED_BOUNDED"
    assert (record["input_json_sha256"], record["loaded_model_sha256"]) == (RAW, LOADED)
    assert (record["analysis"], record["method"], record["backend"]) == (
        "linear_static",
        "direct",
        "scipy",
    )
    (obs,) = record["observations"]
    assert (obs["component"], obs["frame"], obs["unit"], obs["signed"]) == ("UZ", "global", "m", True)
    nodes = [load["node"] for load in json.loads(MODEL.read_bytes())["loads"]]
    assert nodes == obs["nodes_zero_based"] == list(range(16, 153, 17))
    assert 9 * Fraction(obs["weight_per_node"]) == 1
    assert float(Fraction(obs["exact_m"])) == obs["archived_value"] == -493.33639546238555
    assert obs["relative_error_upper"] < obs["relative_error_limit"] == 0.02
    obs["nodes_zero_based"].clear()
    again = qf_solver.qualification_scope(MODEL)["observable_qualification"]
    assert again["observations"][0]["nodes_zero_based"] == nodes


@pytest.mark.parametrize(
    "change", ["format", "node", "support", "load", "nu", "backend", "profile", "order", "eas", "hex8"]
)
def test_other_inputs_have_no_l1_observation(change, capsys, tmp_path):
    data = json.loads(MODEL.read_bytes())
    if change == "node":
        data["nodes"][1][2] += 1e-7
    elif change == "support":
        data["fixed_dofs"][1]["dofs"].pop()
    elif change == "load":
        data["loads"][1]["value"] *= 0.99
    elif change == "nu":
        data["materials"]["solid"]["nu"] = 0.49
    elif change == "backend":
        data["analysis"]["parameters"]["backend"] = "auto"
    elif change == "profile":
        data["verification_profile"] = "quick"
    elif change == "order":
        data["elements"][0], data["elements"][1] = data["elements"][1], data["elements"][0]
    elif change in ("eas", "hex8"):
        for cell in data["elements"]:
            cell["type"] = "HEX8_EAS_EXPERIMENTAL" if change == "eas" else "HEX8"
    path = tmp_path / "variant.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert (model_sha256(qf_solver.load_model(path)) == LOADED) == (change == "format")
    result = _query(path, capsys, 1)
    assert "observable_qualification" not in result
    if change not in ("format", "hex8", "eas"):
        assert result["route_status"] == "UNSUPPORTED_ROUTE"
