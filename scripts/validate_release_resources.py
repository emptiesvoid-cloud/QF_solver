"""Resolve the reviewed resource inventory for a distribution candidate."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PurePosixPath

from scripts.validate_030_distribution import _source_file, require
from scripts.validate_031_resources import HISTORY, INVENTORY, RESOURCES, IMAGE, LOCATION


def _read_json(source: Path, name: str, digest: str | None = None) -> dict:
    raw = _source_file(source, name).read_bytes()
    if digest is not None:
        require(hashlib.sha256(raw).hexdigest() == digest, f"Changed historical inventory: {name}")

    def unique(pairs: list) -> dict:
        result = dict(pairs)
        require(len(result) == len(pairs), f"Duplicate inventory key: {name}")
        return result

    value = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(value, dict), f"Invalid inventory: {name}")
    return value


def _safe_name(name: str) -> None:
    path = PurePosixPath(name)
    require(bool(name) and not path.is_absolute() and ".." not in path.parts
            and path.as_posix() == name and "\\" not in name and ":" not in name,
            f"Unsafe inventory path: {name}")


def resolve_distribution_resources(
    source: Path, setuptools: dict, version: str
) -> tuple[dict, dict, dict, tuple[str, ...]]:
    """Resolve exact reviewed files, patterns, destinations and byte hashes."""
    require(isinstance(version, str) and len(version) <= 64
            and re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version) is not None,
            "Invalid candidate version")
    if version == "0.3.0":
        from scripts.validate_030_distribution import resolve_distribution_resources as historical

        return historical(source, setuptools)
    if version == "0.3.1":
        from scripts.validate_031_resources import resolve_distribution_resources as historical

        return historical(source, setuptools)

    layout = _read_json(source, "scripts/distribution_030_inventory.json", HISTORY)
    baseline = _read_json(source, "scripts/distribution_031_inventory.json", INVENTORY)
    require(baseline["schema"] == "qf-031-reviewed-distribution-inventory/1"
            and baseline["reference_commit"] == "e0eefe8848c31068ebabd786d52e8b5bfb492656"
            and baseline["excluded"] == IMAGE, "Invalid historical baseline")
    hashes = baseline["sha256"]
    encoded = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    require(len(hashes) == 121 and hashlib.sha256(encoded).hexdigest() == RESOURCES,
            "Invalid historical resource hashes")
    entry = layout["data_files"][LOCATION]
    entry["patterns"].remove(LOCATION + "/*.png")
    entry["files"].remove(IMAGE)

    inventory = _read_json(source, ".github/release-data/distribution-resources.json")
    require(set(inventory) == {"schema", "releases"} and inventory["schema"] == "qf-candidate-resources/1"
            and isinstance(inventory["releases"], dict) and version in inventory["releases"],
            "No reviewed resource contract for candidate")
    delta = inventory["releases"][version]
    require(set(delta) == {"base", "data_files", "package_data", "hash_changes", "sdist_only"}
            and delta["base"] == "0.3.1", "Invalid candidate resource contract")
    for family in ("data_files", "package_data"):
        for location, change in delta[family].items():
            _safe_name(location.replace(".", "/") if family == "package_data" else location)
            require(set(change) == {"patterns", "added", "removed"}, "Invalid resource group change")
            group = layout[family].setdefault(location, {"patterns": [], "files": []})
            require(isinstance(change["patterns"], list) and isinstance(change["added"], list)
                    and isinstance(change["removed"], list), "Invalid resource group lists")
            for name in (*change["patterns"], *change["added"], *change["removed"]):
                _safe_name(name)
            require(set(change["removed"]) <= set(group["files"])
                    and not set(change["added"]) & set(group["files"])
                    and len(set(change["added"])) == len(change["added"])
                    and len(set(change["removed"])) == len(change["removed"]), "Invalid resource membership delta")
            group["patterns"] = change["patterns"]
            group["files"] = sorted((set(group["files"]) - set(change["removed"])) | set(change["added"]))
    expected_hashes = dict(hashes)
    for path, change in delta["hash_changes"].items():
        _safe_name(path)
        require(set(change) == {"before", "after"} and expected_hashes.get(path) == change["before"],
                f"Invalid previous resource hash: {path}")
        after = change["after"]
        if after is None:
            require(path in expected_hashes, f"Unknown removed resource: {path}")
            del expected_hashes[path]
        else:
            require(isinstance(after, str) and re.fullmatch(r"[0-9a-f]{64}", after) is not None,
                    f"Invalid resource hash: {path}")
            expected_hashes[path] = after
    require(IMAGE not in expected_hashes, "Historical excluded image cannot be distributed")
    for path, rule in (("MANIFEST.in", "exclude " + IMAGE), (".gitattributes", "/" + IMAGE + " export-ignore")):
        require(rule in _source_file(source, path).read_text(encoding="utf-8").splitlines(),
                "Missing historical image exclusion")
    for key in ("data-files", "package-data"):
        require(set(setuptools[key]) == set(layout[key.replace("-", "_")]), "Changed resource families")

    def members(key: str, location: str, base: Path) -> list[str]:
        group = layout[key.replace("-", "_")][location]
        patterns = setuptools[key][location]
        require(patterns == group["patterns"], f"Changed resource patterns for {location}")
        found = []
        for pattern in patterns:
            _safe_name(pattern)
            paths = [p for p in base.glob(pattern) if p.is_file()]
            require(bool(paths), f"Empty resource pattern {pattern}")
            for path in paths:
                _source_file(source, path.relative_to(source).as_posix())
                found.append(path.relative_to(base).as_posix())
        require(sorted(found) == group["files"] and len(found) == len(set(found)),
                f"Unreviewed or missing resource for {location}")
        return found

    data, wheel, package = {}, {}, {}
    for location in setuptools["data-files"]:
        for name in members("data-files", location, source):
            dest = f"qf_solver-{version}.data/data/{location}/{PurePosixPath(name).name}"
            require(dest not in wheel and name not in data, "Duplicate data destination")
            data[name] = wheel[dest] = _source_file(source, name)
    for name in setuptools["package-data"]:
        directory = name.replace(".", "/")
        for path in members("package-data", name, source / "src" / directory):
            member = directory + "/" + path
            require(member not in package, "Duplicate package file")
            package[member] = _source_file(source, "src/" + member)
    only = tuple(delta["sdist_only"])
    require(len(only) == len(set(only)) and not set(only) & set(data), "Duplicate sdist-only resource")
    for name in (*data, *package, *only):
        _safe_name(name)
        require(not any(part in name for part in ("tests/", "qualification/reviews/", "qualification/vnv/"))
                and not name.endswith(".h5"), f"Restricted resource: {name}")
    require(not any(name.endswith(".npz") for name in data), "NPZ data files are not approved")
    files = [*data.values(), *package.values(), *(_source_file(source, n) for n in only)]
    digests = {v.relative_to(source).as_posix(): hashlib.sha256(v.read_bytes()).hexdigest() for v in files}
    require(len(files) == len(digests) and digests == expected_hashes, "Unlisted, missing or changed resource")
    return data, wheel, package, only
