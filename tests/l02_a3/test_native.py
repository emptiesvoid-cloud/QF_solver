"""One exact, supervisor-bound native call per registered cell."""

import os
from pathlib import Path
import sys
import pytest

BENCH = Path(__file__).resolve().parents[2] / "research/l02_a3"
sys.path.insert(0, str(BENCH))
import case  # noqa: E402


def run(family, level):
    if os.environ.get("L02A3_CASE") != f"{family}-{level}":
        pytest.skip("requires L02-A3 supervisor and reservation")
    case.main(family, level, Path(os.environ["L02A3_OUTPUT"]))


def test_tet4_l1():
    run("TET4", 1)


def test_tet10_l1():
    run("TET10", 1)


def test_hex8_l1():
    run("HEX8", 1)


def test_hex20_l1():
    run("HEX20", 1)


def test_tet4_l2():
    run("TET4", 2)


def test_tet10_l2():
    run("TET10", 2)


def test_hex8_l2():
    run("HEX8", 2)


def test_hex20_l2():
    run("HEX20", 2)


def test_tet4_l3():
    run("TET4", 3)


def test_tet10_l3():
    run("TET10", 3)


def test_hex8_l3():
    run("HEX8", 3)


def test_hex20_l3():
    run("HEX20", 3)
