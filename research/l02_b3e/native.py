"""One registered TRACE invocation, with the original B1 passive observer."""

import importlib.util
import json
import os
import sys
import traceback
from pathlib import Path
from time import perf_counter
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "input/campaign/frozen/research/l02_b1"))
from evidence import load, save, utc, sha, encode, verify_product, WHEEL
from test_native import observe, capture_state

HERE = Path(__file__).resolve().parent
HOME = HERE.parents[2]
CODE = HOME / "input/campaign/frozen/research"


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
            equilibrium=out.audit.equilibrium,
        ),
    )
    assert np.array_equal(out.displacements, store["vectors"]["displacements"])
    assert np.array_equal(store["f"], store["vectors"]["loads"])
    assert store["reduction_count"] == store["audit_count"] == 1
    export = folder / "native.jsonl"
    with export.open("x", encoding="utf-8", newline="\n") as f:
        for rows in (out.element_results, out.nodal_results):
            for entry in rows:
                f.write(json.dumps(entry, allow_nan=False, default=encode, separators=(",", ":")) + "\n")
    spec = importlib.util.spec_from_file_location("prior_export", CODE / "l02_b3c/native.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.extract_fields(out, folder, export)
    assert len(out.element_results) == len(model.elements) and len(out.nodal_results) == model.node_count


@pytest.mark.parametrize("cell", ["AC40", "DAM40", "AC80", "DAM80"])
def test_state(cell, request):
    if "B3E_RESERVATION" not in os.environ:
        pytest.skip("Only B3e registered single-use jobs")
    from solveur.api.public import load_model, solve_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    reservation = Path(os.environ["B3E_RESERVATION"])
    folder = reservation.parent
    data = HOME / "preflight01"
    token = load(reservation)
    assert folder == HOME / "campaign" / cell and cell == token["id"]
    assert token["worktree_id"] == "l02-b3e" and request.node.nodeid == token["nodeid"]
    assert token["manifest"] == sha(HERE / "EXECUTION_MANIFEST.json")
    man = load(HERE / "EXECUTION_MANIFEST.json")
    assert man["wheel"] == WHEEL and man["limits"]["attempts_per_node"] == 1
    case = man["cases"][token["sequence"] - 1]
    assert case["id"] == cell and case["nodeid"] == request.node.nodeid and case["compatible"]
    path = data / "models" / cell / "model.json"
    assert (
        sha(path) == case["model"] == token["model"]
        and sha(HERE / "native.py") == man["files"]["repo/research/l02_b3e/native.py"]
    )
    save(folder / "imports.json", verify_product(data))
    model = load_model(path)
    assert model_sha256(model) == case["loaded"] and len(model.linear_constraints()) == case["extra"]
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
            dict(utc=utc(), id=cell, public_calls=1, reservation=sha(reservation), enforce_policy=True),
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
    ex = out.solver["execution"]
    assert ex["used_method"] == out.method == "direct" and ex["backend"] == "auto"
    assert ex["backend_used"] == "scipy" and not ex["fallback_used"] and ex["residual_failure_tolerance"] == 1.0e-7
    print(cell, out.status, out.method, ex["backend_used"], elapsed, flush=True)
