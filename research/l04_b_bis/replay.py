"""Recover fields from archived and synthetic prescribed displacements, without solving."""

import argparse
import csv
from itertools import product
import json
from pathlib import Path
import platform
import shutil
import sys
import sysconfig
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from threadpoolctl import threadpool_info

import solveur
from solveur.api.public import load_model, save_result, save_result_csv, save_result_vtu
from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.model import ElementDefinition, FiniteElementModel
from solveur.core.results import SolveResult
from solveur.io.nonlinear_checkpoint import NpzNonlinearCheckpointStore
from solveur.mesh.validation import MeshReport
from solveur.post.stress import StressPostProcessor

# Isolated Python deliberately excludes the script directory from imports.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from authenticate import digest, public_inputs

A = (5 + 3 * np.sqrt(5)) / 20
B = (5 - np.sqrt(5)) / 20
HAMMER = np.array([np.where(np.eye(4)[index], A, B) for index in range(4)])
FPG5 = np.vstack((np.full(4, 0.25), np.full((4, 4), 1 / 6) + np.eye(4) / 3))
EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
TET_NODES = np.vstack((np.eye(4), [(np.eye(4)[i] + np.eye(4)[j]) / 2 for i, j in EDGES]))
HEX_CORNERS = np.array(((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)))
HEX_EDGES = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3),
             (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7))
HEX20_NODES = np.vstack((HEX_CORNERS, [(HEX_CORNERS[i] + HEX_CORNERS[j]) / 2 for i, j in HEX_EDGES]))
YOUNG = 2.1e9
SIZE = 0.1
STRAIN = 0.017
RIGID = np.array([0.03, -0.02, 0.04])


def canonical(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True, allow_nan=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def shape_p2(bary):
    corners = bary * (2 * bary - 1)
    edges = np.array([4 * bary[:, i] * bary[:, j] for i, j in EDGES]).T
    return np.hstack((corners, edges))


def diameter(coords):
    return float(np.max(np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=2)))


def without_positions(elements):
    return [{**element, "integration_points": [{k: v for k, v in point.items() if k != "coordinates"}
                                                for point in element["integration_points"]]}
            for element in elements]


def serialize(model, u, elements, dofs, output):
    result = SolveResult("ok", u, dofs, MeshReport("valid"), model.node_count, len(model.elements),
                         analysis=model.analysis.type, element_results=elements,
                         nodal_results=StressPostProcessor.nodal_results(model, elements))
    save_result(result, output / "result.json")
    serialized = json.loads((output / "result.json").read_bytes())
    assert canonical(serialized["element_results"]) == canonical(elements)
    tables = save_result_csv(result, output, model)
    with tables["element_results"].open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [int(row["element"]) for row in rows] == [cell["element"] for cell in elements]
    assert canonical([json.loads(row["integration_points"]) for row in rows]) == canonical(
        [cell["integration_points"] for cell in elements])
    with tables["nodal_displacements"].open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert np.array_equal([[float(row[key]) for key in ("x", "y", "z")] for row in rows], model.nodes)
    save_result_vtu(result, model, output / "result.vtu")
    grid = ElementTree.parse(output / "result.vtu").find(".//Piece")
    points = np.fromstring(grid.find("./Points/DataArray").text, sep=" ").reshape(-1, 3)
    displacement = np.fromstring(grid.find("./PointData/DataArray[@Name='Displacement']").text, sep=" ")
    np.testing.assert_allclose(points, model.nodes, atol=1e-14, rtol=0)
    np.testing.assert_allclose(displacement, u, atol=1e-14, rtol=0)
    assert grid.attrib["NumberOfPoints"] == str(model.node_count)
    assert grid.find(".//DataArray[@Name='IntegrationPoints']") is None
    serialized["element_results"] = without_positions(elements)
    return {
        "non_position_json_sha256": digest(canonical(serialized)),
        "nodal_csv_sha256": digest(tables["nodal_displacements"].read_bytes()),
        "vtu_sha256": digest((output / "result.vtu").read_bytes()),
    }


