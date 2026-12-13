"""The archived R4 scope is tied to exact bytes and to the two-word evidence."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import qf_solver
from solveur.cli.main import main
from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.router import AnalysisRouter
from solveur.experimental.r4_two_word import R4TwoWordSolver
from solveur.verification.traceability import scope_for_model


ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "qualification/studies/hex20_r4_frozen_native_030/model.json"
INPUT_SHA = "687a8193f65123976fb2bdef3536da1e9c847938e538a3be317dba2cd2fa4cd1"
LOADED_SHA = "a1a26576a230622472d68ed3209e55d7813bd00a0f1eb5f12d65bb2284b52142"


def read_scope(path, capsys, exit_code):
    report = qf_solver.qualification_scope(path)
    assert main(["qualification-scope", "--input", str(path)]) == exit_code
    assert json.loads(capsys.readouterr().out) == report
    return report


def test_r4_exact_archive_admission_and_exclusions(tmp_path, capsys, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("An admission query entered a solve")

    monkeypatch.setattr(AnalysisRouter, "solve", forbidden)
    monkeypatch.setattr(R4TwoWordSolver, "solve", forbidden)
    data = MODEL.read_bytes()
    assert sha256(data).hexdigest() == INPUT_SHA
    model = qf_solver.load_model(MODEL)
    assert model_sha256(model) == LOADED_SHA
    assert qf_solver.preflight_model(model).qualified_scope is None
    original = json.loads(data)
    calibrated = R4TwoWordSolver(original)
    assert model_sha256(calibrated.model) == LOADED_SHA
    report = read_scope(MODEL, capsys, 0)
    scope = report.pop("observable_qualification")
    ordinary_route = {"route_status": "SUPPORTED_ROUTE", "qualified_scope": None,
                      "verdict": "NOT_QUALIFIED_BY_SCOPE"}
    assert report == ordinary_route
    assert scope["scope_id"] == "HEX20-R4-030-FROZEN-TWO-WORD"
    assert scope["verdict"] == "QUALIFIED_BOUNDED"
    assert scope["evidence_kind"] == "ARCHIVED_NATIVE"
    assert scope["decision_state"] == "PROPOSED_FOR_OWNER"
    assert scope["input_json_sha256"] == INPUT_SHA
    assert scope["loaded_model_sha256"] == LOADED_SHA
    rep = scope["representation"]
    assert rep["operator_source"] == "wheel_generated"
    assert rep["schema"] == "qf-r4-two-word-v1"
    assert rep["single_word_moment_status"] == "FAIL"
    assert scope["observations"][0]["ratio"] <= 1e-12 < rep["single_word_displacement_ratio"]
    assert len(scope["observations"][2]["criteria"]) == 13
    assert all(scope["observations"][2]["criteria"].values())
    rep["schema"] = "modified by caller"
    assert qf_solver.qualification_scope(MODEL)["observable_qualification"]["representation"]["schema"] == "qf-r4-two-word-v1"

    for label in ("bytes", "geometry", "material", "load", "support", "backend"):
        variant = deepcopy(original)
        if label == "geometry":
            variant["nodes"][1][0] += 1e-4
        elif label == "material":
            variant["materials"]["steel"]["E"] *= 1.01
        elif label == "load":
            variant["distributed_loads"][0]["value"][2] *= 1.01
        elif label == "support":
            variant["fixed_dofs"][0]["dofs"].pop()
        elif label == "backend":
            variant["analysis"] = {"type": "linear_static", "method": "direct", "parameters": {"backend": "scipy"}}
        path = tmp_path / f"{label}.json"
        path.write_text(json.dumps(variant), encoding="utf-8")
        assert (model_sha256(qf_solver.load_model(path)) == LOADED_SHA) == (label == "bytes")
        assert "observable_qualification" not in read_scope(path, capsys, 1)


def test_existing_observation_and_hex20_model_scopes(capsys):
    exact_paths = {
        "J7-HEX8-L1-030-D-16x2x2": "qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json",
        "MITC4-SCORD-SOFT-030-A-40x40": "qualification/studies/mitc4_static_030_scordelis_lo_40x40/model.json",
    }
    for key, relpath in exact_paths.items():
        report = read_scope(ROOT / relpath, capsys, 0)
        scope = report["observable_qualification"]
        assert scope["scope_id"] == key
        assert scope["verdict"] == "QUALIFIED_BOUNDED" and "representation" not in scope
        assert report["qualified_scope"] is None
    regular = ROOT / "examples/hex20_regular_l2/regular-l2.json"
    assert scope_for_model(qf_solver.load_model(regular)) == "hex20-regular-l2"
    assert read_scope(regular, capsys, 1) == {
        "route_status": "SUPPORTED_ROUTE", "qualified_scope": None, "verdict": "NOT_QUALIFIED_BY_SCOPE",
    }
    lot = ROOT / "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs/plate20mm_40x32/model.json"
    assert read_scope(lot, capsys, 0) == {
        "route_status": "SUPPORTED_ROUTE", "qualified_scope": "MITC4-STATIC-SINUS-030-T20-LOT07-40x32",
        "verdict": "QUALIFIED_BOUNDED",
    }
