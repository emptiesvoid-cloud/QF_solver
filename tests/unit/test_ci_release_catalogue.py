import copy

import pytest

from scripts import ci_release_catalogue as catalogue


def fixture_catalogue(tmp_path, monkeypatch):
    a = "tests/unit/test_a.py"
    b = "tests/unit/test_b.py"
    for path in (a, b):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("def test_old(): pass\ndef test_new(): pass\n" if path == a
                          else "def test_extra(): pass\n", encoding="utf-8")
    old = a + "::test_old[1]"
    new = a + "::test_new[2]"
    extra = b + "::test_extra"
    pin = catalogue.module_digest(tmp_path, a)
    scope = {"profiles": {"reference": {
        "nodeids": [old], "module_sha256": {a: "0" * 64},
        "optional_skips": {old: "optional corpus"}, "partitions": {"lot": [old]},
    }}}
    serial = {"stages": [], "tests": {"commit": "a" * 40}}
    monkeypatch.setattr(catalogue, "changed_tests", lambda root, prior: {a, b})
    ident = {"commit": "abc", "tree": "def", "src": "123"}
    monkeypatch.setattr(catalogue, "identity", lambda root: ident)
    collection = {"identity": ident, "collection_status": "COMPLETE", "modules": {
        a: {"sha256": pin, "nodeids": [old, new], "functions": 2},
        b: {"sha256": catalogue.module_digest(tmp_path, b), "nodeids": [extra], "functions": 1},
    }}
    decisions = {new: {"profile": "reference", "partition": "lot", "reason": "new witness"},
                 extra: {"exclude": "not part of scientific scope"}}
    return scope, serial, collection, decisions


def test_catalogue_preserves_history_and_reconciles_additions(tmp_path, monkeypatch):
    scope, serial, collection, decisions = fixture_catalogue(tmp_path, monkeypatch)
    candidate = catalogue.build_catalogue(tmp_path, scope, serial, collection, decisions)
    profile = candidate["profiles"]["reference"]
    assert profile["nodeids"][0] == scope["profiles"]["reference"]["nodeids"][0]
    assert profile["partitions"]["lot"] == profile["nodeids"]
    assert profile["optional_skips"] == scope["profiles"]["reference"]["optional_skips"]
    assert len(profile["nodeids"]) == 2
    catalogue.verify_catalogue(candidate, tmp_path, scope, serial, collection, decisions)


def test_catalogue_refuses_missing_and_changed_collection(tmp_path, monkeypatch):
    scope, serial, collection, decisions = fixture_catalogue(tmp_path, monkeypatch)
    for mutate in (
        lambda c: c.update(collection_status="PARTIAL"),
        lambda c: c["identity"].update(commit="other"),
        lambda c: c["modules"].clear(),
        lambda c: c["modules"]["tests/unit/test_a.py"]["nodeids"].pop(0),
        lambda c: c["modules"]["tests/unit/test_a.py"].update(sha256="0" * 64),
    ):
        changed = copy.deepcopy(collection)
        mutate(changed)
        with pytest.raises(ValueError):
            catalogue.build_catalogue(tmp_path, scope, serial, changed, decisions)


def test_catalogue_refuses_unreviewed_additions_and_mutated_output(tmp_path, monkeypatch):
    scope, serial, collection, decisions = fixture_catalogue(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        catalogue.build_catalogue(tmp_path, scope, serial, collection, {})
    candidate = catalogue.build_catalogue(tmp_path, scope, serial, collection, decisions)
    candidate["profiles"]["reference"]["optional_skips"].clear()
    with pytest.raises(ValueError):
        catalogue.verify_catalogue(candidate, tmp_path, scope, serial, collection, decisions)


def test_catalogue_refuses_silently_removed_new_module_or_function(tmp_path, monkeypatch):
    scope, serial, collection, decisions = fixture_catalogue(tmp_path, monkeypatch)
    for path in collection["modules"]:
        changed, edited = copy.deepcopy(collection), copy.deepcopy(decisions)
        row = changed["modules"][path]
        del edited[row["nodeids"].pop()]
        row["functions"] -= 1
        if not row["nodeids"]:
            del changed["modules"][path]
        with pytest.raises(ValueError, match="missing|incomplete"):
            catalogue.build_catalogue(tmp_path, scope, serial, changed, edited)


def test_historical_serial_pins_are_checked():
    scope = {"profiles": {"ref": {"nodeids": ["tests/unit/test_a.py::test_a"]}}}
    serial = {"stages": [{"stage": "ref", "selection": {"profile": "ref", "count": 1,
               "ordered_json_sha256": "0" * 64, "sorted_lf_sha256": "0" * 64}}]}
    with pytest.raises(ValueError):
        catalogue.check_serial(scope, serial)


def test_p0_supplement_and_separate_ci_are_bound(tmp_path, monkeypatch):
    scope, serial, collection, decisions = fixture_catalogue(tmp_path, monkeypatch)
    old = scope["profiles"]["reference"]["nodeids"][0]
    new = "tests/unit/test_a.py::test_new[2]"
    extra = "tests/unit/test_b.py::test_extra"
    scope["profiles"]["quality-reference"] = scope["profiles"].pop("reference")
    scope["profiles"]["quality-p0"] = {
        "nodeids": [old], "module_sha256": {"tests/unit/test_a.py": "0" * 64}, "optional_skips": {},
    }
    decisions[new]["profile"] = "quality-reference"
    decisions[extra] = {"separate_profile": "fast-ci", "reason": "software-only"}
    collection.update(p0_supplement=[new], p0_reasons={new: "coverage witness"},
                      separate_profiles={"fast-ci": [extra]})
    candidate = catalogue.build_catalogue(tmp_path, scope, serial, collection, decisions)
    assert candidate["profiles"]["quality-p0"]["nodeids"] == [old, new]
    assert candidate["separate_profiles"]["fast-ci"]["nodeids"] == [extra]
    assert extra not in candidate["profiles"]["quality-reference"]["nodeids"]
    collection["p0_supplement"].append(extra)
    with pytest.raises(ValueError):
        catalogue.build_catalogue(tmp_path, scope, serial, collection, decisions)
