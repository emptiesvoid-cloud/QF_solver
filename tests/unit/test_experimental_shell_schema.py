"""Read, validate and serialize passive shell inputs. No solver or element factory."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
import hashlib
import json
import math
from pathlib import Path

import pytest

import qf_solver as qf
from solveur.elements.registry import ElementRegistry

ROOT = Path(__file__).resolve().parents[2]
IDENTITIES = ("QF-HCT3", "QF-MITC4D-N", "QF-MITC4D-D")


def document(identity="QF-MITC4D-N"):
    plate = identity == "QF-HCT3"
    family = "QF-HCT3" if plate else "QF-MITC4D"
    nodes = [[0, 0, -0.0], [1, 0, 0], [1, 0.8, 0], [0, 0.8, 0]]
    doc = {
        "format": "qf.experimental.shell/1",
        "formulation": family,
        "units": {"system": "SI"},
        "analysis": {"type": "linear_static", "method": "direct", "parameters": {}},
        "materials": {"s": {"type": "shell_isotropic", "E": 70e9, "nu": 0.3, "t": 0.02}},
        "nodes": nodes,
        "loads": [],
        "distributed_loads": [],
        "fixed_dofs": [{"node": 0, "dofs": ["UX", "UY"]}],
    }
    if plate:
        doc["elements"] = [{"type": family, "nodes": ids, "material": "s"} for ids in ([0, 1, 2], [0, 2, 3])]
        doc["geometry"] = {"surface": "plane", "origin": [0, 0, 0], "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}
        doc["trace_constraints"] = [
            {
                "terms": [
                    {"edge": [0, 2], "dof": "m", "coefficient": 1.0},
                    {"node": 0, "dof": "gx", "coefficient": -0.5},
                ],
                "value": 0.0,
            }
        ]
    else:
        doc["stabilization"] = identity[-1]
        doc["elements"] = [{"type": family, "nodes": [0, 1, 2, 3], "material": "s", "sector": "A"}]
        doc["geometry"] = {
            "surface": "plane",
            "positive_face": "+d",
            "seams": [],
            "sectors": [{"id": "A", "source": "analytic:plane/v1", "directors": [[i, 0, 0, 1] for i in range(4)]}],
        }
    return doc


def refuse(doc, code=None):
    with pytest.raises(qf.ExperimentalShellError) as caught:
        qf.experimental_model_from_dict(doc)
    assert caught.value.path.startswith("$")
    if code:
        assert caught.value.code == code


@pytest.mark.parametrize("identity", IDENTITIES)
def test_explicit_roundtrip_and_immutable_provenance(tmp_path, identity):
    original = document(identity)
    if identity.endswith("D"):
        original["geometry"]["surface"] = "warped"
        original["nodes"][2][2] = 0.15
    source = tmp_path / "source.json"
    raw = json.dumps(original, indent=2).encode()
    source.write_bytes(raw)
    model = qf.load_experimental_model(source)
    in_memory = qf.experimental_model_from_dict(dict(reversed(list(original.items()))))
    assert model.resolved_id.value == identity
    assert model.source_sha256 == hashlib.sha256(raw).hexdigest()
    assert model.semantic_sha256 == in_memory.semantic_sha256
    assert in_memory.source_sha256 is None
    assert model.to_dict() == original
    assert math.copysign(1, model.request.nodes[0][2]) == -1
    original["elements"][0]["nodes"][0] = 98
    model.to_dict()["nodes"][0][0] = 99
    assert model.request.elements[0].nodes[0] == 0 and model.request.nodes[0][0] == 0
    with pytest.raises(FrozenInstanceError):
        model.request.material.t = 0.01
    with pytest.raises(TypeError):
        model.request.nodes[0][0] = 1
    dest = tmp_path / "saved.json"
    qf.save_experimental_model(model, dest)
    assert hashlib.sha256(dest.read_bytes()).hexdigest() == model.semantic_sha256
    assert "allow_experimental" not in json.loads(dest.read_bytes())
    again = qf.load_experimental_model(dest)
    assert again.request == model.request and again.semantic_sha256 == model.semantic_sha256
    assert again.source_sha256 != model.source_sha256
    with pytest.raises(qf.ExperimentalShellError, match="WRITE"):
        qf.save_experimental_model(model, source)
    assert source.read_bytes() == raw
    with pytest.raises(qf.ExperimentalShellError, match="INTEGRITY"):
        qf.inspect_experimental_model(replace(model, semantic_sha256="0" * 64))
    with pytest.raises(qf.ExperimentalShellError, match="INTEGRITY"):
        qf.save_experimental_model(
            replace(model, request=replace(model.request, loads=(), fixed_dofs=())), tmp_path / "bad"
        )
    assert not (tmp_path / "bad").exists()


@pytest.mark.parametrize("value", [None, "", "n", "d", "N ", "D/d", "C/n", "N+D", ["N", "D"], 0, True, {}])
def test_selection_is_exact_and_exclusive(value):
    doc = document()
    doc["stabilization"] = value
    refuse(doc, "SELECTION_REQUIRED")
    plate = document("QF-HCT3")
    plate["stabilization"] = value
    refuse(plate, "UNEXPECTED_SELECTION")


@pytest.mark.parametrize(
    "family",
    [
        "MITC3",
        "MITC4",
        "QF-MITC4D-N",
        "QF-MITC4D-D",
        "QF-HCT3 ",
        "qf-hct3",
        "C03",
        "C04",
        "HCT",
        "QF_MITC4D",
        None,
        1,
        False,
        [],
        {},
    ],
)
def test_no_aliases_or_fallback(family):
    refuse(dict(document(), formulation=family), "UNKNOWN_FORMULATION")


@pytest.mark.parametrize(
    "field",
    [
        "units",
        "nodes",
        "elements",
        "materials",
        "analysis",
        "geometry",
        "loads",
        "fixed_dofs",
        "distributed_loads",
        "stabilization",
        "format",
        "formulation",
    ],
)
def test_required_fields_never_default(field):
    doc = document()
    del doc[field]
    refuse(doc)


@pytest.mark.parametrize(
    "field,value",
    [
        ("verification_profile", "controlled"),
        ("schema_version", 1),
        ("resolved_id", "QF-MITC4D-N"),
        ("qualification", True),
        ("allow_experimental", True),
        ("enforce_policy", False),
        ("atlas_path", "a.json"),
        ("springs", []),
        ("trace_constraints", []),
        ("correction", True),
        ("lambda", 0.0),
    ],
)
def test_closed_envelope(field, value):
    refuse({**document(), field: value}, "UNKNOWN_FIELD")


@pytest.mark.parametrize(
    "mutation",
    [
        "mixed",
        "unknown_material",
        "layered",
        "tuning",
        "nonsi",
        "bad_index",
        "repeat",
        "bool_number",
        "bool_index",
        "wrong_size",
        "infinite",
        "huge",
        "nan",
        "wrong_dofs",
        "density",
        "missing_sector",
        "two_sections",
        "duplicate_dof",
        "analysis_missing",
        "params_missing",
        "extra_params",
        "analysis_extra",
    ],
)
def test_structural_rejections(mutation):
    d = document()
    e = d["elements"][0]
    m = d["materials"]["s"]
    if mutation == "mixed":
        e["type"] = "MITC3"
    if mutation == "unknown_material":
        e["material"] = "old"
    if mutation == "layered":
        m["type"] = "shell_laminate"
    if mutation == "tuning":
        m["drilling_scale"] = 1e-4
    if mutation == "nonsi":
        d["units"]["system"] = "mm"
    if mutation == "bad_index":
        e["nodes"][1] = -1
    if mutation == "repeat":
        e["nodes"][1] = 0
    if mutation == "bool_number":
        m["nu"] = True
    if mutation == "bool_index":
        e["nodes"][1] = True
    if mutation == "wrong_size":
        e["nodes"].pop()
    if mutation == "infinite":
        m["E"] = float("inf")
    if mutation == "huge":
        m["E"] = 10**500
    if mutation == "nan":
        d["nodes"][0][1] = float("nan")
    if mutation == "wrong_dofs":
        d["fixed_dofs"][0]["dofs"] = ["w"]
    if mutation == "density":
        m["density"] = 1.0
    if mutation == "missing_sector":
        del e["sector"]
    if mutation == "two_sections":
        d["materials"]["s2"] = m
    if mutation == "duplicate_dof":
        d["fixed_dofs"][0]["dofs"] = ["UX", "UX"]
    if mutation == "analysis_missing":
        del d["analysis"]["method"]
    if mutation == "params_missing":
        del d["analysis"]["parameters"]
    if mutation == "extra_params":
        d["analysis"]["parameters"] = {"solver": "auto"}
    if mutation == "analysis_extra":
        d["analysis"]["policy"] = "auto"
    refuse(d)


@pytest.mark.parametrize(
    "old,new,code",
    [
        ('"stabilization": "N"', '"stabilization": "D", "stabilization": "N"', "DUPLICATE_KEY"),
        ('"t": 0.02', '"t": 1, "t": 0.02', "DUPLICATE_KEY"),
        ('"nu": 0.3', '"nu": NaN', "NUMBER"),
        ('"t": 0.02', '"t": Infinity', "NUMBER"),
        ('"nu": 0.3', '"nu": 1e-999', "NUMBER"),
        ('"E": 70000000000.0', '"E": 1e999', "NUMBER"),
        ('"format"', "bad", "READ"),
    ],
)
def test_file_decoder_refuses_ambiguous_documents(tmp_path, old, new, code):
    raw = json.dumps(document())
    assert old in raw
    path = tmp_path / "bad.json"
    path.write_text(raw.replace(old, new), encoding="utf-8")
    with pytest.raises(qf.ExperimentalShellError, match=code):
        qf.load_experimental_model(path)


@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        "address",
        "unknown_edge",
        "reversal",
        "zero",
        "duplicate",
        "rx",
        "ry",
        "fixed",
        "repeated_equation",
        "nodal_only",
        "f12",
        "wrong_support",
        "bad_pressure",
        "wrong_plane",
        "improper_axes",
        "opposite_cell",
    ],
)
def test_hct_trace_and_load_refusals(problem):
    doc = document("QF-HCT3")
    terms = doc["trace_constraints"][0]["terms"]
    if problem == "missing":
        del doc["trace_constraints"]
    if problem == "address":
        terms[0]["node"] = 0
    if problem == "unknown_edge":
        terms[0]["edge"] = [1, 3]
    if problem == "reversal":
        terms[0]["edge"] = [2, 0]
    if problem == "zero":
        terms[0]["coefficient"] = 0
    if problem == "duplicate":
        terms.append(terms[0].copy())
    if problem in ("rx", "ry"):
        terms[1]["dof"] = problem.upper()
    if problem == "fixed":
        terms[1]["dof"] = "UX"
    if problem == "repeated_equation":
        doc["trace_constraints"].append({"terms": terms[::-1], "value": 2})
    if problem == "nodal_only":
        doc["loads"] = [{"node": 1, "dof": "w", "value": -1.0}]
    if problem == "f12":
        doc["distributed_loads"] = [{"type": "f12", "value": [0, 1]}]
    if problem in ("wrong_support", "bad_pressure"):
        doc["distributed_loads"] = [
            {
                "type": "hct_sinusoidal_pressure",
                "support": "edge" if problem == "wrong_support" else "surface",
                "coordinate_system": "plate",
                "spans": [1, 0.8],
                "amplitude": -1 if problem == "wrong_support" else -2,
            }
        ]
    if problem == "wrong_plane":
        doc["nodes"][3][2] = 0.1
    if problem == "improper_axes":
        doc["geometry"]["axes"][2][2] = -1
    if problem == "opposite_cell":
        doc["elements"][1]["nodes"].reverse()
    refuse(doc)


@pytest.mark.parametrize("kind", ["hct_sinusoidal_pressure", "hct_quadratic_patch", "hct_cubic_patch"])
def test_plate_law_and_canonical_shared_edge(kind):
    d = document("QF-HCT3")
    wave = kind == "hct_sinusoidal_pressure"
    d["distributed_loads"] = [
        {
            "type": kind,
            "support": "surface" if wave else "surface_and_natural_boundary",
            "coordinate_system": "plate",
            "spans": [1, 0.8],
            "amplitude": -1 if wave else 1e-4,
        }
    ]
    model = qf.experimental_model_from_dict(d)
    assert model.request.trace_constraints[0].terms[0][0].edge == (0, 2)
    assert model.to_dict() == d
    assert not qf.inspect_experimental_model(model).available


@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_historical_roundtrip_and_v1_fail_closed(tmp_path, family, caplog):
    path = ROOT / "examples" / (family.lower() + "_shell_static.json")
    before = path.read_bytes()
    model = qf.load_model(path)
    assert all(x.type == family for x in model.elements)
    assert model.schema_version == 1 and model.units == {"system": "SI"}
    assert model.verification_profile == ("quick" if family == "MITC3" else "engineering")
    assert model.analysis.type == "linear_static" and model.analysis.method == "direct"
    saved = tmp_path / "v1.json"
    qf.save_model(model, saved)
    assert qf.load_model(saved).elements == model.elements
    assert path.read_bytes() == before
    with pytest.raises(qf.ExperimentalShellError, match="FORMAT"):
        qf.load_experimental_model(path)
    data = json.loads(before)
    data["elements"][0]["stabilization"] = "D"
    saved.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(qf.InputValidationError, match="stabilization"):
        qf.load_model(saved)
    # The strict JSON reader rejects extra keys. The raw constructor has
    # always selected by type alone, even for elements with extra metadata.
    caplog.clear()
    legacy = qf.FiniteElementModel.from_raw(nodes=data["nodes"], elements=data["elements"], materials=data["materials"])
    assert f"explicit legacy type {family}" in caplog.text
    assert legacy.elements == model.elements
    for identity in IDENTITIES:
        new = document(identity)
        saved.write_text(json.dumps(new), encoding="utf-8")
        with pytest.raises(qf.InputValidationError):
            qf.load_model(saved)
        with pytest.raises(qf.InputValidationError):
            qf.qualification_scope(saved)
        with pytest.raises(qf.InputValidationError):
            qf.FiniteElementModel.from_raw(nodes=new["nodes"], elements=new["elements"], materials=new["materials"])


def test_all_legacy_identifiers_and_default_selection_are_untouched():
    names = (
        "BEAM2",
        "MITC3",
        "MITC4",
        "TET4",
        "TET10",
        "HEX8",
        "HEX8_L1_EXPERIMENTAL",
        "HEX8_EAS_EXPERIMENTAL",
        "HEX20",
        "WEDGE6",
        "PYRAMID5",
    )
    # The prism is an explicit addition. No default or shell alias is added.
    assert set(ElementRegistry._specs) == {*names, "WEDGE15"}
    assert ElementRegistry.get("WEDGE15").node_count == 15
    for name in (*names, "WEDGE15"):
        assert ElementRegistry.get(name.lower()) is ElementRegistry.get(name)
    for name in (*IDENTITIES, "QF-MITC4D"):
        with pytest.raises(ValueError):
            ElementRegistry.get(name)
    assert "solve_experimental_model" not in qf.__all__
    assert qf.ShellIdentity.MITC4D_N is not qf.ShellIdentity.MITC4D_D
    raw = json.loads((ROOT / "examples/mitc4_shell_static.json").read_bytes())
    base = qf.FiniteElementModel.from_raw(nodes=raw["nodes"], elements=raw["elements"], materials=raw["materials"])
    assert (base.analysis.type, base.analysis.method, base.verification_profile) == (
        "linear_static",
        "direct",
        "engineering",
    )


@pytest.mark.parametrize("factor", [-3, 0.25, 2**40])
def test_trace_equation_conflict_is_independent_of_order_and_common_scale(factor):
    doc = document("QF-HCT3")
    terms = doc["trace_constraints"][0]["terms"]
    doc["trace_constraints"].append(
        {
            "terms": [dict(t, coefficient=t["coefficient"] * factor) for t in reversed(terms)],
            "value": 1.0,
        }
    )
    refuse(doc, "TRACE_CONFLICT")


@pytest.mark.parametrize(
    "filename,family,analysis",
    [
        ("mitc3_laminate_harmonic.json", "MITC3", "harmonic_response"),
        ("mitc4_laminate_static.json", "MITC4", "linear_static"),
    ],
)
def test_legacy_laminates_remain_on_their_own_reader(tmp_path, filename, family, analysis):
    path = ROOT / "examples" / filename
    raw = path.read_bytes()
    source = qf.load_model(path)
    assert source.analysis.type == analysis and all(e.type == family for e in source.elements)
    dest = tmp_path / "legacy.json"
    qf.save_model(source, dest)
    restored = qf.load_model(dest)
    assert restored.analysis == source.analysis and restored.elements == source.elements
    assert restored.materials == source.materials
    assert path.read_bytes() == raw
    with pytest.raises(qf.ExperimentalShellError, match="FORMAT"):
        qf.load_experimental_model(dest)
