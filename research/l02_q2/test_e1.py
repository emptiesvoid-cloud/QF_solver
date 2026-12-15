"""Single-use, exact Q2 recorded invocation on the public product API."""
import os
from pathlib import Path
import sys
import time

import pytest

HERE = Path(__file__).resolve().parent
NODE = "research/l02_q2/test_e1.py::test_state"


def test_state(request):
    if "Q2_EXECUTION_ROOT" not in os.environ:
        pytest.skip("Q2 requires the sealed supervised reservation")
    root = Path(os.environ["Q2_EXECUTION_ROOT"])
    state = root/"state"
    assert HERE == root/"frozen/research/l02_q2" and request.node.nodeid == NODE
    sys.path.insert(0,str(HERE))
    from bench import CONTRACT, package_identity
    from evidence import load, save, sha, utc
    from test_native import observe, capture_state, record
    from solveur.api.public import load_model, solve_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.core.solvers import mitc4_static_lot07

    token = load(state/"reservation.json")
    freeze=load(root/"freeze.json")
    assert token["nodeid"]==NODE and token["attempt"]==1 and freeze["nodeid"]==NODE
    assert token["freeze_sha256"]==sha(root/"freeze.json") and token["wheel"]==CONTRACT["wheel_sha256"]
    assert token["loaded_model"]==freeze["loaded_model"]
    assert all(sha(root/p)==h for p,h in freeze["source_sha256"].items())
    assert load(root/"preflight.json")["admissible"]
    assert load(root/"i1.json")["review_pass"]
    pkg = package_identity(root)
    assert pkg["modules"]==load(root/"wheel-inventory.json")["modules"]
    save(state/"imports.json", {k:v for k,v in pkg.items() if k!="modules"})
    model=load_model(root/"model.json")
    assert model_sha256(model)==token["loaded_model"]
    assert (model.verification_profile,model.analysis.type,model.analysis.method,model.analysis.parameters)==(
        "engineering","linear_static","direct",{})
    assert not mitc4_static_lot07.applies(model)
    store={}
    with observe(store):
        save(state/"started.json",dict(utc=utc(),nodeid=NODE,public_calls=1,token_sha256=sha(state/"reservation.json"),
                                       enforce_policy=True,model_sha256=sha(root/"model.json")))
        begun=time.perf_counter()
        try:
            result=solve_model(model,enforce_policy=True)
        except Exception as exc:
            refused = type(exc).__name__ in ("QualificationGateError","UnsupportedRouteError","InputValidationError")
            save(state/"api.json",dict(utc=utc(),state="REFUSED" if refused else "TECHNICAL_ERROR",
                                       reason=str(exc),exception=type(exc).__name__,elapsed_s=time.perf_counter()-begun))
            capture_state(model,state,store)
            rejection=getattr(exc,"result",None)
            if rejection is not None and hasattr(rejection,"displacements"):
                record(rejection,model,state,store)
            raise
        elapsed=time.perf_counter()-begun
    save(state/"api.json",dict(utc=utc(),state="RETURNED",status=result.status,elapsed_s=elapsed))
    capture_state(model,state,store)
    record(result,model,state,store)
    execution=result.solver["execution"]
    assert execution["requested_method"]==execution["used_method"]=="direct"
    assert execution["backend"]=="auto" and execution["backend_used"]=="scipy" and not execution["fallback_used"]
    assert execution["residual_failure_tolerance"]==1e-7
    assert "mitc4_lot07_free_residual" not in result.solver


if __name__ == "__main__":
    root=Path(sys.argv[1]).resolve()
    assert HERE==root/"frozen/research/l02_q2"
    assert (root/"state/reservation.json").is_file()
    os.environ["Q2_EXECUTION_ROOT"]=str(root)
    os.chdir(root/"frozen")
    raise SystemExit(pytest.main([
        "-c",str(HERE/"pytest.ini"),"--rootdir",str(root/"frozen"),NODE,
        "--junitxml",str(root/"state/junit.xml"),"-q",
    ]))
