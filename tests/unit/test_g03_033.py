"""Identity must survive each raw and typed boundary without truncation."""
import numpy as np
import pytest

from solveur.core.model import ElementDefinition, FiniteElementModel
from solveur.io.json_reader import JsonModelReader
from solveur.loads.entities import parse_distributed_loads


INVALID = [True, False, np.bool_(True), .75, -.75, 1., "1", np.float64(1), np.nan, np.inf]


@pytest.mark.parametrize("value", INVALID)
@pytest.mark.parametrize("field", ["face", "edge"])
def test_distributed_indices(field, value):
    item = dict(type="edge_traction", element=0, value=[0, 1, 0]) if field == "edge" else dict(
        type="pressure", element=0, value=3.)
    with pytest.raises(ValueError):
        parse_distributed_loads([{**item, field: value}])
    for good in (0, 1, np.int64(2)):
        load, = parse_distributed_loads([{**item, field: good}])
        assert getattr(load, field) == good


@pytest.mark.parametrize("family", ["TET4", "BEAM2"])
@pytest.mark.parametrize("value", INVALID)
@pytest.mark.parametrize("route", ["json", "raw", "typed"])
def test_connectivity(family, value, route):
    def read(index):
        nodes = [0, index] + ([2, 3] if family == "TET4" else [])
        if route == "typed":
            return ElementDefinition(family, tuple(nodes), "m")
        data = dict(
            nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
            elements=[dict(type=family, nodes=nodes, material="m")],
            materials={"m": dict(type="isotropic_3d", E=1., nu=.25, density=1.)},
        )
        model = JsonModelReader().from_dict(data) if route == "json" else FiniteElementModel.from_raw(**data)
        return model.elements[0]
    assert read(1).nodes[1] == 1
    with pytest.raises(ValueError):
        read(value)


def test_numpy_integer_is_preserved():
    assert ElementDefinition("BEAM2", (0, np.int64(1)), "m").nodes == (0, 1)
    assert parse_distributed_loads([dict(type="pressure", element=0, value=3.)])[0].face is None


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("face, valid", [(0, True), (None, True), (0., False), (False, False), (1, False)])
def test_shell_face_identity(kind, face, valid):
    from types import SimpleNamespace
    from solveur.io.load_schema import DistributedLoadSchemaValidator
    from solveur.loads.entities import SurfaceLoad
    from solveur.mesh.validation import MeshValidator

    typed, schema = [], []
    model = SimpleNamespace(
        elements=[SimpleNamespace(type=kind)],
        distributed_loads=[SurfaceLoad(element=0, kind="pressure", value=2., face=face)],
    )
    MeshValidator._check_distributed_loads(model, typed)
    data = dict(type="pressure", element=0, value=2.)
    if face is not None:
        data["face"] = face
    DistributedLoadSchemaValidator()._surface("load", data, "pressure", [{"type": kind}], schema)
    assert (not typed) is valid
    assert (not schema) is valid


def test_typed_shell_numpy_zero():
    from types import SimpleNamespace
    from solveur.loads.entities import SurfaceLoad
    from solveur.mesh.validation import MeshValidator

    for face, valid in ((np.int64(0), True), (np.bool_(False), False)):
        errors = []
        model = SimpleNamespace(
            elements=[SimpleNamespace(type="MITC4")],
            distributed_loads=[SurfaceLoad(element=0, kind="pressure", value=2., face=face)],
        )
        MeshValidator._check_distributed_loads(model, errors)
        assert (not errors) is valid
