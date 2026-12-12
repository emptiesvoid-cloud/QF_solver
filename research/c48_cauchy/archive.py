"""Read the sealed inputs of the three imposed-state captures. Never invoke their producers."""

from __future__ import annotations

import csv
import hashlib
import json
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from reconstruction import EDGES, YOUNG, integers, transpose

EVIDENCE = Path("C:/qf_solids030_evidence")
V8 = EVIDENCE / "c48-relative-jacobian-wheel-luna"
V6 = EVIDENCE / "c48-public-gauss-luna-retry1"
V3 = EVIDENCE / "c48-degree4-wheel-luna"
CAPTURE = Path("E:/QF-C48-Relative-Jacobian-Capture")
PROJECT = Path("E:/QFC24Independent3D")
SOURCE = PROJECT / "research/c24_independent_3d"
RUN = PROJECT / ".codex/development-runs/c24-dolfinx-c48x4x4-degree4-p15-r1"
PROTOCOL_SHA = "f14ce4d22dd84d409e8445cc696d37ab771c55006db0f6fb698e600086c96a82"
REDUCTION_SHA = "71c4d956ac107280c8e43fe596b28e3796b426290e6bca801ead3d0d3eca3e31"
ADDENDUM_SHA = "fc997bab5a49c21761817fd73b496d2786344592556adf53ca5243a519d83188"
NAMES = ("deformation_gradient", "green_lagrange_strain", "second_piola_stress_Pa", "det_F", "cauchy_stress_Pa")
STEPS = (1, 12, 471)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def arrays(path):
    with np.load(path, allow_pickle=False) as data:
        result = dict(data)
    require(all(np.isfinite(v).all() for v in result.values()), f"nonfinite data in {path}")
    return result


