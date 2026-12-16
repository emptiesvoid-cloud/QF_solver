"""One public L03-B2 sweep. Observations use Python profiling, without wrapping solver functions."""
import importlib.metadata
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BASE, FREE, HERE, REPO, ROOT, SRC, TREE, WHEEL, read, save, sha


def sparse_snapshot(matrix):
    if matrix.format != "csr" or tuple(matrix.shape) not in ((3, 3), (12, 12)):
        raise RuntimeError("Unexpected operator in the authorized one-element sweep")
    return dict(shape=list(matrix.shape), row_pointer=matrix.indptr.tolist(),
                column_indices=matrix.indices.tolist(), data=matrix.data.tolist())


class Observations:
    def __init__(self):
        self.conversions = []
        self.native_counts = dict(harmonic_route=0, autonomous_modal_solver=0, internal_eigensolver=0,
                                  complex_linear_solver=0, prepared=0, modal_basis=0)
        self.prepared = None
        self.basis = None
        self.projected_forces = []

    def step(self, frame, event, result):
        name = frame.f_code.co_name
        module = frame.f_globals.get("__name__", "")
        if event == "call":
            if name in ("toarray", "todense") and module.startswith("scipy.sparse"):
                shape = tuple(frame.f_locals["self"].shape)
                parent = frame.f_back
                self.conversions.append(dict(function=module + "." + name, shape=list(shape),
                    caller=parent.f_globals.get("__name__","") + "." + parent.f_code.co_name,
                    caller_line=parent.f_lineno))
                if shape not in ((3, 3), (12, 12)):
                    raise RuntimeError(f"Sparse conversion outside the declared dimensions: {shape}")
            counts = {
                ("solveur.core.analyses.reduced_harmonic", "solve"): "harmonic_route",
                ("solveur.core.analyses.modal", "solve"): "autonomous_modal_solver",
                ("solveur.core.analyses.modal", "_solve_eigenproblem"): "internal_eigensolver",
                ("solveur.core.solvers.linear", "solve_complex"): "complex_linear_solver",
                ("solveur.core.analyses.prepared_dynamic_system", "prepare"): "prepared",
                ("solveur.core.analyses.modal_basis", "from_prepared"): "modal_basis",
            }
            key = counts.get((module, name))
            if key is not None:
                self.native_counts[key] += 1
        if event != "return" or result is None:
            return
        if (module, name) == ("solveur.core.analyses.prepared_dynamic_system", "prepare"):
            self.prepared = dict(
                dof_signature=result.dof_signature, free=result.free_dof_indices.tolist(),
                K_global=sparse_snapshot(result.stiffness_full), M_global=sparse_snapshot(result.mass_full),
                K_ff=sparse_snapshot(result.stiffness), M_ff=sparse_snapshot(result.mass),
                operator_identity=result.operator_identity,
            )
        if (module, name) == ("solveur.core.analyses.modal_basis", "from_prepared"):
            self.basis = dict(
                modes_free=result.modes.tolist(), eigenvalues_s_2=result.eigenvalues.tolist(),
                projected_mass=result.projected_mass.tolist(), projected_stiffness=result.projected_stiffness.tolist(),
                clusters=result.clusters, validation_status=result.validation_status, extraction=result.extraction,
            )
        if (module, name) == ("solveur.core.analyses.modal_basis", "project_harmonic_excitation"):
            self.projected_forces.append(dict(frequency_hz=frame.f_locals["frequency_hz"],
                                              real=result.real.tolist(), imag=result.imag.tolist()))

    def document(self):
        return dict(native_counts=self.native_counts, sparse_to_dense=self.conversions,
                    prepared=self.prepared, basis=self.basis, projected_forces=self.projected_forces)


def main():
    if os.environ.get("QF_L03_B2_SUPERVISED") != "1" or os.environ.get("QF_SOLVER_NO_NATIVE_EXECUTION"):
        raise RuntimeError("Authorized Windows Job launch required")
    frozen = read(HERE / "EXECUTION_MANIFEST.json")
    assert frozen["baseline"] == BASE and frozen["product_tree"] == TREE and frozen["source_tree"] == SRC
    assert all(sha(HERE / name) == value for name, value in frozen["sha256"].items())
    assert sha(ROOT / "ci-wheel/direct" / frozen["wheel_filename"]) == WHEEL
    assert frozen["harmonic_public_call_budget"] == 1
    provenance = read(HERE / "PREFLIGHT.json")
    assert provenance["baseline"] == BASE and provenance["public_calls_during_preflight"] == 0
    assert provenance["b1_owner"]["status"] == "VERIFIED"
    assert not Path.cwd().is_relative_to(REPO)
    book = importlib.metadata.distribution("qf-solver")
    prefix = Path(sys.prefix).resolve()
    site_path = Path(book.locate_file("")).resolve()
    assert site_path.is_relative_to(prefix)
    for name, digest in read(HERE / "evidence/WHEEL_PAYLOAD_SHA256.json").items():
        candidate = prefix / name.split(".data/data/", 1)[1] if ".data/data/" in name else site_path / name
        assert candidate.resolve().is_relative_to(prefix) and sha(candidate) == digest
    assert {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()} == provenance["dependencies"]

    import qf_solver
    import solveur
    from threadpoolctl import threadpool_info

    origins = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    assert origins == provenance["import_origins"]
    threadpools = threadpool_info()
    assert threadpools and all(pool["num_threads"] == 1 for pool in threadpools)
    model = qf_solver.load_model(HERE / "TET4_HARMONIC.json")
    assert list(model.analysis.parameters["frequencies_hz"]) == [case["input_hz"] for case in read(HERE / "FREQUENCIES.json")]
    assert len(model.analysis.parameters["frequencies_hz"]) == 4 and model.dof_manager().ndof == 12
    assert model.analysis.parameters["rayleigh_alpha"] == model.analysis.parameters["rayleigh_beta"] == 0
    import json
    from datetime import datetime, timezone

    marker = ROOT / "HARMONIC_INVOCATION.json"
    call_record = dict(manifest_sha256=sha(HERE / "EXECUTION_MANIFEST.json"), baseline=BASE,
                       public_entry="qf_solver.solve_model", reserved_at_utc=datetime.now(timezone.utc).isoformat(),
                       imports=origins, blas_threadpools=threadpools)
    with marker.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(call_record, stream, indent=2)
        stream.write("\n")
    save(HERE / "evidence/CALL_RESERVATION.json", call_record)
    observer = Observations()
    error = None
    started = time.monotonic()
    sys.setprofile(observer.step)
    try:
        result = qf_solver.solve_model(model, source_sha=BASE)
    except Exception as caught:
        error = dict(type=type(caught).__name__, message=str(caught))
        raise
    finally:
        sys.setprofile(None)
        save(HERE / "evidence/NATIVE_TRACE.json", dict(
            **observer.document(), elapsed_seconds=time.monotonic() - started, error=error))
    qf_solver.save_result(result, HERE / "evidence/NATIVE_RESULT.json")
    assert observer.prepared["free"] == FREE
    assert observer.native_counts == dict(harmonic_route=1, autonomous_modal_solver=0, internal_eigensolver=1,
                                          complex_linear_solver=4, prepared=1, modal_basis=1)
    assert len(observer.projected_forces) == 4
    print("One public modal_superposition call completed on the frozen four-point grid.")


if __name__ == "__main__":
    main()
