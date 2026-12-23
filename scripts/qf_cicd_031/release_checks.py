"""Read-only checks for proposed release snapshots and prebuilt distributions."""
from __future__ import annotations

import hashlib
import json
import re
import tarfile
import zipfile
from email import policy
from email.parser import BytesParser
from pathlib import Path

from jsonschema import Draft202012Validator


class ReleaseError(ValueError):
    """A supplied release snapshot or artifact is inconsistent."""


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_snapshot(snapshot: dict, schema: dict, *, expected_version: str,
                      expected_commit: str | None = None, expected_tree: str | None = None) -> None:
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(snapshot), key=lambda e: str(e.path))
    if errors:
        raise ReleaseError("snapshot schema: " + errors[0].message)
    if snapshot.get("version") != expected_version:
        raise ReleaseError("snapshot version differs from release intent")
    identity = snapshot["identity"]
    if expected_commit and identity.get("candidate_commit") != expected_commit:
        raise ReleaseError("snapshot candidate commit differs from source")
    if expected_tree and identity.get("candidate_tree") != expected_tree:
        raise ReleaseError("snapshot candidate tree differs from source")


def _normalize(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")


def check_artifacts(snapshot: dict, artifact_root: Path, readme: Path) -> dict:
    version = snapshot["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ReleaseError("artifact version format requires explicit review")
    artifacts = snapshot["distribution"]["artifacts"]
    chosen = [x for x in artifacts if x.get("kind") in {"wheel", "sdist"}]
    if len(chosen) != 2 or {x["kind"] for x in chosen} != {"wheel", "sdist"}:
        raise ReleaseError("exactly one wheel and one sdist are required")
    root = artifact_root.resolve(strict=True)
    by_kind = {}
    for item in chosen:
        name = item["name"]
        if not isinstance(name, str) or Path(name).name != name or "\\" in name:
            raise ReleaseError("artifact filename is unsafe")
        if not name.startswith("qf_solver-" + version):
            raise ReleaseError("artifact filename has an obsolete or wrong version")
        path = (root / name).resolve(strict=True)
        if path.parent != root or not path.is_file() or path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise ReleaseError("artifact size or digest changed: " + name)
        by_kind[item["kind"]] = path
    if readme.stat().st_size > 8 * 1024**2:
        raise ReleaseError("README exceeds bounded metadata check")
    expected = _normalize(readme.read_text(encoding="utf-8"))
    wheel = by_kind["wheel"]
    if wheel.stat().st_size > 64 * 1024**2 or by_kind["sdist"].stat().st_size > 64 * 1024**2:
        raise ReleaseError("artifact exceeds bounded metadata check")
    with zipfile.ZipFile(wheel) as archive:
        infos = archive.infolist()
        matches = [i for i in infos if i.filename.endswith(".dist-info/METADATA")]
        if len(infos) > 20000 or len(matches) != 1 or matches[0].file_size > 8 * 1024**2:
            raise ReleaseError("wheel metadata is absent, ambiguous or too large")
        message = BytesParser(policy=policy.default).parsebytes(archive.read(matches[0]))
        payload = message.get_payload(decode=True)
        if not isinstance(payload, bytes) or _normalize(payload.decode("utf-8")) != expected:
            raise ReleaseError("wheel METADATA description differs from README")
        if message.get("Version") != version:
            raise ReleaseError("wheel METADATA version differs from intent")
    with tarfile.open(by_kind["sdist"], mode="r:gz") as archive:
        selected = []
        for i, member in enumerate(archive):
            if i >= 20000:
                raise ReleaseError("sdist member limit exceeded")
            if (member.issym() or member.islnk() or member.name.startswith("/")
                    or "\\" in member.name or ":" in member.name or ".." in Path(member.name).parts):
                raise ReleaseError("unsafe sdist member")
            if member.isfile() and member.name.count("/") == 1 and member.name.endswith("/PKG-INFO"):
                if member.size > 8 * 1024**2:
                    raise ReleaseError("sdist metadata too large")
                selected.append(member)
        if len(selected) != 1:
            raise ReleaseError("sdist PKG-INFO missing or ambiguous")
        stream = archive.extractfile(selected[0])
        if stream is None:
            raise ReleaseError("sdist metadata unreadable")
        message = BytesParser(policy=policy.default).parsebytes(stream.read(8 * 1024**2 + 1))
        payload = message.get_payload(decode=True)
        if not isinstance(payload, bytes) or _normalize(payload.decode("utf-8")) != expected:
            raise ReleaseError("sdist PKG-INFO description differs from README")
        if message.get("Version") != version:
            raise ReleaseError("sdist metadata version differs from intent")
    return {"status": "PASS", "version": version, "files": sorted(p.name for p in by_kind.values()),
            "scope": "metadata and artifact bytes only, not a publication authorization"}
