import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import check_pypi_030_profile as profile


def test_rehearsal_checks_exact_assets_and_rejects_rebinding(tmp_path):
    payload = {profile.WHEEL: b"wheel", profile.SDIST: b"sdist"}
    payload[profile.MANIFEST] = "".join(
        f"{profile.sha(payload[name])}  {name}\n" for name in profile.FILES
    ).encode("ascii")
    for name, raw in payload.items():
        (tmp_path / name).write_bytes(raw)
    assets = {name: {"bytes": len(raw), "sha256": profile.sha(raw)} for name, raw in payload.items()}
    assert profile.validate_assets(tmp_path, assets) == payload
    (tmp_path / profile.WHEEL).write_bytes(b"other")
    with pytest.raises(ValueError, match="approved binding"):
        profile.validate_assets(tmp_path, assets)
    (tmp_path / "extra.zip").touch()
    with pytest.raises(ValueError, match="three-file selection"):
        profile.validate_assets(tmp_path, assets)


def test_matrix_requires_all_cells_and_binds_direct_wheel():
    digest = "a" * 64
    lines = ["os,python_minor,provenance,wheel_sha256,status,global_fem\n"]
    lines.extend(f"{os},{version},{source},{digest},PASS,0\n"
                 for os, version, source in sorted(profile.CELLS))

    def validate(rows):
        raw = "".join(rows).encode("ascii")
        profile.validate_installations(raw, profile.sha(raw), digest)

    validate(lines)
    with pytest.raises(ValueError, match="16"):
        validate(lines[:-1])
    with pytest.raises(ValueError, match="duplicate"):
        validate([*lines, lines[-1]])
    with pytest.raises(ValueError, match="unbound"):
        validate([lines[0], lines[1].replace(digest, "b" * 64), *lines[2:]])


def test_rehearsal_rejects_wrong_identity_publication_and_tag_aliases(monkeypatch):
    head, tree, tag_object = "1" * 40, "2" * 40, "3" * 40
    ref = "refs/tags/v0.3.0"
    answers = {("rev-parse", "HEAD"): head, ("rev-parse", "HEAD^{tree}"): tree,
               ("status", "--porcelain", "--untracked-files=no"): "",
               ("cat-file", "-t", ref): "tag", ("rev-parse", ref): tag_object,
               ("rev-parse", ref + "^{commit}"): head}
    monkeypatch.setattr(profile, "git", lambda _root, *args: answers[args])
    contract = {"profile": "PYPI_030_BOUNDED", "package_version": "0.3.0", "release_tag": "v0.3.0",
                "source_sha": head, "source_tree": tree, "tag_object_sha": None,
                "assets": {}, "installation_matrix_sha256": "", "publication_scope": "SELECTED_DISTRIBUTION",
                "g03": "FAIL_PRESERVED", "wp14": "HOLD_NOT_PROMOTED", "publish": False}
    root = Path(".")
    assert profile.validate_contract(root, contract, tagged=False) == (head, tree)
    assert profile.validate_contract(root, dict(contract, tag_object_sha=tag_object), tagged=True) == (head, tree)
    for mutation in ({"source_sha": tree}, {"source_tree": head}, {"release_tag": "v0.2.12"},
                     {"publish": True}, {"g03": "PASS"}, {"tag_object_sha": tag_object}):
        with pytest.raises(ValueError):
            profile.validate_contract(root, dict(contract, **mutation), tagged=False)
    for mutation in ({"tag_object_sha": "4" * 40}, {"tag_object_sha": None}):
        with pytest.raises(ValueError, match="tag"):
            profile.validate_contract(root, dict(contract, **mutation), tagged=True)
    answers[("cat-file", "-t", ref)] = "commit"
    with pytest.raises(ValueError, match="tag"):
        profile.validate_contract(root, dict(contract, tag_object_sha=tag_object), tagged=True)


def test_rehearsal_cli_supports_module_and_script_entrypoints():
    root = Path(__file__).resolve().parents[2]
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    for entrypoint in (("-m", "scripts.check_pypi_030_profile"), ("scripts/check_pypi_030_profile.py",)):
        result = subprocess.run(
            [sys.executable, *entrypoint, "--help"], cwd=root, env=env, capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stderr
        assert all(option in result.stdout for option in ("--root", "--contract", "--dist", "--matrix"))
