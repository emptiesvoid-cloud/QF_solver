"""Reject drift in the selected original examples and historical resources."""

import json
from pathlib import Path
import shutil

import pytest

from scripts.validate_032_resources import EXAMPLES, IMAGE, resolve_distribution_resources

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[2]


def test_candidate_inventory_rejects_resource_drift(tmp_path: Path) -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
    history = json.loads((ROOT / "scripts/distribution_031_inventory.json").read_bytes())["sha256"]
    for name in (*history, *EXAMPLES, "scripts/distribution_030_inventory.json",
                 "scripts/distribution_031_inventory.json", "MANIFEST.in", ".gitattributes"):
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    assert len(resolve_distribution_resources(tmp_path, config)[0]) == 104
    extra = tmp_path / "examples/extra.json"
    extra.write_bytes(b"{}")
    with pytest.raises(ValueError, match="Unreviewed or missing"):
        resolve_distribution_resources(tmp_path, config)
    extra.unlink()
    for name in (*EXAMPLES, "examples/tet4_static.json"):
        path = tmp_path / name
        raw = path.read_bytes()
        path.unlink()
        with pytest.raises(ValueError, match="Unreviewed or missing"):
            resolve_distribution_resources(tmp_path, config)
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError, match="changed 0.3.2 resource"):
            resolve_distribution_resources(tmp_path, config)
        path.write_bytes(raw)
    (tmp_path / IMAGE).write_bytes(b"excluded")
    config["data-files"][IMAGE.rsplit("/", 1)[0]].append(IMAGE)
    with pytest.raises(ValueError, match="Changed resource patterns"):
        resolve_distribution_resources(tmp_path, config)
