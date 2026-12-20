"""Exercise the distribution checker's witnesses without entering real assembly."""

from pathlib import Path
import runpy

import pytest

from solveur.experimental.shells import assembly, campaign_authority, solver

ROOT = Path(__file__).resolve().parents[2]


def test_scenario_b_distribution_witnesses(tmp_path, monkeypatch):
    check = runpy.run_path(str(ROOT / "scripts/check_installed_distribution.py"))
    examples = ROOT / "examples"
    original = campaign_authority.APPROVED_REGISTRIES
    for module, name in ((assembly, "assemble"), (solver, "binary_engine"), (solver, "decimal_engine")):
        monkeypatch.setattr(module, name, check["forbidden"])
    inspection = check["check_shells"](examples, tmp_path)
    assert inspection["QF-HCT3"]["inspection"] == "HCT_DOMAIN_NOT_ADMITTED"
    assert check["check_hct_engine_boundary"](examples)["solve"] == "NOT_RUN"
    refusals = check["check_campaign_engine_boundaries"](examples, tmp_path)
    for variant in ("N", "D"):
        assert inspection["QF-MITC4D-" + variant]["thin_guard"] == "THIN_ROUTE_NOT_ADMITTED"
        assert refusals[variant]["refusals"] == dict.fromkeys(("public", "native"), "MITC4D_PUBLIC_EXCLUDED")
    assert campaign_authority.APPROVED_REGISTRIES is original
    assert assembly.assemble is solver.binary_engine is solver.decimal_engine is check["forbidden"]


def test_scenario_b_checker_detects_false_success(tmp_path, monkeypatch):
    check = runpy.run_path(str(ROOT / "scripts/check_installed_distribution.py"))
    original = campaign_authority.APPROVED_REGISTRIES
    monkeypatch.setattr(check["qf"], "solve_experimental_model", lambda *args, **kwargs: object())
    with pytest.raises(AssertionError, match="Excluded N entered public execution"):
        check["check_campaign_engine_boundaries"](ROOT / "examples", tmp_path)
    assert campaign_authority.APPROVED_REGISTRIES is original
