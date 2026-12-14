"""Registered L02-A2 exploratory nodeids; no unregistered invocation."""

import os
from pathlib import Path
import sys
import pytest

BENCH = Path(__file__).resolve().parents[2] / "research/l02_a2"
sys.path.insert(0, str(BENCH))
import case  # noqa: E402


def execute(family, mesh):
    if os.environ.get("L02A2_CASE") != f"{family}-{mesh}":
        pytest.skip("L02-A2 requires its registered supervisor")
    case.main(family, mesh, Path(os.environ["L02A2_OUTPUT"]))


def test_full_m0():
    execute("full", "0")


def test_sri_m0():
    execute("sri", "0")


def test_l1_m0():
    execute("l1", "0")


def test_full_m1():
    execute("full", "1")


def test_sri_m1():
    execute("sri", "1")


def test_l1_m1():
    execute("l1", "1")


def test_full_m2():
    execute("full", "2")


def test_sri_m2():
    execute("sri", "2")


def test_l1_m2():
    execute("l1", "2")


def test_full_h():
    execute("full", "3")


def test_sri_h():
    execute("sri", "3")


def test_l1_h():
    execute("l1", "3")
