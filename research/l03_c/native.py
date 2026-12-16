"""Run the three frozen Newmark refinements once inside the bounded Windows Job."""
import importlib.metadata
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BASE, HERE, REPO, ROOT, SOURCE_TREE, WHEEL, WHEEL_NAME, read, save, sha


class Observe:
    def __init__(self):
        self.conversions = []
        self.prepared = None
        self.initial_acceleration = None
        self.solves = 0

    def profile(self, frame, event, result):
        module = frame.f_globals.get("__name__", "")
        name = frame.f_code.co_name
        if event == "call":
            if module == "solveur.core.analyses.dynamic" and name == "solve":
                self.solves += 1
            if module.startswith("scipy.sparse") and name in ("toarray", "todense"):
                shape = tuple(frame.f_locals["self"].shape)
                parent = frame.f_back
                self.conversions.append(dict(function=module+"."+name, shape=list(shape),
                    caller=parent.f_globals.get("__name__", "")+"."+parent.f_code.co_name,
                    line=parent.f_lineno))
                if shape not in ((1, 1), (12, 12)):
                    raise RuntimeError(f"Sparse conversion outside the frozen witness dimensions: {shape}")
        if event == "return" and result is not None:
            if (module, name) == ("solveur.core.analyses.dynamic_reduction", "from_system"):
                assert result.mass.shape == result.stiffness.shape == (1, 1) and result.free.tolist() == [3]
                self.prepared = dict(free=result.free.tolist(), M_ff_kg=float(result.mass[0, 0]),
                                     K_ff_N_m=float(result.stiffness[0, 0]), all_dofs=result.full_size)
            if (module, name) == ("solveur.core.analyses.dynamic", "_initial_acceleration"):
                self.initial_acceleration = result.tolist()


def main():
    if os.environ.get("QF_L03_C_SUPERVISED") != "1" or os.environ.get("QF_SOLVER_NO_NATIVE_EXECUTION"):
        raise RuntimeError("The native stage requires the frozen Windows Job launch")
    manifest = read(HERE / "EXECUTION_MANIFEST.json")
    assert manifest["baseline"] == BASE and manifest["source_tree"] == SOURCE_TREE
    assert manifest["selected_new_invocations"] == 3 and manifest["native_invocation_budget"] == 4
    assert manifest["job_commit_bytes"] == 2**31 and manifest["budget_seconds"] == 600
    for name, value in manifest["sha256"].items():
        assert sha(HERE / name) == value, name
    assert sha(ROOT / "ci-wheel/direct" / WHEEL_NAME) == WHEEL
    provenance = read(HERE / "PROVENANCE.json")
    assert provenance["preflight_public_calls"] == 0 and provenance["coarsest_disposition"] == "AUTHENTICATED_TRANSFER"
    assert not Path.cwd().is_relative_to(REPO)
    prefix = Path(sys.prefix).resolve()
    site_path = Path(importlib.metadata.distribution("qf-solver").locate_file("")).resolve()
    assert site_path.is_relative_to(prefix)
    for name, digest in read(HERE / "evidence/WHEEL_PAYLOAD_SHA256.json").items():
        candidate = prefix / name.split(".data/data/", 1)[1] if ".data/data/" in name else site_path / name
        assert candidate.resolve().is_relative_to(prefix) and sha(candidate) == digest
    assert {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()} == provenance["replay_dependencies"]

    import qf_solver
    import solveur
    from threadpoolctl import threadpool_info

    origins = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    assert origins == provenance["imports"]
    pools = threadpool_info()
    assert pools and all(item["num_threads"] == manifest["blas_threads"] for item in pools)
    cases = read(HERE / "CASES.json")
    assert [row["case"] for row in cases] == ["d1", "d2", "d4", "d8"] and cases[0]["source"] == "archived"
    ledger = ROOT / "invocations"
    ledger.mkdir(exist_ok=True)
    for case in cases[1:]:
        assert case["source"] == "native" and sha(HERE / case["file"]) == case["sha256"]
        model = qf_solver.load_model(HERE / case["file"])
        assert model.dof_manager().ndof == 12 and len(model.loads) == 0 and not model.distributed_loads
        record = dict(case=case["case"], model_sha256=case["sha256"], baseline=BASE, wheel_sha256=WHEEL,
                      manifest_sha256=sha(HERE / "EXECUTION_MANIFEST.json"),
                      reserved_utc=datetime.now(timezone.utc).isoformat(), entry="qf_solver.solve_model",
                      origins=origins, blas_threadpools=pools)
        with (ledger / (case["case"] + ".json")).open("x", encoding="utf-8") as file:
            json.dump(record, file, indent=2)
        save(HERE / "evidence" / (case["case"] + "_INVOCATION.json"), record)
        observer = Observe()
        error, start = None, time.monotonic()
        sys.setprofile(observer.profile)
        try:
            result = qf_solver.solve_model(model)
        except Exception as caught:
            error = dict(type=type(caught).__name__, message=str(caught))
            raise
        finally:
            sys.setprofile(None)
            save(HERE / "evidence" / (case["case"] + "_TRACE.json"), dict(
                conversions=observer.conversions, prepared=observer.prepared, solves=observer.solves,
                initial_acceleration=observer.initial_acceleration, error=error,
                elapsed_seconds=time.monotonic()-start,
            ))
        qf_solver.save_result(result, HERE / "evidence" / (case["case"] + "_RESULT.json"))
        assert observer.solves == 1 and observer.prepared is not None
        print(case["case"], result.status, "completed")


if __name__ == "__main__":
    main()