def recovered(model, u, output, states=None):
    output.mkdir()
    dofs = model.dof_manager()
    cells = StressPostProcessor().element_results(model, dofs, u, states)
    return cells, serialize(model, u, cells, dofs, output)


def compare_positions(cells, references, currents, scales, sites, limit, wrong, model):
    rows = []
    for element, reference, current, scale in zip(cells, references, currents, scales, strict=True):
        eid = element["element"]
        assert eid == len(rows) and element["type"].split("_")[0] == model.elements[eid].type
        points = element["integration_points"]
        assert [p["index"] for p in points] == list(range(len(sites)))
        coords = np.array([p["coordinates"] for p in points])
        error = np.max(np.abs(coords - reference), axis=1)
        if wrong:
            centroid = model.nodes[list(model.elements[eid].nodes)].mean(axis=0)
            assert np.array_equal(coords, np.broadcast_to(centroid, coords.shape))
            assert max(error) / scale > limit
        else:
            assert max(error) / scale <= limit, (eid, float(max(error) / scale))
        rows.append({"element": eid, "exported": coords.tolist(), "reference": reference.tolist(),
                     "current": current.tolist(), "diameter_m": scale,
                     "error_normalized": (error / scale).tolist(),
                     "max_current_difference_normalized": float(np.max(np.abs(coords - current)) / scale)})
    return rows


def replay_archive(members, output, criteria, historical):
    archive = json.loads(members["native/result.json"])
    readback = json.loads(members["native/readback.json"])
    (output / "MODEL.json").write_bytes(members["MODEL.json"])
    model = load_model(output / "MODEL.json")
    local_nodes = model.nodes[np.array([element.nodes for element in model.elements])]
    # The archived geometry is affine. The corner map is an independent
    # position oracle, checked against the ten-node P2 interpolation.
    reference = HAMMER @ local_nodes[:, :4]
    np.testing.assert_allclose(shape_p2(HAMMER) @ local_nodes, reference, atol=1e-16, rtol=0)
    scales = [diameter(nodes) for nodes in local_nodes]
    records = []
    terminal_deltas = []
    for saved in readback:
        step = saved["step"]
        checkpoint = output / saved["checkpoint"]
        checkpoint.write_bytes(members[f"native/{checkpoint.name}"])
        loaded = NpzNonlinearCheckpointStore().load(checkpoint, model=model, expected_dofs=81)
        state = loaded.accepted_state
        u = np.asarray(state.displacement)
        assert np.array_equal(u, saved["displacement"]) and loaded.completed_step == step
        assert state.load_factor == saved["p"]
        nodal_u = u.reshape(-1, 3)[np.array([element.nodes for element in model.elements])]
        current = shape_p2(HAMMER) @ (local_nodes + nodal_u)
        cells, hashes = recovered(model, u, output / f"step-{step}", state.material_state)
        positions = compare_positions(cells, reference, current, scales, HAMMER,
                                      criteria["position_normalized_max"], historical, model)
        assert all(point["location"] == "gauss" and point["barycentric"] == []
                   for cell in cells for point in cell["integration_points"])
        for cell, raw in zip(cells, saved["points"], strict=True):
            for point, archived in zip(cell["integration_points"], raw, strict=True):
                for name in ("index", "weight", "deformation_gradient", "det_f", "green_lagrange_strain",
                             "second_piola_stress", "cauchy_stress", "stress", "strain", "material_state"):
                    assert canonical(point[name]) == canonical(archived[name]), (step, cell["element"], name)
        if step == 4:
            archived_u = [row["dofs"][dof] for row in archive["displacements"] for dof in ("UX", "UY", "UZ")]
            assert np.array_equal(u, archived_u)
            old_cells = archive["element_results"]
            old_positions = [np.asarray([p["coordinates"] for p in cell["integration_points"]])
                             for cell in old_cells]
            assert len(old_cells) == 6 and all(len(p) == 4 for p in old_positions)
            historical_mm = float(np.max(np.abs(old_positions - reference)) * 1000)
            assert round(historical_mm, 2) == criteria["historical_max_component_error_mm_rounded_2dp"]
            if historical:
                assert canonical(cells) == canonical(old_cells)
            assert canonical(without_positions(cells)) == canonical(without_positions(old_cells))
            terminal_deltas = [float(np.max(np.abs(before - expected)) * 1000)
                               for before, expected in zip(old_positions, reference, strict=True)]
        records.append({"step": step, "factor": saved["p"], "positions": positions, "serialization": hashes,
                        "stress_strain_kinematics_and_weights_vs_archived_readback": "EXACT_JSON",
                        "archived_energy_j": saved["energy"]})
    return {"steps": records, "terminal_non_position_fields_vs_historical_json": "EXACT_JSON",
            "terminal_historical_max_mm_by_element": terminal_deltas}


