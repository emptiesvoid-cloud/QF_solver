"""Resolve the 0.3.2 candidate's resources against the pinned 0.3.1 payload.

Independently pin the two examples and the reviewed Q12 resource delta.
This inventory check grants no publication or scientific approval.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath

from scripts.validate_030_distribution import _source_file, require
from scripts.validate_031_resources import HISTORY, IMAGE, INVENTORY, LOCATION

EXAMPLES = {
    "examples/newmark_history_contract.json": "9d4cf7aa2bc3e464ec1078f1466be0e5b3fea84db6b6e6b977a79205bf6a53e4",
    "examples/wedge6_032.json": "58f3afb93a373e1ef1a7eee4e521dae67bc722c538a5b93d5da00c2b820555fd",
}
GENERATOR = "scripts/generate_hct3_quadrature.py"
Q12_RESOURCES = {
    "scripts/check_installed_distribution.py":
        "49c8cb01271cbfcb4508d3dc459db697b0a864a6b4efe478d4ed9df1211f0807",
    GENERATOR:
        "25ff47c5cc24be1e29e88f777b98598d99706811cc6bec97458931692736137c",
    "src/qf_solver/docs/experimental_shells.md":
        "5474f0b8245f8f480ab247e97505740acf0ec73430621851ac37c52b4eb909e9",
    "src/solveur/experimental/shells/hct3/data/q12.npz":
        "7bce5ac7bb3b0c0d2b4ff77059070c9714d6234419ce6b901f19ae31ba246c4e",
}


def _inventory(source: Path, version: str, expected: str) -> dict:
    raw = _source_file(source, f"scripts/distribution_{version}_inventory.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, f"Changed {version} inventory")
    return json.loads(raw)


def resolve_distribution_resources(source: Path, setuptools: dict) -> tuple[dict, dict, dict, tuple[str, ...]]:
    layout = _inventory(source, "030", HISTORY)
    baseline = _inventory(source, "031", INVENTORY)
    require(baseline["excluded"] == IMAGE, "Unexpected historical exclusion")
    entry = layout["data_files"][LOCATION]
    entry["patterns"].remove(LOCATION + "/*.png")
    entry["files"].remove(IMAGE)
    examples = layout["data_files"]["examples"]["files"]
    examples.extend(EXAMPLES)
    examples.sort()
    for path, rule in (
        ("MANIFEST.in", "exclude " + IMAGE),
        (".gitattributes", "/" + IMAGE + " export-ignore"),
    ):
        require(rule in _source_file(source, path).read_text(encoding="utf-8").splitlines(), "Missing image exclusion")

    def members(key: str, location: str, base: Path) -> list[str]:
        expected = layout[key.replace("-", "_")][location]
        patterns = setuptools[key][location]
        require(patterns == expected["patterns"], f"Changed resource patterns for {location}")
        found = []
        for pattern in patterns:
            paths = [p for p in base.glob(pattern) if p.is_file()]
            require(bool(paths), f"Empty resource pattern {pattern}")
            found.extend(p.relative_to(base).as_posix() for p in paths)
        require(sorted(found) == expected["files"] and len(found) == len(set(found)),
                f"Unreviewed or missing resource for {location}")
        return found

    for key in ("data-files", "package-data"):
        require(set(setuptools[key]) == set(layout[key.replace("-", "_")]), "Changed resource families")
    data, wheel, package = {}, {}, {}
    for location in setuptools["data-files"]:
        for name in members("data-files", location, source):
            dest = f"qf_solver-0.3.2.data/data/{location}/{PurePosixPath(name).name}"
            require(dest not in wheel and name not in data, "Duplicate data destination")
            data[name] = wheel[dest] = _source_file(source, name)
    for name in setuptools["package-data"]:
        directory = name.replace(".", "/")
        for path in members("package-data", name, source / "src" / directory):
            member = directory + "/" + path
            require(member not in package, "Duplicate package file")
            package[member] = _source_file(source, "src/" + member)
    only = (*layout["sdist_only"], GENERATOR)
    files = [*data.values(), *package.values(), *(_source_file(source, n) for n in only)]
    digests = {v.relative_to(source).as_posix(): hashlib.sha256(v.read_bytes()).hexdigest() for v in files}
    expected = {**baseline["sha256"], **EXAMPLES, **Q12_RESOURCES}
    require(len(files) == len(digests) == 124 and digests == expected,
            "Unlisted, missing or changed 0.3.2 resource")
    return data, wheel, package, only
