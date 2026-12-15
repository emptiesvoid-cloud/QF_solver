"""One registered public call. Observers only copy inputs and return values."""

import os
from pathlib import Path
import sys
import time
import traceback
from unittest.mock import patch

import numpy as np
import pytest
from threadpoolctl import threadpool_info

HERE = Path(__file__).parent.resolve()
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "l02_b1"))
from test_native import observe, capture_state, record
from evidence import sha, save, load, utc


@pytest.mark.parametrize("cell", ["NR1", "NR2", "NR3", "NR4", "NR5", "NR6", "FY", "FZ"])
def test_state(cell, request):
    if not os.environ.get("B4B_RESERVATION"):
        pytest.skip("requires a single registered supervised node")
    import solveur
    from solveur.api.public import solve_model, load_model
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.compatibility.mitc3_public_scope import model_sha256

    reservation = Path(os.environ["B4B_RESERVATION"])
    folder = reservation.parent
    home = REPO.parent
    frozen = load(HERE / "freeze.json")
    token = load(reservation)
    assert folder == home / "states" / cell and token["cell"] == cell
    assert request.node.nodeid == token["nodeid"] == frozen["models"][cell]["nodeid"]
    assert token["freeze"] == sha(HERE / "freeze.json")
    inv = load(home / "build-data/inventory.json")
    site = home / "venv/Lib/site-packages"
    assert Path(solveur.__file__).resolve().is_relative_to(site)
    assert inv["wheel"] == token["wheel"] and all(sha(site / k) == v for k, v in inv["installed"].items())
    pools = [{k: p[k] for k in ("internal_api", "prefix", "num_threads", "version")} for p in threadpool_info()]
    assert pools and all(p["num_threads"] == 1 for p in pools)
    src = home / "prepare" / cell / "model.json"
    assert sha(src) == frozen["models"][cell]["source"]
    model = load_model(src)
    assert model_sha256(model) == frozen["models"][cell]["loaded"]
    save(
        folder / "imports.json",
        dict(
            wheel=inv["wheel"],
            origin=str(Path(solveur.__file__).relative_to(home)),
            pools=pools,
            python=sys.version,
            installed=len(inv["installed"]),
        ),
    )
    store = {}
    matrices = []
    original = GlobalAssembler._element_stiffness

    def capture(self, element, entry):
        value = original(self, element, entry)
        matrices.append(value.copy())
        return value

    def preserve(result):
        capture_state(model, folder, store)
        np.savez_compressed(folder / "elements.npz", K=np.array(matrices))
        if result is not None and hasattr(result, "displacements"):
            record(result, model, folder, store)

    with observe(store), patch.object(GlobalAssembler, "_element_stiffness", capture):
        save(
            folder / "started.json",
            dict(utc=utc(), cell=cell, public_calls=1, enforce_policy=True, token=sha(reservation)),
        )
        start = time.perf_counter()
        try:
            result = solve_model(model, enforce_policy=True)
        except Exception as exc:
            save(
                folder / "api.json",
                dict(
                    utc=utc(),
                    state="REFUSED_OR_ERROR",
                    elapsed_s=time.perf_counter() - start,
                    exception=type(exc).__name__,
                    reason=str(exc),
                    traceback=traceback.format_exc(),
                    summary=getattr(exc, "summary", {}),
                ),
            )
            preserve(getattr(exc, "result", None))
            return
        elapsed = time.perf_counter() - start
    save(folder / "api.json", dict(utc=utc(), state="RETURNED", elapsed_s=elapsed, status=result.status))
    preserve(result)
    print(cell, result.status, elapsed)


@pytest.fixture(autouse=True)
def observe_sparse_returns():
    """Passively observe SciPy sparse conversions on the invoking thread, including policy and audit."""
    if not os.environ.get("B4B_RESERVATION"):
        yield
        return
    calls = []

    def observe_return(frame, event, result):
        if event != "return" or frame.f_code.co_name not in ("toarray", "todense"):
            return
        module = frame.f_globals.get("__name__", "")
        if not module.startswith("scipy.sparse."):
            return
        caller = frame.f_back
        calls.append(
            dict(
                module=module,
                method=frame.f_code.co_name,
                source=tuple(map(int, frame.f_locals["self"].shape)),
                returned=None if result is None else tuple(map(int, result.shape)),
                caller=caller.f_globals["__name__"],
                function=caller.f_code.co_name,
                line=caller.f_lineno,
                matrix=caller.f_locals.get("name") if caller.f_code.co_name == "from_sparse" else None,
            )
        )

    assert sys.getprofile() is None
    sys.setprofile(observe_return)
    try:
        yield
    finally:
        active = sys.getprofile() is observe_return
        sys.setprofile(None)
        save(Path(os.environ["B4B_RESERVATION"]).parent / "dense.json", dict(active=active, calls=calls))