def tet_geometry(param, curvature):
    r, s, t = param.T
    return SIZE * np.column_stack((r + curvature * r * s, s, t))


def tetra_case(curvature, permutation, rigid, rule):
    bary = HAMMER if rule == "hammer4" else FPG5
    param = TET_NODES[:, 1:]
    coords = tet_geometry(param, curvature)
    r, s, t = param.T
    u = np.column_stack((SIZE * r * (0.012 * r + 0.014 * s + 0.023 * t), 0 * r, 0 * r)) + rigid
    node_map = [*permutation]
    for i, j in EDGES:
        edge = {permutation[i], permutation[j]}
        node_map.append(4 + next(k for k, pair in enumerate(EDGES) if set(pair) == edge))
    global_bary = np.empty_like(bary)
    global_bary[:, permutation] = bary
    param_gp = global_bary[:, 1:]
    reference = tet_geometry(param_gp, curvature)
    current = shape_p2(bary) @ (coords + u)[node_map]
    r, s, t = param_gp.T
    jac_det = SIZE**3 * (1 + curvature * s)
    dx = (0.024 * r + 0.014 * s + 0.023 * t) / (1 + curvature * s)
    deformation = np.tile(np.eye(3), (len(bary), 1, 1))
    deformation[:, 0, :] += np.column_stack((dx, 0.014 * r - curvature * r * dx, 0.023 * r))
    return coords, u, node_map, bary, reference, current, jac_det, deformation


def field_oracle(points, deformation, criteria):
    green = (deformation.transpose(0, 2, 1) @ deformation - np.eye(3)) / 2
    pk2 = YOUNG * green
    jac = np.linalg.det(deformation)
    cauchy = (deformation @ pk2 @ deformation.transpose(0, 2, 1)) / jac[:, None, None]
    errors = {}
    for key, expected, scale, limit in (
        ("deformation_gradient", deformation, 1.0, criteria["analytic_deformation_absolute_max"]),
        ("det_f", jac, 1.0, criteria["analytic_deformation_absolute_max"]),
        ("green_lagrange_strain", green, 1.0, criteria["analytic_strain_absolute_max"]),
        ("second_piola_stress", pk2, YOUNG, criteria["analytic_stress_normalized_max"]),
        ("cauchy_stress", cauchy, YOUNG, criteria["analytic_stress_normalized_max"]),
    ):
        error = float(np.max(np.abs(np.asarray([p[key] for p in points]) - expected)) / scale)
        assert error <= limit, (key, error)
        errors[key] = error
    gap = float(np.min(np.diff(np.sort(pk2[:, 0, 0]))))
    return errors, gap


