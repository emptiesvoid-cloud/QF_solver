"""Exactly one unshifted sparse LU per archived reduced matrix. No load or response is read here."""

from pathlib import Path
import sys
import hashlib
import json
import numpy as np
from scipy import __version__ as scipy_version
from scipy.sparse.linalg import eigsh, ArpackNoConvergence, LinearOperator, splu

sys.path.insert(0, str(Path(__file__).parent))
from common import read, save, info, source, Products


class Cap(Exception):
    pass


def digest(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def solve_spectrum(home, out, o):
    S = source(home / "inputs", o)
    mv = Products(out, o)
    path = out / f"inverse{o}.jsonl"
    record = dict(
        operator=o,
        scipy=scipy_version,
        environment=info(),
        shape=S.shape,
        nnz=S.nnz,
        hash=[digest(t) for t in (S.indptr, S.indices, S.data)],
        shift=0.0,
        seed=340415,
    )
    count = 0

    def log(**row):
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row) + "\n")

    # Persistent, exclusive attempt marker before the only call.
    save(home / f"LU{o}.lock.json", record)
    log(kind="begin", operator=o)
    try:
        lu = splu(
            S,
            permc_spec="NATURAL",
            diag_pivot_thresh=0.0,
            options={"Equil": False, "SymmetricMode": True, "IterRefine": "NOREFINE"},
        )
    except RuntimeError as err:
        log(kind="factor_failure", error=str(err))
        record.update(status="LU_FAILURE", inverse=0, triangular=0, ordinary=0)
        np.savez_compressed(out / f"pairs{o}.npz", values=np.empty(0), vectors=np.empty((1440, 0)))
        save(out / f"run{o}.json", record)
        return
    record.update(
        L_nnz=lu.L.nnz,
        U_nnz=lu.U.nnz,
        perm_rows=int(np.count_nonzero(lu.perm_r != np.arange(1440))),
        min_U=float(min(lu.U.diagonal())),
        max_U=float(max(lu.U.diagonal())),
    )
    log(kind="factored", operator=o)

    def inverse(v):
        nonlocal count
        if count >= 128:
            raise Cap()
        assert v.shape == (1440,) and np.all(np.isfinite(v))
        count += 1
        log(kind="before", index=count, input_sha256=digest(v))
        w = lu.solve(v)
        log(kind="after", index=count, output_sha256=digest(w), passes=2)
        return w

    action = LinearOperator(S.shape, matvec=inverse, dtype=np.float64)
    seed = np.random.Generator(np.random.PCG64(340415)).standard_normal(1440)
    try:
        mu, V = eigsh(action, k=12, ncv=64, v0=seed, which="LM", tol=1e-13, maxiter=6)
        status = "RETURNED"
    except ArpackNoConvergence as exc:
        mu, V = exc.eigenvalues, exc.eigenvectors
        status = "PARTIAL"
    except (Cap, RuntimeError) as exc:
        log(kind="stop", reason=repr(exc))
        mu, V = np.empty(0), np.empty((1440, 0))
        status = "STOP"
    sort = np.argsort(abs(1 / mu))
    values = 1 / mu[sort]
    V = V[:, sort]
    assert len(values) <= 12
    np.savez_compressed(out / f"pairs{o}.npz", values=values, vectors=V)
    raw = mv.apply(S, V, "direct_eigen_residual") - V * values
    record.update(
        status=status,
        inverse=count,
        triangular=2 * count,
        ordinary=mv.n,
        values=values,
        residual=np.linalg.norm(raw, axis=0),
        orthogonality=float(np.linalg.norm(V.T @ V - np.eye(len(values)))),
    )
    save(out / f"run{o}.json", record)
    print(o, status, len(values), count, 2 * count, flush=True)


if __name__ == "__main__":
    home, out = map(Path, sys.argv[1:3])
    assert read(home / "checkdata/archive.json")["ok"] and scipy_version == "1.15.2"
    assert not list(home.glob("LU*.lock.json"))
    for op in (0, 1):
        solve_spectrum(home, out, op)
