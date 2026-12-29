"""Reject drift in the selected original examples and historical resources."""

import json
import re
from pathlib import Path
import shutil

import pytest

from scripts.validate_032_resources import EXAMPLES, GENERATOR, IMAGE, Q12_RESOURCES, resolve_distribution_resources

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[2]


def test_candidate_inventory_rejects_resource_drift(tmp_path: Path) -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
    history = json.loads((ROOT / "scripts/distribution_031_inventory.json").read_bytes())["sha256"]
    for name in (*history, *EXAMPLES, GENERATOR, "scripts/distribution_030_inventory.json",
                 "scripts/distribution_031_inventory.json", "MANIFEST.in", ".gitattributes"):
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    data, _, package, only = resolve_distribution_resources(tmp_path, config)
    assert len(data) == 104 and len(package) == 17
    assert only == ("scripts/check_distribution_cell.py", "scripts/check_installed_distribution.py", GENERATOR)
    assert not set(package).intersection(only)
    for name in Q12_RESOURCES:
        path = tmp_path / name
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError, match="changed 0.3.2 resource"):
            resolve_distribution_resources(tmp_path, config)
        path.unlink()
        if name.endswith("/q12.npz"):
            reason = "Empty resource pattern data/q12.npz"
        elif name.endswith("/experimental_shells.md"):
            reason = "Unreviewed or missing resource for qf_solver"
        else:
            reason = f"Declared distribution resource missing or unsafe: {name}"
        with pytest.raises(ValueError, match=f"^{re.escape(reason)}$"):
            resolve_distribution_resources(tmp_path, config)
        path.write_bytes(raw)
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
