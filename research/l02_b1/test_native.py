"""A single registered native, policy-enforced state per test process."""

import os
import sys
import traceback
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import numpy as np
import pytest
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import BASE, WHEEL, load, save, sha, utc, verify_product, mapping

HERE = Path(__file__).resolve().parent

REGISTERED = load(HERE / "contract.json")["cases"]


@contextmanager
def observe(store):
    """Retain native arguments and outputs. No change to a return value or exception."""
    from solveur.core.constraints import ConstraintReduction
    from solveur.core.audit import SolverAudit

    reduction = ConstraintReduction.from_system
    auditing = SolverAudit.from_state

    def reduce(cls, dofs, stiffness, loads, constraints, fixed):
        store["K"] = stiffness.copy()
        store["f"] = loads.copy()
        store["fixed"] = fixed.copy()
        out = reduction(dofs, stiffness, loads, constraints, fixed)
        store["reduced"] = out.matrix.copy()
        store["rhs"] = out.rhs.copy()
        store["free"] = out.independent.copy()
        store["offset"] = out.offset.copy()
        store["transform"] = out.transform.copy()
        store["reduction_count"] = store.get("reduction_count", 0) + 1
        return out

    def audit(cls, **kw):
        store["vectors"] = {k: v.copy() for k, v in kw["vectors"].items()}
        store["audit_count"] = store.get("audit_count", 0) + 1
        return auditing(**kw)

    with (
        patch.object(ConstraintReduction, "from_system", classmethod(reduce)),
        patch.object(SolverAudit, "from_state", classmethod(audit)),
    ):
        yield


def capture_state(model, folder, store):
    for k in ("K", "reduced", "transform"):
        if k in store:
            sp.save_npz(folder / (k + ".npz"), store[k], compressed=True)
    data = {k: store[k] for k in ("f", "fixed", "free", "offset", "rhs") if k in store}
    data.update(
        xyz=model.nodes,
        conn=np.array([e.nodes for e in model.elements], dtype=np.int64),
        dofs=mapping(model.dof_manager(), model.node_count),
    )
    if "vectors" in store:
        vectors = store["vectors"]
        data.update(
            u=vectors["displacements"],
            reactions=vectors["reactions"],
            native_internal=vectors["internal_force"],
            native_residual=vectors["residual"],
            audit_f=vectors["loads"],
        )
    np.savez_compressed(folder / "primary.npz", **data)
    save(
        folder / "observation.json",
        dict(
            reductions=store.get("reduction_count", 0),
            audits=store.get("audit_count", 0),
            vectors=list(data),
            matrices={
                k: dict(format=store[k].format, shape=store[k].shape, nnz=store[k].nnz, dtype=str(store[k].dtype))
                for k in ("K", "reduced", "transform")
                if k in store
            },
        ),
    )


def extract_fields(out, folder, export):
    items = out.element_results
    n = len(items)
    missing = "NOT_VERIFIED_NATIVE_POST"
    fact = dict(
        native_count=n,
        export_sha256=sha(export),
        export_format="solveur.api.public.save_result JSON",
        element_results_identical=False,
        N=missing,
        M=missing,
        Q=missing,
        distributed_Q12=missing,
        nodal_smoothing=missing,
        faces=missing,
        VTU=missing,
    )
    if items:
        raw = load(export)
        fact["element_results_identical"] = raw["element_results"] == items
        fact["nodal_results_identical"] = raw["nodal_results"] == out.nodal_results
        pts = [e["integration_points"][0] for e in items if len(e.get("integration_points", [])) == 1]
        if len(pts) == n and all(k in p for p in pts for k in ("coordinates", "natural_coordinates")):
            arrays = {
                "frame": np.array([e["local_frame"] for e in items]),
                "points": np.array([p["coordinates"] for p in pts]),
                "natural": np.array([p["natural_coordinates"] for p in pts]),
                "indices": np.array([e["element"] for e in items]),
            }
            for k, field in (
                ("N", "membrane_force"),
                ("M", "bending_moment"),
                ("Q", "shear_force"),
                ("eps", "membrane_strain"),
                ("kappa", "curvature"),
                ("gamma", "shear_strain"),
            ):
                if all(field in p for p in pts):
                    arrays[k] = np.array([p[field] for p in pts])
                    fact[k] = "AVAILABLE_AT_NATIVE_POINTS"
            for side in ("bottom", "top"):
                faces = [face for p in pts for face in p.get("shell_faces", []) if face["face"] == side]
                if len(faces) == n:
                    arrays[side + "_stress"] = np.array([face["stress"] for face in faces])
                    arrays[side + "_z"] = np.array([face["z"] for face in faces])
                    arrays[side + "_vm"] = np.array([face["von_mises"] for face in faces])
                    fact["faces"] = "AVAILABLE_AT_NATIVE_POINTS"
            nodal = raw["nodal_results"]
            if nodal and all(
                key in row for key in ("node", "membrane_strain", "curvature", "shear_strain") for row in nodal
            ):
                arrays["node_ids"] = np.array([p["node"] for p in nodal])
                for key, field in (("eps", "membrane_strain"), ("kappa", "curvature"), ("gamma", "shear_strain")):
                    arrays["node_" + key] = np.array([p[field] for p in nodal])
                fact["nodal_smoothing"] = "AVAILABLE_AS_COMPONENT_AVERAGES"
            np.savez_compressed(folder / "native-fields.npz", **arrays)
            fact["locations"] = sorted({p["location"] for p in pts})
    save(folder / "export.json", fact)


