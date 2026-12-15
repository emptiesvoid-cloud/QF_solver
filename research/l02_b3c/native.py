"""One individually registered public invocation, only through the B3c launcher."""

import json
import os
import sys
import traceback
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from diagnostic import PLAN
from evidence import BASE, WHEEL, encode, load, save, sha, utc, verify_product
from test_native import capture_state, observe


def extract_fields(out, folder, export):
    items = out.element_results
    n = len(items)
    missing = "NOT_VERIFIED_NATIVE_POST"
    fact = dict(
        native_count=n,
        export_sha256=sha(export),
        export_format="B3c element and nodal rows from public return, JSON lines",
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
        with export.open(encoding="utf-8") as stream:
            for rows in (items, out.nodal_results):
                assert all(json.loads(next(stream)) == entry for entry in rows)
            assert stream.read() == ""

        fact["element_results_identical"] = True
        fact["nodal_results_identical"] = True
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
            nodal = out.nodal_results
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
    from solveur.api.public import assess_result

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
    export = folder / "native.jsonl"
    # Bound transient memory. Do not construct a second full JSON tree.
    with export.open("x", encoding="utf-8", newline="\n") as f:
        for rows in (out.element_results, out.nodal_results):
            for entry in rows:
                f.write(json.dumps(entry, allow_nan=False, default=encode, separators=(",", ":")) + "\n")
    extract_fields(out, folder, export)
    assert len(out.element_results) == 10240 and len(out.nodal_results) == 5265


@pytest.mark.parametrize("cell", ["AC80", "DAM80"])
def test_state(cell, request):
    if "B3C_RESERVATION" not in os.environ:
        pytest.skip("Requires an exclusive B3c invocation")
    from solveur.api.public import load_model, solve_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    reservation = Path(os.environ["B3C_RESERVATION"])
    folder = reservation.parent
    data = folder.parent
    token = load(reservation)
    assert HERE == (data / "frozen/research/l02_b3c").resolve()
    assert cell == folder.name == token["id"]
    assert request.node.nodeid == token["nodeid"]
    assert token["worktree_id"] == "l02-b3c" and token["maximum"] == 1
    assert token["manifest"] == sha(data / "manifest.json")
    manifest = load(data / "manifest.json")
    assert manifest["baseline"] == BASE == PLAN["baseline"]
    assert token["wheel"] == WHEEL == manifest["wheel_sha256"]
    assert manifest["source_sha256"] == sha(data / "sources.json")
    assert sha(HERE / "contract.json") == manifest["contract_sha256"]
    assert len(manifest["cases"]) == 2
    assert sha(data / "phaseA.json") == manifest["inputs"]["phaseA.json"]
    assert token["sequence"] == 1 + ["AC80", "DAM80"].index(cell)
    assert not (folder / "started.json").exists()
    case = next(c for c in manifest["cases"] if c["id"] == cell)
    assert case["compatible"] and case["nodeid"] == request.node.nodeid
    path = data / "models" / cell / "model.json"
    assert sha(path) == case["model_sha256"] == token["model"]
    save(folder / "imports.json", verify_product(data))
    model = load_model(path)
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
        t = perf_counter()
        try:
            out = solve_model(model, enforce_policy=True)
        except Exception as exc:
            save(
                folder / "api.json",
                dict(
                    state="REFUSED_OR_ERROR",
                    elapsed_s=perf_counter() - t,
                    utc=utc(),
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
        elapsed = perf_counter() - t
    save(folder / "api.json", dict(utc=utc(), state="RETURNED", elapsed_s=elapsed, status=out.status))
    capture_state(model, folder, store)
    record(out, model, folder, store)
    execution = out.solver["execution"]
    assert execution["used_method"] == out.method == "direct" and execution["backend"] == "auto"
    assert execution["backend_used"] == "scipy" and not execution["fallback_used"]
    assert execution["residual_failure_tolerance"] == 1e-7
    print(cell, out.status, out.method, execution["backend_used"], elapsed)