def same_bits(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def verify_files():
    protocol_path = V8 / "protocol-v5.json"
    reduction_path = V8 / "postprocess-protocol-v1.json"
    require(sha(protocol_path) == PROTOCOL_SHA and sha(reduction_path) == REDUCTION_SHA, "changed C48 protocols")
    protocol, reduction = read(protocol_path), read(reduction_path)
    for spec in (protocol, reduction):
        for name, digest in spec["inputs_sha256"].items():
            require(sha(Path(name)) == digest, f"sealed input changed: {name}")
    require(
        sha(V8 / "relative_jacobian_v8_replay.py") == protocol["script_sha256"]
        and sha(V8 / "run_once.ps1") == protocol["launcher_sha256"],
        "producer SHA",
    )
    preflight = read(V8 / "preflight-v5.json")
    observation = read(V8 / "run-v8-v5-observation.json")
    require(
        preflight["protocol_sha256"] == PROTOCOL_SHA
        and preflight["criteria"] == protocol["criteria"]
        and observation["wheel_sha256"] == protocol["v8_wheel_sha256"]
        and observation["exit_code"] == 1
        and observation["retries"] == 0
        and "KeyError: 'field_differences'" in (V8 / "run-v8-v5.stderr.log").read_text(),
        "initial writer failure / wheel identity",
    )
    receipt = read(Path(protocol["install_receipt_path"]))
    module = "solveur/elements/solid/total_lagrangian_j2.py"
    with ZipFile(protocol["v8_wheel_path"]) as wheel:
        kernel_sha = hashlib.sha256(wheel.read(module)).hexdigest()
    require(
        kernel_sha
        == next(v["sha256"] for k, v in receipt["owned_files"].items() if Path(k).name == "total_lagrangian_j2.py"),
        "wheel kernel",
    )
    contract = read(SOURCE / "solve-c48x4x4-degree4-contract.json")
    manifest = read(RUN / "manifest.json")
    ledger = read(RUN / "attempt.json")
    require(
        sha(RUN / "manifest.json") == ledger["manifest_sha256"]
        and sha(RUN / "preflight.json") == manifest["preflight_sha256"]
        and read(RUN / "preflight.json")["files"] == manifest["files"]
        and contract["scope"] == ledger["scope"] == manifest["scope"]
        and ledger["status"] == "CONSUMED"
        and ledger["archive"] == "COMPLETE"
        and ledger["newton"] == "CONVERGED"
        and ledger["accepted"] == contract["increments"] == 471
        and ledger["last_p"] == contract["target_p"] == 1.5,
        "DOLFINx identity",
    )
    drift = {}
    for name, expected in manifest["files"].items():
        actual = sha(PROJECT / name)
        if actual != expected:
            drift[name] = dict(expected=expected, observed=actual)
    # These three current files are not used in any computation here.
    known = {
        "development_autonomous_policy.json",
        "scripts/development_autonomous.py",
        "research/c24_independent_3d/solve_c24.py",
    }
    require(drift.keys() <= known, f"unexpected source drift: {drift}")
    with (PROJECT / contract["load_schedule"]).open(encoding="utf-8-sig", newline="") as f:
        schedule = list(csv.DictReader(f))
    require(len(schedule) == 472 and float(schedule[0]["p"]) == 0, "load schedule")
    candidate = EVIDENCE / "c48-load-path-luna/c48x4x4-stvk-basix-degree4-loadpath-candidate.nonexecutable.json"
    require(
        sha(candidate) == "5d5003f838c6da94aa0bdb5c60b4c3157b5646b04eea992a9925d0f9e1a442a5", "candidate load path SHA"
    )
    same_model = read(candidate)
    factors = same_model["analysis"]["parameters"].pop("load_path")
    require(same_model == read(Path(protocol["model_path"])) and len(factors) == 471, "candidate model")
    with (EVIDENCE / "c48-newton-controls-luna/control-audit.csv").open(encoding="utf-8-sig") as f:
        controls = list(csv.DictReader(f))
    require(len(controls) == 471, "historical control count")
    precision = candidate.with_name("load-path-precision.json")
    require(
        sha(precision) == "7de265a8342e06382cf399393d3a43ebb4cadf0ac18be724f86509677d7f3e6e", "common-curve p strings"
    )
    p_strings = read(precision)["common_curve_p_source_strings"]
    factor_diffs = []
    journals = {}
    for k in range(1, 472):
        journal = read(RUN / f"capture/increment-{k:04d}.json")
        name = f"state-{k:04d}.npz"
        require(
            journal["scope"] == contract["scope"]
            and journal["nodeid"] == contract["nodeid"]
            and journal["status"] == "ACCEPTED"
            and journal["increment"] == k
            and int(schedule[k]["global_step"]) > int(schedule[k - 1]["global_step"])
            and journal["p"] == float(schedule[k]["p"]) > float(schedule[k - 1]["p"])
            and journal["tol_N"]
            == max(contract["absolute_floor_N"], contract["relative_tolerance"] * journal["load_norm_N"])
            and journal["state_file"] == name
            and sha(RUN / "capture" / name) == journal["sha256"],
            f"journal, load or state SHA at {k}",
        )
        # Candidate normalizes the source decimal, before conversion to binary64.
        require(
            controls[k - 1]["state_sha256"] == journal["sha256"]
            and float(p_strings[k - 1]) == journal["p"]
            and factors[k - 1] == float(Fraction(p_strings[k - 1]) * 2 / 3) == float(controls[k - 1]["qf_load_factor"]),
            f"historical control SHA or factor {k}",
        )
        if factors[k - 1] != journal["p"] / 1.5:
            factor_diffs.append(k)
        if k in STEPS:
            journals[k] = journal
    require(
        protocol["states"]
        == [dict(step=k, p=journals[k]["p"], historical_tolerance_N=journals[k]["tol_N"]) for k in STEPS],
        "protocol states",
    )
    require(protocol["terminal_reference_sigma_sha256"] == journals[471]["sha256"], "terminal SHA")
    audit = dict(
        protocol_sha256=PROTOCOL_SHA,
        reduction_sha256=REDUCTION_SHA,
        inputs_verified=[len(s["inputs_sha256"]) for s in (protocol, reduction)],
        wheel_sha256=protocol["v8_wheel_sha256"],
        kernel_sha256=kernel_sha,
        manifest_sha256=ledger["manifest_sha256"],
        manifest_entries=len(manifest["files"]),
        current_source_drift=drift,
        journal_state_pairs=471,
        criteria=protocol["criteria"],
        schedule_global_steps={k: int(schedule[k]["global_step"]) for k in STEPS},
        candidate_load_path_sha256=sha(candidate),
        decimal_vs_binary_normalization_steps=factor_diffs,
        max_factor_delta=max(abs(f - float(p) / 1.5) for f, p in zip(factors, p_strings)),
        last_increment_inputs=[
            dict(step=k, state_sha256=controls[k - 1]["state_sha256"], p=float(schedule[k]["p"]), factor=factors[k - 1])
            for k in (469, 470, 471)
        ],
    )
    return contract, read(Path(protocol["model_path"])), journals, audit


def previous_reports():
    # The v3 direct-kernel report and the v6 public API report have distinct schemas.
    old, public = read(V3 / "report-v3.json"), read(V6 / "report-v6.json")
    diag, fields = old["cauchy_diagnostic"], public["field_differences"]
    kernel = (diag["components_outside_limit"], diag["out_of_limit_points"])
    api = (fields["cauchy_components_outside_frozen_limit"], fields["cauchy_points_with_any_component_outside"])
    require(kernel == api, "inconsistent historical comparators")
    limits = old["transfer_tolerances"]
    v2 = V3 / "report-v2.json"
    require(
        sha(v2) == read(V3 / "protocol-v3-frozen.json")["inputs"]["v2_report_sha256"]
        and read(v2)["transfer_tolerances"] == limits,
        "v2/v3 threshold lineage",
    )
    require(
        limits["cauchy_stress_Pa"] == dict(atol=1e-4, rtol=1e-10)
        and limits["coordinate_m"] == dict(atol=2e-12, rtol=0),
        "transfer thresholds",
    )
    return dict(kernel_v3=kernel, public_v6=api, hybrid_v3=diag["hybrid_components_outside_same_limit"]), limits


def geometry(contract, model):
    require(
        model["units"] == dict(system="SI", length="m", force="N", stress="Pa")
        and model["analysis"]["parameters"]
        == dict(kinematics="total_lagrangian", tet10_nonlinear_quadrature="basix_degree4")
        and model["materials"]["solid"] == dict(type="isotropic_3d", E=YOUNG, nu=0)
        and contract["model"]["material"] == dict(law="isotropic St-Venant-Kirchhoff", E_Pa=YOUNG, nu=0),
        "units / law",
    )
    x = np.asarray(model["nodes"])
    cells = np.array([el["nodes"] for el in model["elements"]])
    require(
        x.shape == (7857, 3)
        and cells.shape == (4608, 10)
        and all(el["type"] == "TET10" and el["material"] == "solid" for el in model["elements"]),
        "mesh dimensions",
    )
    with (SOURCE / "inputs/C48x4x4-nodes.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    require(
        all(int(r["qf_node"]) == i for i, r in enumerate(rows))
        and np.array_equal(x, [[float(r[k + "_m"]) for k in "XYZ"] for r in rows]),
        "nodal crosswalk",
    )
    clamp = np.array([bool(int(r["clamped"])) for r in rows])
    require(
        clamp.sum() == 81
        and np.array_equal(clamp, x[:, 0] == 0)
        and model["fixed_dofs"] == [dict(node=int(i), dofs=["UX", "UY", "UZ"]) for i in np.flatnonzero(clamp)],
        "clamp",
    )
    msh = (SOURCE / "inputs/C48x4x4.msh").read_text().splitlines()
    start = msh.index("$Nodes") + 2
    table = np.array([line.split() for line in msh[start : start + len(x)]], dtype=float)
    require(np.array_equal(table[:, 0], np.arange(1, len(x) + 1)) and np.array_equal(table[:, 1:], x), "Gmsh XYZ")
    records = [list(map(int, s.split())) for s in msh[msh.index("$Elements") + 2 : msh.index("$EndElements")]]
    tet = np.array([r[3 + r[2] :] for r in records if r[1] == 11]) - 1
    require(np.array_equal(tet[:, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]], cells), "Gmsh to QF TET10 order")
    tip = np.array([r[3 + r[2] :] for r in records if r[1] == 9 and r[3] == 2]) - 1
    loads = model["distributed_loads"]
    pressure = contract["target_p"] * contract["model"]["load"]["traction_Pa_per_p"]
    require(
        tip.shape == (32, 6)
        and np.all(x[tip, 0] == 1)
        and len(loads) == 32
        and all(
            load["coordinate_system"] == "global"
            and load["type"] == "surface_traction"
            and load["face"] == 0
            and load["value"] == [0, 0, pressure]
            for load in loads
        )
        and {tuple(sorted(cells[load["element"], [1, 2, 3, 5, 8, 9]])) for load in loads}
        == {tuple(sorted(t)) for t in tip},
        "dead TRI6 load",
    )
    external = np.zeros_like(x)
    external[:, 2] = [float(r["FZ_at_p_1_5_N"]) for r in rows]
    areas = np.linalg.norm(np.cross(x[tip[:, 1]] - x[tip[:, 0]], x[tip[:, 2]] - x[tip[:, 0]]), axis=1) / 2
    nodal = np.bincount(tip[:, 3:].ravel(), np.repeat(pressure * areas / 3, 3), minlength=len(x))
    require(np.allclose(nodal, external[:, 2], atol=1e-12, rtol=0), "nodal load profile")
    rule = read(SOURCE / "degree4-rule.json")
    points, weights = np.array(rule["points"]), np.array(rule["weights"])
    require(
        rule["degree"] == 4
        and rule["basix"] == "0.10.0"
        and points.shape == (14, 3)
        and np.all(weights > 0)
        and abs(weights.sum() - 1 / 6) < 2e-16,
        "Basix rule",
    )
    bary = np.array([[1.0 - r - s - t, r, s, t] for r, s, t in points])
    shape = np.column_stack([bary * (2 * bary - 1)] + [4 * bary[:, i] * bary[:, j] for i, j in EDGES])
    xyz = shape @ x[cells]
    vol = np.linalg.det(transpose(x[cells[:, 1:4]] - x[cells[:, :1]]))
    require(np.all(vol > 0), "reference Jacobian")
    return x, cells, clamp, external, tip, areas, points, bary, xyz, vol[:, None] * weights


