"""Fixed-state regressions for the public real shell result path."""

import copy
import csv
import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from solveur.api.public import save_result, save_result_csv, save_result_vtu
from solveur.core.model import FiniteElementModel
from solveur.core.results import SolveResult
from solveur.mesh.validation import MeshReport
from solveur.post.shell_results import average_contributions
from solveur.post.stress import StressPostProcessor

ISO = {"type": "shell_isotropic", "E": 2e8, "nu": 0.3, "t": 0.02}
LAM = {
    "type": "shell_laminate",
    "reference_direction": [1.0, 0.0, 0.0],
    "plies": [
        {
            "name": "outer",
            "E1": 135e9,
            "E2": 10e9,
            "nu12": 0.3,
            "G12": 5e9,
            "G13": 4.5e9,
            "G23": 3.8e9,
            "density": 1600.0,
            "thickness": 0.01,
            "angle_deg": 27.0,
        },
    ],
}
EPS = np.array([0.002, -0.003, 0.005])
CURV = np.array([0.2, 0.3, 0.1])
RTOL = 1e-12
VTU_TEXT_RTOL = 5e-12
FIELDS = ("membrane_strain", "curvature", "shear_strain")


def turn(angle):
    c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def patch(family="MITC4", condition="compatible", rotation=None, permute=False, lam=False, membrane=False):
    first = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    if family == "MITC3":
        first = first[[0, 1, 3]]
    right = first @ turn(45).T
    left = first @ turn(90 if condition != "aligned" else 45).T
    if condition == "fold":
        left[:, [1, 2]] = left[:, [2, 1]]
    elif condition == "warped":
        left[2, 2] += 0.02
    elif condition == "opposite":
        left = left[[0, *reversed(range(1, len(left)))]]
    other = "MITC3" if condition == "family" else family
    if other != family:
        left = left[[0, 1, 3]]
    second = [0, *range(len(right), len(right) + len(left) - 1)]
    elements = [{"type": family, "nodes": list(range(len(right))), "material": "skin"}]
    if condition != "single":
        elements.append({"type": other, "nodes": second, "material": "thick" if condition == "section" else "skin"})
    points = right if condition == "single" else np.concatenate([right, left[1:]])
    solid = {"type": "isotropic_3d", "E": 2e8, "nu": 0.3}
    if condition == "solid":
        elements.append({"type": "TET4", "nodes": [0, *range(len(points), len(points) + 3)], "material": "solid"})
        points = np.vstack([points, np.eye(3)])
    if condition == "solids-only":
        points = np.vstack([np.zeros((1, 3)), np.eye(3)])
        elements = [{"type": "TET4", "nodes": [0, 1, 2, 3], "material": "solid"}]
    if condition == "beam-only":
        points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
        elements = [{"type": "BEAM2", "nodes": [0, 1], "material": "beam"}]
    materials = {
        "skin": copy.deepcopy(LAM if lam else ISO),
        "thick": {**ISO, "t": 0.03},
        "solid": solid,
        "beam": {"type": "beam_isotropic", "E": 2e8, "nu": 0.3, "A": 0.01, "Iy": 1e-5, "Iz": 2e-5, "J": 1e-5},
    }
    if condition == "local-layup":
        materials["skin"].pop("reference_direction")
    global_rotation = np.eye(3) if rotation is None else rotation
    if rotation is not None and lam:
        materials["skin"]["reference_direction"] = global_rotation[:, 0].tolist()
    global_points = points @ global_rotation.T
    if rotation is not None:
        global_points += [1.25, -2.0, 0.375]
    if permute:
        order = np.arange(len(points))[::-1]
        inverse = np.argsort(order)
        for e in elements:
            e["nodes"] = inverse[e["nodes"]].tolist()
        points, global_points = points[order], global_points[order]
        elements.reverse()
        common_node = int(inverse[0])
    else:
        common_node = 0
    model = FiniteElementModel.from_raw(nodes=global_points.tolist(), elements=elements, materials=materials)
    dofs = model.dof_manager()
    u = np.zeros(dofs.ndof)
    for node, (x, y, _) in enumerate(points):
        linear = [EPS[0] * x + EPS[2] * y, EPS[1] * y, 0.0 if membrane else 0.4 * x - 0.6 * y]
        spin = [0.0, 0.0, -0.5 * EPS[2]] if membrane else [0.15 * x - 0.3 * y + 0.12, 0.2 * x + 0.25 * y - 0.35, 0.0]
        for k, v in zip(("UX", "UY", "UZ", "RX", "RY", "RZ"), [*global_rotation @ linear, *global_rotation @ spin]):
            if dofs.has(node, k):
                u[dofs.index(node, k)] = v
    post = StressPostProcessor()
    erows = post.element_results(model, dofs, u)
    return model, dofs, u, erows, common_node


