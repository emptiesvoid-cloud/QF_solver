"""Frozen historical input checks only; no mechanical execution."""
import hashlib
from pathlib import Path

import qf_solver as qf


def test_frozen_mitc4_inputs_keep_their_bytes_and_pass_software_preflight(monkeypatch):
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.router import AnalysisRouter

    def forbidden(*args, **kwargs):
        raise AssertionError("Global assembly or solve entered")

    monkeypatch.setattr(GlobalAssembler, "__init__", forbidden)
    monkeypatch.setattr(AnalysisRouter, "solve", forbidden)
    root = Path(__file__).resolve().parents[2]
    fixtures = {
        "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs/plate20mm_40x32/model.json":
            "94701babc23b3b51c15e8d034610d3daefb960f1af0467848d1c5dbe41805a46",
        "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs/plate2mm_40x32/model.json":
            "a20a5140cd2ec133d37efeb0a576c1af620ddd88a3e43ca2edb4c8c4c28db7e8",
        "qualification/studies/mitc4_static_030_scordelis_lo_40x40/model.json":
            "effc99b2357b40b97fab58770d2c3d9ce9357471b17c7153e4d69b4b80dbe85e",
        "qualification/studies/mitc4_harmonic_030_8x2/model.json":
            "656440ffd471a9ecb88ae0f68c012162d22594e4e89e9bf2f5962a334e946386",
    }
    for path, digest in fixtures.items():
        source = root / path
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
        model = qf.load_model(source)
        assert {element.type for element in model.elements} == {"MITC4"}
        assert qf.preflight_model(model).status in {"SUPPORTED_ROUTE", "EXPERIMENTAL_ROUTE"}


def test_frozen_mitc3_membrane_input_is_exact_and_preflighted(monkeypatch):
    from solveur.core.assembly.assembler import GlobalAssembler

    monkeypatch.setattr(GlobalAssembler, "__init__", lambda *a, **k: (_ for _ in ()).throw(AssertionError("assembly")))
    root = Path(__file__).resolve().parents[2]
    source = root / "examples/mitc3_membrane_frozen.json"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == "a89ccd596e6fa8d5706cddb62dfea46011b2a1e15879bd79a570fb8dab016656"
    model = qf.load_model(source)
    assert {element.type for element in model.elements} == {"MITC3"}
    assert qf.preflight_model(model).status in {"SUPPORTED_ROUTE", "EXPERIMENTAL_ROUTE"}


def test_exact_navier_modal_input_is_preserved_and_preflighted(monkeypatch):
    import hashlib
    from pathlib import Path
    import qf_solver as qf
    path=Path(__file__).resolve().parents[2]/'examples'/'mitc4_navier_modal_frozen.json'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == '8dfad2d189613679dcb83b966bd4b3f5a1295e632747e58a074f023b79f141e4'
    model=qf.load_model(path)
    assert {element.type for element in model.elements} == {'MITC4'}
    assert qf.preflight_model(model).status
