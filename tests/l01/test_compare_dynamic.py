"""Software-only check that the modal comparator rejects a bad eigenpair."""

import importlib.util
import math
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("l01_dynamic", Path(__file__).with_name("compare_dynamic.py"))
assert spec is not None and spec.loader is not None
dynamic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dynamic)


def test_modal_comparator_rejects_perturbed_frequency():
    density = 7800.0
    modulus = 210e9 * 0.7 / (1.3 * 0.4)
    mass = density / 60
    eigenvalue = modulus / 6 / mass
    mode = {"eigenvalue": eigenvalue, "frequency_hz": math.sqrt(eigenvalue) / (2 * math.pi),
            "shape": [{"node": 1, "dofs": {"UX": 1 / math.sqrt(mass)}}]}
    data = {"status": "PASS", "modes": [mode]}
    dynamic.compare_modal(data)
    mode["frequency_hz"] *= 1.01
    with pytest.raises(ValueError, match="dynamic error"):
        dynamic.compare_modal(data)