def midpoint_audit(x, cells):
    lattice, scale = integers(x)
    ends = cells[:, np.array(EDGES)]
    twice = 2 * lattice[cells[:, 4:]] - lattice[ends].sum(axis=2)
    # Reproduce the sensitivity of the earlier step-12 midpoint audit to decimal rounding.
    dx = [Decimal.from_float(float(v)) for v in x[:, 0]]
    with localcontext() as context:
        context.prec = 28
        decimal_count = sum(
            dx[cell[m]] != (dx[cell[i]] + dx[cell[j]]) / 2 for cell in cells for m, (i, j) in enumerate(EDGES, 4)
        )
    return dict(
        exact_nonzero_xyz=np.count_nonzero(twice, axis=(0, 1)).tolist(),
        max_abs_m=max(abs(twice).flat) / (2 * scale),
        decimal28_nonzero_x=decimal_count,
    )


def read_step(k, journal, bary, xyz, weights, clamp):
    receipt = read(CAPTURE / f"site-observables-step-{k:04d}.receipt.json")
    path = CAPTURE / f"site-observables-step-{k:04d}.npz"
    data = arrays(path)
    ref = arrays(RUN / "capture" / journal["state_file"])
    require(
        receipt["step"] == k == int(data["increment"])
        and receipt["p"] == float(data["p"]) == journal["p"]
        and receipt["site_npz"] == path.name
        and receipt["site_npz_sha256"] == sha(path)
        and receipt["sites"] == 64512
        and receipt["aggregation_started"] is False
        and receipt["solve_called"] is False
        and same_bits(data["u"], ref["u"])
        and data["u"].shape == (7857, 3)
        and np.all(data["u"][clamp] == 0),
        f"state {k}",
    )
    for key, shape in receipt["fields"].items():
        require(list(data[key].shape) == shape and data[key].dtype == np.float64, key)
    require(
        np.array_equal(data["barycentric_lambda"], np.broadcast_to(bary, (4608, 14, 4)))
        and np.max(abs(data["q_coordinates_m"] - xyz)) <= 2e-12
        and np.max(abs(data["physical_weight_m3"] - weights)) <= 1e-20
        and np.min(data["det_F"]) > 0
        and np.min(data["physical_weight_m3"]) > 0,
        f"sites {k}",
    )
    return data, ref, receipt


def crosswalk(ref, sites):
    """Match only within a cell, including sites on shared edges. Reject ambiguous matches."""
    ids = ref["cell_qf_id"]
    require(np.array_equal(np.sort(ids), np.arange(len(sites))), "cell IDs")
    rows = np.argsort(ids)
    q = ref["q_coordinates"][rows]
    matches = np.max(abs(sites[:, :, None] - q[:, None]), axis=-1) <= 2e-12
    require(np.all(matches.sum(axis=1) == 1) and np.all(matches.sum(axis=2) == 1), "site bijection")
    return rows, matches.argmax(axis=-1)