def fixture_model(name, coords, nodes, route, rule, formulation):
    parameters = {"kinematics": route}
    if name == "TET10":
        parameters["tet10_nonlinear_quadrature"] = rule
    if formulation:
        parameters["corotational_formulation"] = formulation
    material = {"type": "isotropic_3d", "E": YOUNG, "nu": 0.0}
    if formulation or route == "total_lagrangian_j2":
        material.update(type="von_mises_elastoplastic_3d", yield_stress=3.0e7, hardening_modulus=2.0e8)
    return FiniteElementModel(
        nodes=coords, elements=[ElementDefinition(name, tuple(nodes), "elastic")],
        materials={"elastic": material},
        analysis=AnalysisSettings(type="linear_static" if route == "small_strain" else "nonlinear_static",
                                  method="direct" if route == "small_strain" else "newton_raphson",
                                  parameters=parameters),
    )


def witness_cases(output, criteria, historical):
    cases = []
    identity = (0, 1, 2, 3)
    cyclic = (1, 2, 0, 3)
    for name, curvature, permutation, rigid, rule in (
        ("straight", 0.0, identity, np.zeros(3), "hammer4"),
        ("curved", 0.12, identity, np.zeros(3), "hammer4"),
        ("curved-permuted", 0.12, cyclic, np.zeros(3), "hammer4"),
        ("curved-permuted-translated", 0.12, cyclic, RIGID, "hammer4"),
        ("curved-permuted-fpg5", 0.12, cyclic, np.zeros(3), "code_aster_5"),
    ):
        coords, u, nodes, sites, reference, current, jac_det, deformation = tetra_case(curvature, permutation, rigid, rule)
        model = fixture_model("TET10", coords, nodes, "total_lagrangian", rule, None)
        cells, hashes = recovered(model, u.ravel(), output / name)
        positions = compare_positions(cells, [reference], [current], [diameter(coords)], sites,
                                      criteria["position_normalized_max"], historical, model)
        points = cells[0]["integration_points"]
        errors, gap = field_oracle(points, deformation, criteria)
        if rule == "hammer4":
            assert gap >= criteria["minimum_stvk_hammer4_pk2_xx_separation_pa"]
            expected_weights = jac_det / 24
        else:
            expected_weights = jac_det * np.array([-2 / 15, 3 / 40, 3 / 40, 3 / 40, 3 / 40])
        np.testing.assert_allclose([p["weight"] for p in points], expected_weights, atol=1e-16, rtol=0)
        cases.append({"id": name, "element_type": "TET10", "kinematics": "total_lagrangian", "rule": rule,
                      "nodes": nodes, "positions": positions, "serialization": hashes,
                      "minimum_reference_det_jacobian_m3": float(jac_det.min()),
                      "analytic_tensor_errors": errors, "min_pk2_xx_gap_pa": gap})
    return cases


def route_cases(output, criteria, historical):
    cases = []
    legacy = "legacy_corotational_j2/v1"
    corrected = "corrected_corotational_biot_j2/v1"
    tet_coords = SIZE * TET_NODES[:, 1:]
    gauss8 = np.array(list(product((-1 / np.sqrt(3), 1 / np.sqrt(3)), repeat=3)))
    gauss20 = np.array(list(product((np.sqrt(3 / 5), 0.0, -np.sqrt(3 / 5)), repeat=3)))
    shapes = (
        ("TET4", tet_coords[:4], np.full((1, 4), 0.25), SIZE * np.full((1, 3), 0.25)),
        ("TET10", tet_coords, HAMMER, SIZE * HAMMER[:, 1:]),
        ("HEX8", HEX_CORNERS * SIZE / 2, gauss8, gauss8 * SIZE / 2),
        ("HEX20", HEX20_NODES * SIZE / 2, gauss20, gauss20 * SIZE / 2),
    )
    for family, coords, sites, reference in shapes:
        affine_u = coords * np.array([STRAIN, 0.0, 0.0]) + RIGID
        current = reference * np.array([1 + STRAIN, 1, 1]) + RIGID
        for route, formulation in (("small_strain", None), ("total_lagrangian", None),
                                   ("total_lagrangian_j2", None), ("corotational_j2", legacy),
                                   ("corotational_j2", corrected)):
            # An extra exact rigid case checks positions under pure translation.
            rigid_only = family == "TET10" and formulation == corrected
            name = f"{family}-{route}" + (f"-{formulation.split('/')[0]}" if formulation else "")
            nodes = list(range(len(coords)))
            model = fixture_model(family, coords, nodes, route, "hammer4", formulation)
            u = np.broadcast_to(RIGID, coords.shape) if rigid_only else affine_u
            cells, hashes = recovered(model, u.ravel(), output / name)
            expected_current = reference + RIGID if rigid_only else current
            wrong = historical and family != "TET4" and route != "small_strain"
            positions = compare_positions(cells, [reference], [expected_current], [diameter(coords)], sites,
                                          criteria["position_normalized_max"], wrong, model)
            points = cells[0]["integration_points"]
            if rigid_only:
                assert np.max(np.abs([p["cauchy_stress"] for p in points])) < YOUNG * 1e-12
            if family == "TET4" and route == "small_strain":
                assert points[0]["location"] == "centroid"
            cases.append({"id": name, "element_type": family, "kinematics": route, "formulation": formulation,
                          "positions": positions, "serialization": hashes, "rigid_translation_only": rigid_only})
    return cases


