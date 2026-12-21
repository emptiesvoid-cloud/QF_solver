"""Source exports describe only reviewed, unavailable figures; no FEM runs."""

from pathlib import Path
import runpy
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
HOOK = runpy.run_path(str(ROOT / ".github/pages/export_media.py"))


def _page(root, row):
    source = root / "docs" / row["page"]
    source.parent.mkdir(parents=True, exist_ok=True)
    config_path = root / ".github/pages/mkdocs.yml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.touch(exist_ok=True)
    return source, SimpleNamespace(file=SimpleNamespace(abs_src_path=str(source), src_uri=row["page"])), SimpleNamespace(config_file_path=str(config_path))


def test_reduced_export_uses_only_the_ten_reviewed_missing_figure_fallbacks(tmp_path):
    rows = HOOK["_FALLBACKS"]
    assert len(rows) == 10
    for row in rows:
        source, page, config = _page(tmp_path, row)
        assert not (source.parent / row["target"]).is_file()
        unrelated = "![Unreviewed missing](missing.png)"
        result = HOOK["on_page_markdown"](row["markdown"] + "\n" + unrelated, page=page, config=config, files=None)
        assert row["fallback"] in result and row["markdown"] not in result
        assert unrelated in result


def test_checkout_or_present_figure_preserves_the_original_markdown(tmp_path):
    row = HOOK["_FALLBACKS"][0]
    source, page, config = _page(tmp_path, row)
    image = source.parent / row["target"]
    image.parent.mkdir(parents=True, exist_ok=True)
    image.touch()
    render = HOOK["on_page_markdown"]
    assert render(row["markdown"], page=page, config=config, files=None) == row["markdown"]
    image.unlink()
    (tmp_path / ".git").mkdir()
    assert render(row["markdown"], page=page, config=config, files=None) == row["markdown"]