def common(rows, node):
    return next(row for row in rows if row["node"] == node)


def reexpress(values, frame, field):
    if field == "shear_strain":
        return values @ frame[:2]
    xx, yy, xy = values
    return frame[:2].T @ np.array([[xx, xy / 2], [xy / 2, yy]]) @ frame[:2]


def assert_relative(got, expected):
    np.testing.assert_allclose(got, expected, rtol=0.0, atol=RTOL * np.max(np.abs(expected)))


@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_rotated_engineering_fields(family):
    model, _, _, elements, node = patch(family)
    before = copy.deepcopy(elements)
    row = common(StressPostProcessor.nodal_results(model, elements), node)
    assert_relative(row["membrane_strain"], EPS)
    assert row["shell_recovery"]["axes"] == np.eye(3).tolist()
    for field in ("curvature", "shear_strain"):
        independent = np.mean([reexpress(e[field], np.asarray(e["local_frame"]), field) for e in elements], axis=0)
        assert np.linalg.norm(independent) > 1e-3
        assert_relative(reexpress(row[field], np.eye(3), field), independent)
    if family == "MITC4":
        assert_relative(row["curvature"], CURV)
    assert elements == before
    for side in ("top", "bottom"):
        key = f"shell_{side}_von_mises"
        assert row[key] == np.mean([common(e["nodal_results"], node)[key] for e in elements])


@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_rotated_translated_and_renumbered_patch(family):
    base = patch(family, membrane=True)
    reference = common(StressPostProcessor.nodal_results(base[0], base[3]), base[4])
    axis = np.array([0.6, 0.8, 0.0])
    angle = np.deg2rad(28.0)
    skew = np.cross(axis, -np.eye(3))
    rotation = np.eye(3) + np.sin(angle) * skew + (1.0 - np.cos(angle)) * (skew @ skew)
    m, _, _, erows, node = patch(family, rotation=rotation, permute=True, membrane=True)
    observed = common(StressPostProcessor.nodal_results(m, erows), node)
    expected = reexpress(reference["membrane_strain"], np.eye(3), "membrane_strain")
    world = reexpress(observed["membrane_strain"], np.asarray(observed["shell_recovery"]["axes"]), "membrane_strain")
    assert_relative(rotation.T @ world @ rotation, expected)
    m, _, _, erows, node = patch(family, permute=True, membrane=True)
    reordered = common(StressPostProcessor.nodal_results(m, erows), node)
    assert reordered["shell_recovery"]["axes"] == reference["shell_recovery"]["axes"]
    assert_relative(reordered["membrane_strain"], reference["membrane_strain"])


@pytest.mark.parametrize("condition", ["single", "aligned"])
def test_single_or_aligned_contributions(condition):
    m, _, _, e, node = patch(condition=condition)
    row = common(StressPostProcessor.nodal_results(m, e), node)
    assert_relative(row["membrane_strain"], EPS)
    assert row["shell_recovery"]["contributing_element_count"] == len(e)


@pytest.mark.parametrize(
    ("condition", "status"),
    [
        ("opposite", "opposed_normals"),
        ("fold", "non_coplanar"),
        ("warped", "non_coplanar"),
        ("section", "incompatible_sections"),
        ("family", "incompatible_families"),
        ("missing", "missing_or_invalid_frame"),
        ("local-layup", "incompatible_material_axes"),
    ],
)
def test_undefined_shell_average(condition, status):
    m, _, _, e, node = patch(condition=condition, lam=condition == "local-layup")
    if condition == "missing":
        e[0].pop("local_frame")
    saved = copy.deepcopy(e)
    row = common(StressPostProcessor.nodal_results(m, e), node)
    assert row["shell_recovery"]["status"] == status
    assert not (set(FIELDS) | {"shell_top_von_mises", "shell_bottom_von_mises"}) & row.keys()
    assert e == saved