def guard(frame, event, function):
    if event not in {"call", "c_call"}:
        return
    name = frame.f_code.co_name if event == "call" else getattr(function, "__name__", "")
    module = frame.f_globals.get("__name__", "")
    forbidden = {"solve_model", "assemble_internal_tangent", "assemble_system", "splu", "spilu", "spsolve", "factorized"}
    if name in forbidden or (name in {"toarray", "todense"} and module.startswith("scipy.sparse")):
        raise RuntimeError(f"Forbidden during prescribed recovery: {module}.{name}")


def installed_inventory(wheel):
    installed = Path(sysconfig.get_path("purelib")).resolve()
    assert Path(solveur.__file__).resolve() == installed / "solveur/__init__.py"
    assert sys.flags.isolated and sys.flags.dont_write_bytecode
    with ZipFile(wheel) as archive:
        members = {n for n in archive.namelist() if n.startswith(("solveur/", "qf_solver/")) and n.endswith(".py")}
        files = {path.relative_to(installed).as_posix()
                 for library in ("solveur", "qf_solver") for path in (installed / library).rglob("*.py")}
        assert members == files
        assert all((installed / name).read_bytes() == archive.read(name) for name in members)
    pools = threadpool_info()
    assert pools and all(pool["num_threads"] == 1 for pool in pools)
    return {"wheel_sha256": digest(wheel.read_bytes()), "modules_equal_to_wheel": len(members),
            "python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
            "threadpools": [{key: pool[key] for key in ("internal_api", "num_threads", "version")} for pool in pools]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("before", "after"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument('--terminal-exports', type=Path)
    args = parser.parse_args()
    csv.field_size_limit(2**20)
    criteria_bytes = Path(__file__).with_name("CRITERIA.json").read_bytes()
    criteria = json.loads(criteria_bytes)
    members = public_inputs(args.archive)
    inventory = installed_inventory(args.wheel)
    historical = args.phase == "before"
    with TemporaryDirectory(prefix="gauss-") as directory:
        output = Path(directory)
        sys.setprofile(guard)
        try:
            archived = replay_archive(members, output, criteria, historical)
            witnesses = witness_cases(output, criteria, historical)
            routes = route_cases(output, criteria, historical)
            if args.terminal_exports:
                args.terminal_exports.mkdir()
                for name in ('result.json', 'element_results.csv', 'nodal_displacements.csv', 'result.vtu'):
                    shutil.copyfile(output / 'step-4' / name, args.terminal_exports / name)
        finally:
            sys.setprofile(None)
    write_json(args.record, {"phase": args.phase, "inventory": inventory, "archive": archived,
                             "witnesses": witnesses, "recovery_routes": routes,
                             "criteria_sha256": digest(criteria_bytes)})


if __name__ == "__main__":
    main()
