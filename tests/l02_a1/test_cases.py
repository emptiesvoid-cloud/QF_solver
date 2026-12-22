"""Four explicitly registered calls and no-FEM adversarial comparator checks."""

from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "research/l02_a1"
sys.path.insert(0, str(BENCH))
import compare  # noqa: E402


def _case(case):
    if os.environ.get("L02_CASE") != case:
        pytest.skip("L02-A1 native case requires its registered supervisor")
    spec = importlib.util.spec_from_file_location("l02_case_runner", BENCH / "run_case.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.main(case)


def test_l02_a1_A_l1_16():
    _case("A")


def test_l02_a1_B_hex8_16():
    _case("B")


def test_l02_a1_C_mean_4():
    _case("C")


def test_l02_a1_D_hex8_4():
    _case("D")


def test_comparator_and_identity_refusals(tmp_path):
    assert compare.decision(-1)["decision"] == "EXCLUDED_2_PERCENT"
    assert compare.decision(-490)["decision"] == "WITHIN_2_PERCENT_FOR_ENTIRE_INTERVAL"
    assert compare.decision(1)["decision"] == "EXCLUDED_SIGN"
    row = {"node": 0, "dofs": {"UX": 0.0, "UY": 0.0, "UZ": -1.0}}
    good = {"displacements": [row], "displacements_low": [deepcopy(row)]}
    compare.public_words(good, 1, True)
    for missing in ("displacements", "displacements_low"):
        bad = deepcopy(good)
        del bad[missing]
        with pytest.raises(ValueError):
            compare.public_words(bad, 1, True)
    bad = deepcopy(good)
    bad["displacements"][0]["dofs"]["UZ"] = float("nan")
    with pytest.raises(ValueError):
        compare.public_words(bad, 1, True)
    bad = deepcopy(good)
    bad["displacements"][0]["node"] = 9
    with pytest.raises(ValueError):
        compare.public_words(bad, 1, True)
    a = json.loads((BENCH / "models/l1_16.json").read_bytes())
    b = json.loads((BENCH / "models/hex8_16.json").read_bytes())
    assert compare.same_physical_pair(a, b)
    b["nodes"][1][2] += 1e-4
    with pytest.raises(ValueError):
        compare.same_physical_pair(a, b)
    from solveur.experimental.j7_distorted.result import DistortedResult
    from solveur.experimental.j7_distorted.words import Words

    mesh = json.loads((BENCH / "models/j7_4.json").read_bytes())
    x = np.array(mesh["nodes"], dtype=np.float64)
    cells = np.array([e["nodes"] for e in mesh["elements"]], dtype=np.int64)
    synthetic = DistortedResult(x, cells, "mean", Words.of(np.zeros((16, 24, 24))), Words.of(np.zeros(135)))
    original = tmp_path / "valid.npz"
    synthetic.save(original)
    DistortedResult.load(original)
    with np.load(original, allow_pickle=False) as archive:
        fields = {key: archive[key] for key in archive.files if key != "u_lo"}
    broken = tmp_path / "missing-word.npz"
    np.savez(broken, **fields)
    with pytest.raises(ValueError):
        DistortedResult.load(broken)


def test_registration_refusals(tmp_path):
    pytest.importorskip("msvcrt", reason="Windows Job Object registration")
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import development_autonomous_l02_a1 as ctl

    with pytest.raises(ValueError, match="unregistered"):
        ctl.run_one(None, {}, "tests/wrong.py::test_wrong", "synthetic refusal")
    wheel = tmp_path / "fake.whl"
    wheel.write_bytes(b"synthetic")
    data = ctl.registration(sys.executable, wheel, tmp_path)
    data["budgets"]["job_commit_bytes"] *= 2
    altered = tmp_path / "bad.json"
    altered.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="registration"):
        ctl.verify(altered)
    assert not (tmp_path / "A").exists()


def test_bench_imports_without_solve():
    for name in ("run_case", "reader", "microchecks"):
        spec = importlib.util.spec_from_file_location("l02_import_" + name, BENCH / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)


def test_native_case_requires_supervisor(monkeypatch):
    monkeypatch.delenv("L02_CASE", raising=False)
    with pytest.raises(pytest.skip.Exception):
        _case("A")
