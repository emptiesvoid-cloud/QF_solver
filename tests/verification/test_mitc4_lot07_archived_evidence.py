"""Read back the immutable lot-07 plate evidence, including its known failure.

These are deterministic checks of archived matrices, loads and states. They do
not import QF, assemble an FE system, solve a system or exercise a new solver
build. A passing test suite preserves both the bounded 20 mm benchmark result
and the failed algebraic acceptance of the fine 2 mm plate.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest
from scipy.sparse import load_npz


pytestmark = pytest.mark.numerical_unit

STUDY_NAME = "mitc4_static_030_sinus_t20_lot07"
DOFS = ("UX", "UY", "UZ", "RX", "RY", "RZ")
CASE_SPECS = {
    f"plate{mm}mm_{nx}x{ny}": (mm / 1000, nx, ny) for mm in (20, 2) for nx, ny in ((10, 8), (20, 16), (40, 32))
}
CASES = tuple(CASE_SPECS)
THIN_FINE = "plate2mm_40x32"
ALGEBRAIC_LIMIT = 1e-8
FINE_OBJECTIVES = {"center": 0.01, "UZ_L2": 0.01, "work": 0.02, "M_L2": 0.05, "Q_L2": 0.10}
EXPECTED_CENTER_UM = {
    "plate20mm_10x8": -0.03030333696835546,
    "plate20mm_20x16": -0.030507506401363717,
    "plate20mm_40x32": -0.03055787410727992,
    "plate2mm_10x8": -30.215221831688687,
    "plate2mm_20x16": -30.420050943963286,
    "plate2mm_40x32": -30.47058293055128,
}
EXPECTED_FINE_ERRORS = {
    "plate20mm_40x32": (
        0.0005471801586880418,
        0.001911026382089681,
        0.0018629158366920545,
        0.021160728218798552,
        0.02627385976659157,
    ),
    "plate2mm_40x32": (
        0.0005505399368059675,
        0.0019142970821807417,
        0.0018662711810207858,
        0.02116073090740332,
        0.02627386128742631,
    ),
}


def _read_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def _maxabs(values):
    return float(np.max(np.abs(values), initial=0.0))


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _nodal(vector, mapping, node_count):
    nodal = np.zeros((node_count, 6), dtype=float)
    nodal[mapping[:, 0], mapping[:, 1]] = vector
    return nodal


def _wrench(xyz, forces_and_couples):
    return np.array(
        [
            forces_and_couples[:, :3].sum(axis=0),
            (np.cross(xyz, forces_and_couples[:, :3]) + forces_and_couples[:, 3:]).sum(axis=0),
        ]
    )


@pytest.fixture(scope="module")
def study_root():
    root = Path(__file__).resolve().parents[2] / "qualification" / "studies" / STUDY_NAME
    assert root.is_dir(), f"The committed lot-07 study is missing: {root}"
    assert (root / "fixtures").is_dir()
    return root


@pytest.fixture(scope="module")
def archived_cases(study_root):
    """Load each captured state once; no assembly or solution is performed."""
    root = study_root / "fixtures"
    result = {}
    for case in CASES:
        run = root / "runs" / case
        detail = root / "details" / case
        result[case] = {
            "root": root,
            "model": json.loads((root / "inputs" / case / "model.json").read_text(encoding="utf-8")),
            "loads": _read_npz(root / "inputs" / case / "loads.npz"),
            "input": _read_npz(run / "native-input.npz"),
            "state": _read_npz(run / "native-displacements.npz"),
            "intermediate": _read_npz(run / "linear-intermediate.npz"),
            "K": load_npz(run / "stiffness.npz").tocsr(),
            "Kr": load_npz(run / "reduced-stiffness.npz").tocsr(),
            "summary": json.loads((detail / "field-summary.json").read_text(encoding="utf-8")),
        }
    return result


@pytest.fixture(scope="module")
def independent_reports(study_root):
    """Import only the explicit, independent readback script and cache six reports.

    Compilation of the supplied text avoids creating bytecode in the evidence
    directory. The CLI main is not called, and check_one does not write outputs.
    The import check documents independence; it is not a security sandbox.
    """
    script = study_root / "scripts" / "recompute_plates.py"
    source = script.read_text(encoding="utf-8")
    imports = set()
    for node in ast.walk(ast.parse(source, filename=str(script))):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert not imports.intersection({"qf_solver", "solveur", "mitc4"})
    module = ModuleType("lot07_independent_archived_plate_readback")
    module.__file__ = str(script)
    exec(compile(source, str(script), "exec"), module.__dict__)
    module.ROOT = study_root / "fixtures"
    module.OUT = None
    assert callable(module.check_one)
    return {case: module.check_one(case) for case in CASES}


@pytest.fixture(scope="module")
def algebraic_metrics(archived_cases):
    """Recalculate K*u-f and constrained reactions from the captured operands."""
    result = {}
    # Plate mandate: Lc=max(a,b)=1 m; F0 is the sinusoidal force magnitude.
    length = 1.0
    force_scale = abs(4 * (-1.0) * 1.0 * 0.8 / np.pi**2)
    for case, data in archived_cases.items():
        inp = data["input"]
        u = data["state"]["u"]
        mapping, free, fixed = inp["mapping"], inp["free"], inp["fixed"]
        action = data["K"] @ u
        residual = action - inp["f"]
        scaling = np.where(mapping[:, 1] < 3, 1.0, 1.0 / length)
        denominator = max(_maxabs((scaling * action)[free]), _maxabs((scaling * inp["f"])[free]))
        assert 0.0 < denominator < 1.0  # There is deliberately no 1 N floor.
        eta = _maxabs((scaling * residual)[free]) / denominator
        reactions = np.zeros_like(residual)
        reactions[fixed] = residual[fixed]
        applied = _wrench(inp["xyz"], _nodal(inp["f"], mapping, len(inp["xyz"])))
        reaction = _wrench(inp["xyz"], _nodal(reactions, mapping, len(inp["xyz"])))
        defect = applied + reaction
        result[case] = {
            "residual": eta,
            "denominator_N": denominator,
            "force_balance": _maxabs(defect[0]) / force_scale,
            "moment_balance": _maxabs(defect[1]) / (length * force_scale),
            "applied_wrench": applied,
        }
    return result


@pytest.mark.parametrize("case", CASES)
def test_archived_payload_hashes_are_consistent(case, archived_cases):
    data = archived_cases[case]
    root = data["root"]
    sources = data["summary"]["source_files_sha256"]
    paths = {
        "input": root / "inputs" / case / "model.json",
        "native-input.npz": root / "runs" / case / "native-input.npz",
        "native-displacements.npz": root / "runs" / case / "native-displacements.npz",
        "stiffness.npz": root / "runs" / case / "stiffness.npz",
    }
    for key, path in paths.items():
        assert _sha256(path) == sources[key], (case, key)
    assert _sha256(root / "details" / case / "element-fields.npz") == data["summary"]["element_fields_sha256"]


@pytest.mark.parametrize("case", CASES)
def test_archived_partition_supports_and_native_reduction(case, archived_cases):
    data = archived_cases[case]
    inp, model, state = data["input"], data["model"], data["state"]
    xyz, mapping = inp["xyz"], inp["mapping"]
    fixed, free = inp["fixed"], inp["free"]
    u, f = state["u"], inp["f"]
    thickness, nx, ny = CASE_SPECS[case]
    node_count = (nx + 1) * (ny + 1)
    assert xyz.shape == (node_count, 3)
    assert mapping.shape == (6 * node_count, 2)
    assert u.shape == f.shape == (6 * node_count,)
    assert np.isfinite(u).all() and np.isfinite(f).all()
    np.testing.assert_array_equal(np.sort(mapping[:, 0] * 6 + mapping[:, 1]), np.arange(u.size))
    np.testing.assert_array_equal(np.sort(np.r_[fixed, free]), np.arange(u.size))
    np.testing.assert_array_equal(inp["dof_names"], DOFS)
    np.testing.assert_array_equal(xyz, np.asarray(model["nodes"]))
    np.testing.assert_array_equal(inp["cells"], [element["nodes"] for element in model["elements"]])
    assert inp["cells"].shape == (nx * ny, 4)
    assert model["materials"]["shell"]["t"] == thickness

    expected_supports = set()
    for node, (x, y, z) in enumerate(xyz):
        assert z == 0.0
        on_x = abs(x) < 1e-14 or abs(x - 1.0) < 1e-14
        on_y = abs(y) < 1e-14 or abs(y - 0.8) < 1e-14
        if on_x or on_y:
            expected_supports.add((node, 2))
        if on_x:
            expected_supports.add((node, 3))
        if on_y:
            expected_supports.add((node, 4))
        if abs(x) < 1e-14 and abs(y) < 1e-14:
            expected_supports.update(((node, 0), (node, 1)))
        if abs(x - 1.0) < 1e-14 and abs(y) < 1e-14:
            expected_supports.add((node, 1))
    declared = {(entry["node"], DOFS.index(dof)) for entry in model["fixed_dofs"] for dof in entry["dofs"]}
    actual = {tuple(pair) for pair in mapping[fixed]}
    assert actual == declared == expected_supports
    assert actual == {tuple(pair) for pair in data["loads"]["fixed"]}
    assert all(component != 5 for _, component in actual)
    assert _maxabs(inp["fixed_values"]) == _maxabs(inp["offset"]) == _maxabs(u[fixed]) == 0.0

    assert data["K"].shape == (u.size, u.size)
    assert data["Kr"].shape == (free.size, free.size)
    kff = data["K"][free][:, free]
    expected_reduced = (0.5 * (kff + kff.T)).tocsr()
    assert _maxabs((data["Kr"] - expected_reduced).data) == 0.0
    np.testing.assert_array_equal(inp["fr"], f[free])
    np.testing.assert_array_equal(u[free], data["intermediate"]["ur"])
    np.testing.assert_array_equal(u, state["u_nodes"][mapping[:, 0], mapping[:, 1]])
    np.testing.assert_array_equal(_nodal(f, mapping, node_count), data["loads"]["f"])


@pytest.mark.parametrize("case", CASES)
def test_archived_algebraic_verdicts_preserve_the_known_failure(case, algebraic_metrics, independent_reports):
    values = algebraic_metrics[case]
    if case == THIN_FINE:
        assert values["residual"] > ALGEBRAIC_LIMIT
    else:
        assert values["residual"] <= ALGEBRAIC_LIMIT
    assert values["force_balance"] <= ALGEBRAIC_LIMIT
    assert values["moment_balance"] <= ALGEBRAIC_LIMIT
    # Energy is recovered independently from element kinematics, not fTu/2.
    assert independent_reports[case]["observed"]["energy_identity_relative"] <= ALGEBRAIC_LIMIT
    force_z = -4 * 0.8 / np.pi**2
    exact_wrench = [[0.0, 0.0, force_z], [0.4 * force_z, -0.5 * force_z, 0.0]]
    np.testing.assert_allclose(values["applied_wrench"], exact_wrench, rtol=2e-14, atol=2e-15)


@pytest.mark.parametrize("case", CASES)
def test_archived_analytic_errors_and_prospective_scope(case, independent_reports):
    report = independent_reports[case]
    thickness, nx, _ = CASE_SPECS[case]
    exact_center = -3.0574603923906835e-8 if thickness == 0.02 else -3.048736744389723e-5
    np.testing.assert_allclose(report["exact"]["center_m"], exact_center, rtol=2e-14, atol=0.0)
    np.testing.assert_allclose(report["observed"]["center_um"], EXPECTED_CENTER_UM[case], rtol=1e-12, atol=0.0)
    assert report["RZ_fixed_count"] == 0
    assert report["UX_UY_RZ_absmax"] == 0.0
    assert report["load_check"]["native_vs_closed_form"] <= 1e-12
    assert report["load_check"]["archived_f5_vs_f7"] <= 1e-12
    assert max(report["quadrature_relative_L2_change"].values()) <= 1e-10
    assert max(report["exact_norm_relative_errors"].values()) <= 1e-12
    assert abs(report["observed"]["work_integral_minus_nodal_relative"]) <= 1e-12
    assert report["quadrature9"]["N_L2_absolute_N"] == 0.0

    objectives = report["objectives_isolated"]
    assert set(objectives) == set(FINE_OBJECTIVES)
    if nx == 40:
        actual = []
        for name, threshold in FINE_OBJECTIVES.items():
            assert objectives[name]["threshold"] == threshold
            assert objectives[name]["value"] <= threshold
            assert objectives[name]["status"] == "PASS"
            actual.append(objectives[name]["value"])
        # Frozen numeric readback values, not newly introduced mechanical goals.
        np.testing.assert_allclose(actual, EXPECTED_FINE_ERRORS[case], rtol=1e-9, atol=1e-13)
    else:
        assert all(item["threshold"] is None for item in objectives.values())
        assert all(item["status"] == "DESCRIPTIVE_NO_THRESHOLD" for item in objectives.values())


def test_archived_20mm_three_level_refinement_is_monotone(independent_reports, algebraic_metrics):
    cases = ("plate20mm_10x8", "plate20mm_20x16", "plate20mm_40x32")
    for case in cases:
        assert algebraic_metrics[case]["residual"] <= ALGEBRAIC_LIMIT
    for name in FINE_OBJECTIVES:
        errors = [independent_reports[case]["objectives_isolated"][name]["value"] for case in cases]
        assert errors[0] > errors[1] > errors[2] > 0.0
    # These are descriptive archived rates, not new acceptance criteria.
    expected_rates = {
        "UZ_L2": (1.9903412823, 1.9975860281),
        "M_L2": (1.0079422723, 1.0019923717),
        "Q_L2": (0.9995998206, 0.9998891068),
    }
    for name, expected in expected_rates.items():
        errors = np.array([independent_reports[case]["objectives_isolated"][name]["value"] for case in cases])
        np.testing.assert_allclose(np.log2(errors[:-1] / errors[1:]), expected, rtol=1e-8, atol=1e-10)


def test_archived_fine_2mm_precision_pass_does_not_override_residual_fail(independent_reports, algebraic_metrics):
    objectives = independent_reports[THIN_FINE]["objectives_isolated"]
    assert all(item["status"] == "PASS" for item in objectives.values())
    assert all(objectives[name]["value"] <= threshold for name, threshold in FINE_OBJECTIVES.items())
    assert algebraic_metrics[THIN_FINE]["residual"] > ALGEBRAIC_LIMIT


def test_public_manifest_binds_all_selected_original_files(study_root):
    manifest = json.loads((study_root / "selected-fixtures-manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_archive_sha256"] == "8afdfeee93e97d22daea92ae0a51b20190932af777c6991479edc9141c3778e6"
    entries = manifest["files"]
    selected = {entry["path"] for entry in entries}
    actual = {p.relative_to(study_root).as_posix() for p in (study_root / "fixtures").rglob("*") if p.is_file()}
    assert len(entries) == len(selected) == 54
    assert selected == actual
    for entry in entries:
        path = study_root / entry["path"]
        assert path.stat().st_size == entry["size_bytes"]
        assert _sha256(path) == entry["sha256"]


def test_public_decision_preserves_the_scope_and_four_failures(study_root, independent_reports, algebraic_metrics):
    record = json.loads((study_root / "bounded-evidence.json").read_text(encoding="utf-8"))
    assert record["runtime_promotion"] is False
    assert record["native_route"] == "EXPERIMENTAL_ROUTE"
    assert record["native_public_verdict"] == "WARNING"
    assert record["scope"]["thickness_m"] == 0.02
    assert record["scope"]["precision_objectives_mesh"] == [40, 32]
    assert {v["case"] for v in record["accepted_models"]} == {"plate20mm_10x8", "plate20mm_20x16", "plate20mm_40x32"}
    for model in record["accepted_models"]:
        assert _sha256(study_root / "fixtures" / "inputs" / model["case"] / "model.json") == model["input_json_sha256"]
    failures = {v["case"]: v for v in record["retained_failures"]}
    assert set(failures) == {"roof20", "roof60", "roof80", THIN_FINE}
    assert all(v["value"] > v["limit"] for v in failures.values())
    np.testing.assert_allclose(failures[THIN_FINE]["value"], algebraic_metrics[THIN_FINE]["residual"], rtol=1e-12)
    for row in record["plate_metrics"]:
        if row["fine_precision_objectives_applicable"]:
            expected_acceptance = row["case"] == "plate20mm_40x32"
            assert row["joint_fine_acceptance"] is expected_acceptance
        else:
            assert row["joint_fine_acceptance"] is None
        for name in FINE_OBJECTIVES:
            np.testing.assert_allclose(
                row["precision_objectives"][name]["value"],
                independent_reports[row["case"]]["objectives_isolated"][name]["value"],
                rtol=1e-9,
                atol=1e-13,
            )
