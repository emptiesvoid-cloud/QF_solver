"""Positional *BOUNDARY regression tests. No solution or assembly."""

import pytest

from solveur.core.errors import InputValidationError
from solveur.io.inp_reader import InpModelImporter

_PREFIX = """*NODE
11,0,0,0
12,1,0,0
13,0,1,0
14,0,0,1
*ELEMENT,TYPE=C3D4,ELSET=ALL
4,11,12,13,14
*NSET,NSET=FACE
12,13
*MATERIAL,NAME=M
*ELASTIC
1000,0.25
*SOLID SECTION,ELSET=ALL,MATERIAL=M
*STEP
*STATIC
*BOUNDARY
11,1,3
"""
_SUFFIX = "\n*CLOAD\n14,1,5\n*END STEP\n"


@pytest.fixture(autouse=True)
def _import_only(monkeypatch):
    """Test deck semantics independently of support stability and any stiffness build."""
    from types import SimpleNamespace
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.io import inp_reader

    def forbid(*args, **kwargs):
        pytest.fail("unexpected stiffness assembly")

    monkeypatch.setattr(GlobalAssembler, "assemble_stiffness", forbid)
    monkeypatch.setattr(inp_reader, "MeshValidator", lambda: SimpleNamespace(
        validate=lambda model: SimpleNamespace(status="PASS", errors=[], warnings=[]),
    ))


def _read(row):
    return InpModelImporter().from_text(_PREFIX + row + _SUFFIX)


@pytest.mark.parametrize("target", ["12", "FACE"])
@pytest.mark.parametrize("value", ["1", "2", "3", "-1", "2.0", "2e0", "+2E-3", "1e-500"])
@pytest.mark.parametrize("end", ["", "3"])
def test_prescribed_displacement_refused(target, value, end):
    with pytest.raises(InputValidationError, match="Nonzero prescribed displacement"):
        _read(f"{target},1,{end},{value}")


@pytest.mark.parametrize("target", ["12", "FACE"])
@pytest.mark.parametrize("fields,expected", [
    ("2", ("UY",)), ("2,", ("UY",)), ("2,,", ("UY",)),
    ("2, , -0e3", ("UY",)), ("2,,0.0", ("UY",)), ("2,0", ("UY",)),
    ("1,3", ("UX", "UY", "UZ")), ("1,\u0662", ("UX", "UY")), ("1,2,", ("UX", "UY")),
    ("2,3,0", ("UY", "UZ")),
])
def test_positional_support_preserved(target, fields, expected):
    result = _read(f"{target},{fields}")
    assert result.report.status == "PASS"
    fixed = {bc.node: tuple(bc.dofs) for bc in result.model.fixed_dofs}
    assert fixed == {0: ("UX", "UY", "UZ"), 1: expected, **({2: expected} if target == "FACE" else {})}


@pytest.mark.parametrize("row", ["12,,1,0", ",1,3", "12,0", "12,4", "12,2,1,0",
                                 "12,1,4,0", "12,1,,nan", "12,2,,inf", "12,1,,,2"])
def test_invalid_fields_never_shift(row):
    with pytest.raises(InputValidationError):
        _read(row)
