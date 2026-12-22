"""Synthetic checks for figure exclusions, independent of the V&V corpus."""

import pytest

from scripts import docs_content_closure


def test_public_figure_selection_excludes_mismatched_captions():
    payload = {"published_assets": [
        {"target": "beam2_transverse_dynamic_code_aster.png", "caption": "wrong"},
        {"target": "tet4_dynamic_code_aster.png", "caption": "wrong"},
        {"target": "mitc3_dynamic_code_aster.png", "caption": "original"},
    ]}
    rows = docs_content_closure._public_figure_rows(payload)
    assert [row["target"] for row in rows] == ["mitc3_dynamic_code_aster.png"]
    assert rows[0]["caption"] == "Comparaison dynamique MITC3+ multicouche avec Code_Aster."
    assert payload["published_assets"][2]["caption"] == "original"


@pytest.mark.parametrize("name", ["beam2_transverse_dynamic_code_aster.png", "tet4_dynamic_code_aster.png"])
def test_generator_refuses_stale_mismatched_figures_before_publication(tmp_path, monkeypatch, name):
    monkeypatch.setattr(docs_content_closure, "load_and_validate_coverage", lambda _: {"published_assets": []})
    assets = tmp_path / "assets/content_closure"
    assets.mkdir(parents=True)
    (assets / name).write_bytes(b"stale fixture")
    with pytest.raises(RuntimeError, match="Stale mismatched figure"):
        docs_content_closure.publish_technical_content_closure(tmp_path, tmp_path / "generated", tmp_path / "assets")
