"""Verify the selected 0.3.0 PyPI staging inputs without credentials or network access."""

from __future__ import annotations

import argparse
import base64
import csv
from email.parser import BytesParser
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
from zipfile import ZipFile

if __package__:
    from scripts.check_publication_metadata import check_publication_metadata
else:
    from check_publication_metadata import check_publication_metadata

PROFILE = "PYPI_030_BOUNDED"
TAG = "v0.3.0"
VERSION = "0.3.0"
BASENAME = "qf_solver-0.3.0"
WHEEL = BASENAME + "-py3-none-any.whl"
SDIST = BASENAME + ".tar.gz"
MANIFEST = "SHA256SUMS"
FILES = (WHEEL, SDIST)
CELLS = {(os, str(python), source) for os in ("windows", "linux")
         for python in range(10, 14) for source in ("direct", "sdist")}


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, text=True)
    return result.stdout.strip()


def load_contract(path: Path) -> dict:
    def unique_keys(pairs):
        record = {}
        for key, value in pairs:
            if key in record:
                raise ValueError(f"Duplicate contract field: {key}")
            record[key] = value
        return record

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def validate_contract(root: Path, contract: dict, tagged: bool) -> tuple[str, str]:
    expected = {"profile", "package_version", "release_tag", "source_sha", "source_tree", "tag_object_sha",
                "assets", "installation_matrix_sha256", "publication_scope", "g03", "wp14", "publish"}
    if not isinstance(contract, dict) or set(contract) != expected:
        raise ValueError("Invalid 0.3.0 staging contract fields")
    if (contract["profile"], contract["package_version"], contract["release_tag"],
            contract["publication_scope"], contract["g03"], contract["wp14"], contract["publish"]) != (
            PROFILE, VERSION, TAG, "SELECTED_DISTRIBUTION", "FAIL_PRESERVED", "HOLD_NOT_PROMOTED", False
    ) or contract["publish"] is not False:
        raise ValueError("The 0.3.0 staging profile cannot authorize publication or promotion")
    head, tree = git(root, "rev-parse", "HEAD"), git(root, "rev-parse", "HEAD^{tree}")
    if (contract["source_sha"], contract["source_tree"]) != (head, tree):
        raise ValueError("The staged source commit or tree differs from the checkout")
    if git(root, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("The staged checkout differs from the exact committed source")
    if tagged:
        ref = f"refs/tags/{TAG}"
        if (git(root, "cat-file", "-t", ref) != "tag"
                or git(root, "rev-parse", ref) != contract["tag_object_sha"]
                or git(root, "rev-parse", ref + "^{commit}") != head):
            raise ValueError("The annotated tag, tag object or target differs from the contract")
    elif contract["tag_object_sha"] is not None:
        raise ValueError("An untagged rehearsal must not bind a tag object")
    return head, tree


def validate_assets(dist: Path, assets: dict) -> dict[str, bytes]:
    if not isinstance(assets, dict) or set(assets) != {*FILES, MANIFEST}:
        raise ValueError("The contract must select exactly the wheel, sdist and checksum manifest")
    paths = {p.name: p for p in dist.iterdir()}
    if set(paths) != set(assets) or any(p.is_symlink() or not p.is_file() for p in paths.values()):
        raise ValueError("The staging directory differs from the three-file selection")
    payloads = {name: path.read_bytes() for name, path in paths.items()}
    for name, raw in payloads.items():
        binding = assets[name]
        if (not isinstance(binding, dict) or set(binding) != {"bytes", "sha256"}
                or type(binding["bytes"]) is not int or binding != {"bytes": len(raw), "sha256": sha(raw)}):
            raise ValueError(f"Staged file differs from its approved binding: {name}")
    manifest = "".join(f"{sha(payloads[name])}  {name}\n" for name in FILES)
    if payloads[MANIFEST] != manifest.encode("ascii"):
        raise ValueError("The staged checksum manifest does not describe exactly the two packages")
    return payloads


def validate_installations(raw: bytes, expected_hash: str, wheel_hash: str) -> None:
    if sha(raw) != expected_hash:
        raise ValueError("The installation matrix digest differs from the contract")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    expected_columns = {"os", "python_minor", "provenance", "wheel_sha256", "status", "global_fem"}
    if reader.fieldnames is None or set(reader.fieldnames) != expected_columns or len(reader.fieldnames) != 6:
        raise ValueError("Invalid installation matrix columns")
    seen = set()
    for row in reader:
        key = (row["os"], row["python_minor"], row["provenance"])
        digest = row["wheel_sha256"] or ""
        if (key not in CELLS or key in seen or row["status"] != "PASS" or row["global_fem"] != "0"
                or not re.fullmatch(r"[a-f0-9]{64}", digest)
                or key[2] == "direct" and digest != wheel_hash):
            raise ValueError("Invalid, duplicate or unbound installation cell")
        seen.add(key)
    if seen != CELLS:
        raise ValueError("The installation matrix must cover all 16 OS, Python and provenance cases")


def package_metadata(payloads: dict[str, bytes]) -> None:
    def safe_name(name: str) -> bool:
        path = PurePosixPath(name)
        return bool(name) and not path.is_absolute() and ".." not in path.parts and "\\" not in name

    with ZipFile(io.BytesIO(payloads[WHEEL])) as wheel:
        names = wheel.namelist()
        if (len(names) != len(set(names)) or any(not safe_name(name) for name in names)
                or wheel.testzip() is not None):
            raise ValueError("Invalid wheel archive members")
        record = BASENAME + ".dist-info/RECORD"
        rows = list(csv.reader(io.StringIO(wheel.read(record).decode("utf-8"))))
        if (any(len(row) != 3 for row in rows) or len(rows) != len(names)
                or {row[0] for row in rows} != set(names)):
            raise ValueError("Wheel RECORD does not cover exactly its archive members")
        for name, binding, size in rows:
            raw = wheel.read(name)
            digest = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode("ascii").rstrip("=")
            expected = ("", "") if name == record else ("sha256=" + digest, str(len(raw)))
            if (binding, size) != expected:
                raise ValueError(f"Wheel RECORD binding differs: {name}")
        metadata = wheel.read(BASENAME + ".dist-info/METADATA")
        wheel_info = wheel.read(BASENAME + ".dist-info/WHEEL").decode("utf-8")
        if "Tag: py3-none-any\n" not in wheel_info or "Root-Is-Purelib: true\n" not in wheel_info:
            raise ValueError("The staged wheel is not the selected pure Python wheel")
    with tarfile.open(fileobj=io.BytesIO(payloads[SDIST]), mode="r:gz") as sdist:
        members = sdist.getmembers()
        if (len(members) != len({member.name for member in members})
                or any(not safe_name(member.name) or PurePosixPath(member.name).parts[0] != BASENAME
                       or not (member.isfile() or member.isdir()) for member in members)):
            raise ValueError("Invalid sdist archive members")
        pkg_info = sdist.extractfile(BASENAME + "/PKG-INFO")
        if pkg_info is None:
            raise ValueError("The sdist does not contain PKG-INFO")
        source_metadata = pkg_info.read()
    wheel_metadata, sdist_metadata = map(BytesParser().parsebytes, (metadata, source_metadata))
    for key in ("Name", "Version", "Summary", "Requires-Python", "Requires-Dist", "Provides-Extra",
                "License-Expression", "License-File", "Project-URL"):
        if wheel_metadata.get_all(key) != sdist_metadata.get_all(key):
            raise ValueError(f"Wheel and sdist metadata differ for {key}")
    if (wheel_metadata["Name"], wheel_metadata["Version"], wheel_metadata["Requires-Python"]) != (
        "qf-solver", VERSION, ">=3.10"
    ):
        raise ValueError("The staged package name, version or Python floor is invalid")


def verify_profile(root: Path, contract: dict, dist: Path, matrix: Path, tagged: bool = False) -> dict:
    head, tree = validate_contract(root, contract, tagged)
    failures = check_publication_metadata(root, TAG, "PRE_PUBLICATION")
    if failures:
        raise ValueError("Prepublication metadata failed: " + " / ".join(failures))
    assets = validate_assets(dist, contract["assets"])
    validate_installations(matrix.read_bytes(), contract["installation_matrix_sha256"], sha(assets[WHEEL]))
    package_metadata(assets)
    return {"status": "PASS_PYPI_030_STAGING_ONLY", "profile": PROFILE,
            "source_sha": head, "source_tree": tree, "tagged": tagged,
            "assets": contract["assets"], "installations": len(CELLS), "publish": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--tagged", action="store_true", help="Require the exact existing annotated tag")
    args = parser.parse_args()
    try:
        result = verify_profile(args.root, load_contract(args.contract), args.dist, args.matrix, args.tagged)
    except (OSError, ValueError, subprocess.CalledProcessError, KeyError) as exc:
        parser.exit(1, f"PYPI_030_BOUNDED refused: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