def record(out, model, folder, store):
    from solveur.api.public import assess_result, save_result

    assessment = assess_result(out, model)
    save(
        folder / "product.json",
        dict(
            status=out.status,
            analysis=out.analysis,
            method=out.method,
            qualification=assessment,
            solver=out.solver,
            mesh_report=out.mesh_report.to_dict(),
        ),
    )
    assert np.array_equal(out.displacements, store["vectors"]["displacements"])
    assert np.array_equal(store["f"], store["vectors"]["loads"])
    assert store["reduction_count"] == store["audit_count"] == 1
    export = folder / "native.json"
    save_result(out, export)
    extract_fields(out, folder, export)


@pytest.mark.parametrize("cell", [x["id"] for x in REGISTERED])
def test_state(cell, request):
    if not os.environ.get("B1_RESERVATION"):
        pytest.skip("B1 requires an isolated, reserved supervised invocation")
    from solveur.api.public import load_model, solve_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    reservation = Path(os.environ["B1_RESERVATION"])
    folder = reservation.parent
    root = folder.parent
    assert HERE == (root / "frozen/research/l02_b1").resolve()
    token = load(reservation)
    assert token["id"] == cell == folder.name and token["nodeid"] == request.node.nodeid
    assert token["manifest"] == sha(root / "manifest.json") and token["wheel"] == WHEEL
    manifest = load(root / "manifest.json")
    assert manifest["baseline"] == BASE and manifest["source_sha256"] == sha(root / "sources.json")
    case = next(c for c in manifest["cases"] if c["id"] == cell)
    assert case["compatible"] and sha(root / "models" / cell / "model.json") == case["model_sha256"]
    assert request.node.nodeid == case["nodeid"]
    save(folder / "imports.json", verify_product(root))
    model = load_model(root / "models" / cell / "model.json")
    assert model_sha256(model) == case["loaded_sha256"]
    assert (model.verification_profile, model.analysis.type, model.analysis.method, model.analysis.parameters) == (
        "engineering",
        "linear_static",
        "direct",
        {},
    )
    store = {}
    with observe(store):
        save(
            folder / "started.json",
            dict(
                utc=utc(), id=cell, public_calls=1, token_sha256=sha(reservation), pid=os.getpid(), enforce_policy=True
            ),
        )
        start = perf_counter()
        try:
            out = solve_model(model, enforce_policy=True)
        except Exception as exc:
            duration = perf_counter() - start
            save(
                folder / "api.json",
                dict(
                    utc=utc(),
                    state="REFUSED_OR_ERROR",
                    elapsed_s=duration,
                    exception=type(exc).__name__,
                    reason=str(exc),
                    traceback=traceback.format_exc(),
                    diagnostics=getattr(exc, "diagnostics", {}),
                    summary=getattr(exc, "summary", {}),
                ),
            )
            capture_state(model, folder, store)
            rejected = getattr(exc, "result", None)
            if rejected is not None and hasattr(rejected, "displacements"):
                record(rejected, model, folder, store)
            raise
        duration = perf_counter() - start
    save(folder / "api.json", dict(utc=utc(), state="RETURNED", elapsed_s=duration, status=out.status))
    capture_state(model, folder, store)
    record(out, model, folder, store)
    execution = out.solver["execution"]
    assert out.method == execution["used_method"] == "direct"
    assert execution["backend"] == "auto" and execution["backend_used"] == "scipy" and not execution["fallback_used"]
    assert execution["residual_failure_tolerance"] == 1e-7
    print(cell, out.status, out.method, execution["backend_used"], duration)
