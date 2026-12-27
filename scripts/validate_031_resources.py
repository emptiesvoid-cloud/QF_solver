"""Validate the finite 0.3.1 resource delta relative to the unchanged R3 inventory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath

from scripts.validate_030_distribution import _source_file, require

HISTORY = "f876d40a9f3d916f5233bf31f538b6c9f8e3eabf3816e97372cf20780f609b52"
RESOURCES = "85b067c693fa764e7d9af58d5a61dd4a7d42c7084c68860b8375ed0f5e21f1f4"
INVENTORY = "38f75ea91d6632c7fa105437fffc953debaf10cbeae44cbda87936772cd4cda7"
LOCATION = "examples/hex20_regular_l2/data"
IMAGE = LOCATION + "/regular-comparison.png"
STEM = "qf_solver-0.3.1"


def resolve_distribution_resources(source: Path, setuptools: dict) -> tuple[dict, dict, dict, tuple[str, ...]]:
    approved = _source_file(source, "scripts/distribution_031_inventory.json").read_bytes()
    require(hashlib.sha256(approved).hexdigest() == INVENTORY, "Changed 0.3.1 inventory")
    inventory = json.loads(approved)
    require(inventory["schema"] == "qf-031-reviewed-distribution-inventory/1"
            and inventory["reference_commit"] == "e0eefe8848c31068ebabd786d52e8b5bfb492656"
            and inventory["excluded"] == IMAGE, "Wrong release inventory")
    raw = _source_file(source, "scripts/distribution_030_inventory.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == HISTORY, "Historical inventory changed")
    old = json.loads(raw)
    entry = old["data_files"][LOCATION]
    require(sum(len(k["files"]) for k in old["data_files"].values()) == 103
            and entry["patterns"] == [LOCATION + "/*." + ext for ext in ("json", "csv", "png")]
            and entry["files"].count(IMAGE) == 1, "Unexpected R3 baseline")
    entry["patterns"].remove(LOCATION + "/*.png")
    entry["files"].remove(IMAGE)
    manifest = _source_file(source, "MANIFEST.in").read_text(encoding="utf-8").splitlines()
    attributes = _source_file(source, ".gitattributes").read_text(encoding="utf-8").splitlines()
    require("exclude " + IMAGE in manifest and "/" + IMAGE + " export-ignore" in attributes,
            "The excluded plot must stay outside both source archives")
    require(set(setuptools["data-files"]) == set(old["data_files"])
            and set(setuptools["package-data"]) == set(old["package_data"]), "Unreviewed resource family")

    def members(base: Path, patterns: list[str], expected: dict) -> list[str]:
        require(patterns == expected["patterns"], "Unreviewed resource pattern")
        result = []
        for pattern in patterns:
            paths = [p for p in base.glob(pattern) if p.is_file()]
            require(bool(paths), "Unmatched resource pattern")
            for path in paths:
                _source_file(source, path.relative_to(source).as_posix())
                result.append(path.relative_to(base).as_posix())
        require(sorted(result) == expected["files"] and len(result) == len(set(result)),
                "Unreviewed or missing resource")
        return result

    data, wheel, package = {}, {}, {}
    for location, patterns in setuptools["data-files"].items():
        for path in members(source, patterns, old["data_files"][location]):
            dest = f"{STEM}.data/data/{location}/{PurePosixPath(path).name}"
            require(dest not in wheel and path not in data, "Duplicate data destination")
            data[path] = wheel[dest] = _source_file(source, path)
    for name, patterns in setuptools["package-data"].items():
        directory = name.replace(".", "/")
        for path in members(source / "src" / directory, patterns, old["package_data"][name]):
            member = directory + "/" + path
            require(member not in package, "Duplicate package file")
            package[member] = _source_file(source, "src/" + member)
    only = tuple(old["sdist_only"])
    require(only == ("scripts/check_distribution_cell.py", "scripts/check_installed_distribution.py"),
            "Unexpected sdist-only scripts")
    files = [*data.values(), *package.values(), *(_source_file(source, n) for n in only)]
    digests = {v.relative_to(source).as_posix(): hashlib.sha256(v.read_bytes()).hexdigest() for v in files}
    require(all(digests.get(k) == v for k, v in old["pinned_sha256"].items()), "Changed frozen resource")
    require(inventory["sha256"] == digests, "Unlisted, missing or changed 0.3.1 file")
    encoded = json.dumps(digests, sort_keys=True, separators=(",", ":")).encode()
    require(len(digests) == 121 and hashlib.sha256(encoded).hexdigest() == RESOURCES, "Unexpected resource bytes")
    return data, wheel, package, only