@pytest.mark.parametrize("condition", ["solids-only", "beam-only", "solid"])
def test_non_shell_outputs(condition):
    m, _, _, e, node = patch(condition=condition)
    group = [
        r for el in e if el["type"] not in {"MITC3", "MITC4"} for r in el.get("nodal_results", []) if r["node"] == node
    ]
    before = copy.deepcopy(e)
    got = StressPostProcessor.nodal_results(m, e)
    if group:
        row = dict(common(got, node))
        if condition == "solid":
            assert row.pop("shell_recovery")["status"] == "mixed_shell_and_non_shell"
        assert {k: v for k, v in row.items() if k not in ("x", "y", "z")} == average_contributions(node, group)
    else:
        assert condition == "beam-only" and got == [] and e[0]["type"] == "BEAM2"
    assert e == before


def test_laminate_keeps_material_axis_results():
    m, _, _, elements, node = patch(lam=True)
    frozen = copy.deepcopy(elements)
    assert any(not np.allclose(p["stress"], p["material_stress"]) for el in elements for p in el["ply_results"])
    assert_relative(common(StressPostProcessor.nodal_results(m, elements), node)["membrane_strain"], EPS)
    assert elements == frozen


def test_public_export_of_available_and_undefined_shell_fields(tmp_path):
    model, dofs, u, elements, node = patch(condition="section")
    rows = StressPostProcessor.nodal_results(model, elements)
    result = SolveResult(
        "PASS",
        u,
        dofs,
        MeshReport("PASS"),
        model.node_count,
        len(elements),
        element_results=elements,
        nodal_results=rows,
    )
    save_result(result, tmp_path / "result.json")
    csv_paths = save_result_csv(result, tmp_path / "csv", model)
    save_result_vtu(result, model, tmp_path / "result.vtu")
    data = json.loads((tmp_path / "result.json").read_bytes())
    with csv_paths["nodal_results"].open(newline="", encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    assert data["element_results"] == elements and data["nodal_results"] == rows
    assert csv_rows[node]["shell_recovery_status"] == "incompatible_sections"
    assert csv_rows[node]["membrane_strain_0"] == ""
    assert csv_rows[1]["shell_recovery_status"] == "defined"
    assert json.loads(csv_rows[1]["shell_recovery_axes"]) == np.eye(3).tolist()
    assert csv_rows[1]["shell_recovery_shear_convention_membrane_strain"] == "engineering"
    assert_relative([float(csv_rows[1][f"membrane_strain_{k}"]) for k in range(3)], EPS)
    tree = ET.parse(tmp_path / "result.vtu")
    point = {x.attrib["Name"]: np.fromstring(x.text, sep=" ") for x in tree.findall(".//PointData/DataArray")}
    cell = {x.attrib["Name"]: np.fromstring(x.text, sep=" ") for x in tree.findall(".//CellData/DataArray")}
    assert point["HasShellTopNodalVonMises"][node] == 0
    assert point["HasShellTopNodalVonMises"][1] == 1
    assert point["ShellTopNodalVonMises"][node] == 0.0
    np.testing.assert_allclose(
        point["ShellTopNodalVonMises"][1], rows[1]["shell_top_von_mises"], atol=0.0, rtol=VTU_TEXT_RTOL
    )
    assert np.array_equal(cell["HasShellTopVonMises"], [1, 1])
    zero = copy.copy(result)
    object.__setattr__(zero, "nodal_results", [{"node": 0, "shell_top_von_mises": 0.0}])
    save_result_vtu(zero, model, tmp_path / "zero.vtu")
    values = {
        x.attrib["Name"]: np.fromstring(x.text, sep=" ")
        for x in ET.parse(tmp_path / "zero.vtu").findall(".//PointData/DataArray")
    }
    assert np.array_equal(values["HasShellTopNodalVonMises"][:2], [1, 0])
    assert np.array_equal(values["ShellTopNodalVonMises"][:2], [0.0, 0.0])
