"""One individually registered public invocation, only through the B3b launcher."""

import os
import sys
import traceback
from pathlib import Path
from time import perf_counter

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from diagnostic import PLAN
from evidence import BASE, WHEEL, load, save, sha, utc, verify_product
from test_native import capture_state, observe, record


@pytest.mark.parametrize("cell", ["AC", "COL"])
def test_state(cell, request):
    if "B3B_RESERVATION" not in os.environ:
        pytest.skip("Requires an exclusive B3b invocation")
    from solveur.api.public import load_model, solve_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    reservation = Path(os.environ["B3B_RESERVATION"])
    folder = reservation.parent
    data = folder.parent
    token = load(reservation)
    assert HERE == (data / "frozen/research/l02_b3b").resolve()
    assert cell == folder.name == token["id"]
    assert request.node.nodeid == token["nodeid"]
    assert token["worktree_id"] == "l02-b3b" and token["maximum"] == 1
    assert token["manifest"] == sha(data / "manifest.json")
    manifest = load(data / "manifest.json")
    assert manifest["baseline"] == BASE == PLAN["baseline"]
    assert token["wheel"] == WHEEL == manifest["wheel_sha256"]
    assert manifest["source_sha256"] == sha(data / "sources.json")
    assert sha(HERE / "contract.json") == manifest["contract_sha256"]
    assert len(manifest["cases"]) == 2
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
