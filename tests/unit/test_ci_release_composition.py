"""Non-mechanical tests for complementary inventory reconciliation."""
from copy import deepcopy
import hashlib

import pytest

from scripts import ci_release_composition as c


def fixture(tmp_path):
    path = "tests/unit/test_example.py"
    file = tmp_path / path
    file.parent.mkdir(parents=True)
    file.write_text("def test_example(): pass\n", encoding="utf-8")
    node = path + "::test_example"
    history = {
        "select": {"wp14": [node], "engineering": [], "benchmark": [], "documentation": []},
        "extra": {}, "benchmark": {}, "documentation": {}, "mitc4": ["symmetry"], "exclusions": [],
    }
    candidate = c.draft(history, tmp_path, "a" * 40, [])
    candidate["groups"]["cli"] = list(c.CLI_ROUTES)
    return history, candidate, node


def test_reconciliation_never_grants_credit(tmp_path):
    history, candidate, node = fixture(tmp_path)
    result = c.reconcile(history, candidate, root=tmp_path)
    assert result["status"] == "REVIEW_ONLY"
    assert result["execution_credit"] == result["m2j_credits"] == 0
    assert result["renew_or_authenticate"] == [{"node": node, "dependencies_match": True, "credit": "NONE"}]
    assert any("resource inventory" in item for item in result["issues"])
    assert any("dependency closure" in item for item in result["issues"])


def test_changed_dependency_and_omission_remain_visible(tmp_path):
    history, candidate, node = fixture(tmp_path)
    candidate["nodes"][node]["sha256"] = "0" * 64
    candidate["reference_nodes"] = [node]
    result = c.reconcile(history, candidate, root=tmp_path)
    assert not result["renew_or_authenticate"][0]["dependencies_match"]
    assert any("overlap" in item for item in result["issues"])
    assert any("changed dependency" in item for item in result["issues"])


def test_forbidden_credit_and_capability_are_rejected(tmp_path):
    history, candidate, node = fixture(tmp_path)
    changed = deepcopy(candidate)
    changed["m2j"] = 1
    with pytest.raises(ValueError, match="M2-J"):
        c.reconcile(history, changed, root=tmp_path)
    changed = deepcopy(candidate)
    changed["nodes"][node]["capabilities"] = ["m2-j"]
    with pytest.raises(ValueError, match="capability"):
        c.reconcile(history, changed, root=tmp_path)


def test_missing_node_and_unsafe_paths_are_rejected(tmp_path):
    history, candidate, node = fixture(tmp_path)
    del candidate["nodes"][node]
    with pytest.raises(ValueError, match="missing node"):
        c.reconcile(history, candidate, root=tmp_path)
    for path in ("../outside", "/absolute", "C:/outside", "tests\\outside"):
        with pytest.raises(ValueError):
            c.safe_path(tmp_path, path)


def test_duplicate_json_and_wrong_digest_are_rejected(tmp_path):
    file = tmp_path / "input.json"
    file.write_bytes(b'{"x":1,"x":2}')
    with pytest.raises(ValueError, match="duplicate"):
        c.read_json(file)
    with pytest.raises(ValueError, match="digest"):
        c.read_json(file, hashlib.sha256(b"other").hexdigest())


def test_changed_inventory_requires_disposition(tmp_path):
    history, candidate, node = fixture(tmp_path)
    candidate["inventory"]["engineering"][node] = "B_API_CLI"
    result = c.reconcile(history, candidate, root=tmp_path)
    assert any("unreviewed inventory change" in item for item in result["issues"])


def test_external_wp14_archive_cannot_be_substituted(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    for path in (root / "inside.zip", tmp_path / "outside.zip"):
        path.write_bytes(b"invalid archive")
        with pytest.raises(ValueError, match="archive"):
            c.wp14_hash(root, path)
    assert "engineering_fixtures" not in c.REQUIRED_RESOURCES
