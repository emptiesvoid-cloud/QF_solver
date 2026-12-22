"""A single registered native, policy-enforced state per test process."""

import hashlib
import json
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


def element_digest(items):
    return hashlib.sha256(
        json.dumps(items, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


@contextmanager
def observe(store):
    """Retain native arguments and outputs. No change to a return value or exception."""
    from solveur.core.constraints import ConstraintReduction
    from solveur.core.audit import SolverAudit

    from solveur.post.stress import StressPostProcessor

    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.elements.shell.mitc3 import Mitc3ShellElement
    from solveur.elements.shell.mitc4.element import MITC4Element

    element = GlobalAssembler._element_stiffness
    bubble = Mitc3ShellElement._condensed_local_data
    expanded = Mitc3ShellElement._expanded_stiffness_components
    quad = MITC4Element.stiffness_local_components
    cutting = {}

    def unwrap3(self, *args, **kwargs):
        result = expanded(self, *args, **kwargs)
        if cutting:
            cutting["expanded"] = sum(result.values()).copy()
        return result

    def local3(self, *args, **kwargs):
        result = bubble(self, *args, **kwargs)
        if cutting:
            cutting["recovery"] = result[1].copy()
            cutting.update({k: v.copy() for k, v in result[0].items()})
        return result

    def local4(self, *args, **kwargs):
        result = quad(self, *args, **kwargs)
        if cutting:
            cutting.update({k: v.copy() for k, v in result.items()})
        return result

    def scatter(self, shell, entry):
        cutting["indices"] = np.asarray(entry.global_dofs).copy()
        try:
            result = element(self, shell, entry)
            if "reduction_count" not in store:
                store.setdefault("elements", []).append(dict(cutting, Ke=result.copy()))
            return result
        finally:
            cutting.clear()

    nodal = StressPostProcessor.nodal_results

    def track(model, element_results):
        before = element_digest(element_results)
        result = nodal(model, element_results)
        store.setdefault("post", []).append(
            dict(elements=len(element_results), nodes=len(result), before=before, after=element_digest(element_results))
        )
        return result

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
        patch.object(GlobalAssembler, "_element_stiffness", scatter),
        patch.object(Mitc3ShellElement, "_condensed_local_data", local3),
        patch.object(Mitc3ShellElement, "_expanded_stiffness_components", unwrap3),
        patch.object(MITC4Element, "stiffness_local_components", local4),
        patch.object(StressPostProcessor, "nodal_results", staticmethod(track)),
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
    if store.get("elements"):
        entries = store["elements"]
        keys = set.intersection(*(set(e) for e in entries))
        np.savez_compressed(folder / "elements.npz", **{k: np.stack([e[k] for e in entries]) for k in sorted(keys)})
    save(
        folder / "observation.json",
        dict(
            element_count=len(store.get("elements", [])),
            reductions=store.get("reduction_count", 0),
            audits=store.get("audit_count", 0),
            vectors=list(data),
            post=store.get("post", []),
            matrices={
                k: dict(format=store[k].format, shape=store[k].shape, nnz=store[k].nnz, dtype=str(store[k].dtype))
                for k in ("K", "reduced", "transform")
                if k in store
            },
        ),
    )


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
    raw = load(export)
    save(
        folder / "export.json",
        dict(
            json_sha256=sha(export),
            element_digest=element_digest(raw["element_results"]),
            nodal_equal=raw["nodal_results"] == out.nodal_results,
            element_equal=raw["element_results"] == out.element_results,
            distributed_Q12="NOT_VERIFIED_NATIVE_POST",
        ),
    )


@pytest.mark.parametrize("cell", [x["id"] for x in REGISTERED])
def test_state(cell, request):
    if not os.environ.get("B4_RESERVATION"):
        pytest.skip("B4 requires an isolated, reserved supervised invocation")
    from solveur.api.public import load_model, solve_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    reservation = Path(os.environ["B4_RESERVATION"])
    folder = reservation.parent
    root = folder.parent
    assert HERE == (root / "frozen/research/l02_b4").resolve()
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
