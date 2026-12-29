"""Non-FEM checks of the candidate resource admission contract."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

from scripts import validate_release_resources as resources

ROOT = Path(__file__).resolve().parents[2]


def test_resource_inventory_rejects_mutations(monkeypatch: pytest.MonkeyPatch) -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    setuptools = config["tool"]["setuptools"]
    version = config["project"]["version"]
    read = resources._read_json
    inventory = read(ROOT, ".github/release-data/distribution-resources.json")
    current = resources.resolve_distribution_resources(ROOT, setuptools, version)
    if version == "0.3.2":
        from scripts.validate_032_resources import resolve_distribution_resources as previous

        assert current == previous(ROOT, setuptools)
        assert tuple(map(len, (current[0], current[2], current[3]))) == (104, 17, 3)
        assert current[3][-1] == "scripts/generate_hct3_quadrature.py"

    def replace_inventory(value: dict) -> None:
        def read_modified(source: Path, name: str, digest: str | None = None) -> dict:
            if name == ".github/release-data/distribution-resources.json":
                return value
            return read(source, name, digest)

        monkeypatch.setattr(resources, "_read_json", read_modified)

    if version == "0.3.2":
        # The generic delta must bind both ends of each replacement.
        for path in ("src/solveur/experimental/shells/hct3/data/q12.npz",
                     "src/qf_solver/docs/experimental_shells.md", "scripts/check_installed_distribution.py",
                     "scripts/generate_hct3_quadrature.py"):
            for key in ("before", "after"):
                changed = deepcopy(inventory)
                changed["releases"][version]["hash_changes"][path][key] = "0" * 64
                replace_inventory(changed)
                with pytest.raises(ValueError):
                    resources.resolve_distribution_resources(ROOT, setuptools, version)
        changed = deepcopy(inventory)
        changed["releases"][version]["sdist_only"].remove("scripts/generate_hct3_quadrature.py")
        replace_inventory(changed)
        with pytest.raises(ValueError):
            resources.resolve_distribution_resources(ROOT, setuptools, version)

    for mutation in ("schema", "missing", "base", "pattern", "addition", "hash", "previous", "traversal", "sdist"):
        changed = deepcopy(inventory)
        release = changed["releases"][version]
        group = release["data_files"].setdefault(
            "examples", {"patterns": [], "added": [], "removed": []}
        )
        if mutation == "schema":
            changed["schema"] = "unknown"
        elif mutation == "missing":
            del changed["releases"][version]
        elif mutation == "base":
            release["base"] = "unknown"
        elif mutation == "pattern":
            group["patterns"] = ["examples/*"]
        elif mutation == "addition":
            group["added"].append("examples/unreviewed.json")
        elif mutation == "hash":
            release["hash_changes"]["examples/unreviewed.json"] = {"before": None, "after": "invalid"}
        elif mutation == "previous":
            release["hash_changes"][next(iter(current[0]))] = {"before": "0" * 64, "after": None}
        elif mutation == "traversal":
            group["added"].append("../private")
        else:
            release["sdist_only"].append("../private")
        replace_inventory(changed)
        with pytest.raises(ValueError):
            resources.resolve_distribution_resources(ROOT, setuptools, version)
