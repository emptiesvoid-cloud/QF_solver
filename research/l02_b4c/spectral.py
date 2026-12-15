"""Limited trial spaces and sparse actions. No shift-invert, global factor, resampling or load solve."""

from pathlib import Path
import sys
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.sparse import load_npz

sys.path.insert(0, str(Path(__file__).parent))
from mechanics import (
    L,
    scale,
    free,
    loads,
    idx,
    names,
    scaled,
    sparse_norm,
    peak,
    info,
    save,
    table,
    cube,
    smooth_frame,
    evaluate_energy,
    authenticate,
)

home, out = map(Path, sys.argv[1:3])
root = home / "inputs"
authenticate(root)
geo = cube(home / "study/geometry.npz")
X = geo["X"]
T = geo["T"]
plan = geo["planar"]
output = dict(environment=info(), operators={})
tables = []
history = []
vectors = {}
s = X[:, 0] / L
profiles = {"span": s**2}
for loc in (12, 24, 36):
    profiles[f"hat{loc}"] = np.maximum(0, 1 - np.abs(s * 48 - loc) / 4)
tests = {}
for label, shape in profiles.items():
    for key in ("Y", "Z", "torsion", "drill"):
        a = np.zeros((245, 6))
        if key in ("Y", "Z"):
            a[:, 1 if key == "Y" else 2] = shape
        elif key == "torsion":
            a[:, 3] = shape / L
            a[:, :3] = np.cross(a[:, 3:], X)
        else:
            a[:, 3:] = (
                shape[:, None]
                * np.array([smooth_frame(x[0], 0.02794 * (i % 5 / 4 - 0.5))[2] for i, x in enumerate(X)])
                / L
            )
        assert not peak(a[:5])
        tests[key + "_" + label] = a.ravel() / scale
for case in loads:
    for op in range(2):
        u = cube(root / case / ("K" + str(op)) / "primary.npz")["u"]
        tests[case + str(op)] = u / scale
    tests[case + "_delta"] = tests[case + "1"] - tests[case + "0"]


def orthogonal(v):
    # Rank filtering in a tiny trial subspace. Never form a dense system operator.
    norms = np.linalg.norm(v, axis=0)
    v = v[:, norms > 0] / norms[norms > 0]
    gram = v.T @ v
    w, z = np.linalg.eigh((gram + gram.T) / 2)
    ok = w > 1e-12 * w.max()
    return v @ (z[:, ok] / np.sqrt(w[ok]))


def diagnostics(A):
    diag = A.diagonal()
    absrow = np.asarray(abs(A).sum(1)).ravel()
    return dict(
        order=A.shape[0],
        nnz=A.nnz,
        inf_norm=absrow.max(),
        max_entry=peak(A.data),
        min_nonzero=float(np.min(np.abs(A.data[A.data != 0]))),
        min_diag=diag.min(),
        max_diag=diag.max(),
        diagonal_spread=diag.max() / diag.min(),
        zero_rows=int(np.sum(absrow == 0)),
        graph_components=int(connected_components(A, directed=False, return_labels=False)),
        skew_relative=sparse_norm(A - A.T) / sparse_norm(A),
    )


for op in range(2):
    key = "K" + str(op)
    folder = root / "FY" / key
    full = scaled(load_npz(folder / "K.npz"), np.arange(1470))
    S = scaled(load_npz(folder / "reduced.npz"), free)
    full.eliminate_zeros()
    S.eliminate_zeros()
    result = output["operators"][key] = dict(full=diagnostics(full), reduced=diagnostics(S))
    norm = result["reduced"]["inf_norm"]
    diag = S.diagonal()
    assert diag.min() > 0 and result["reduced"]["skew_relative"] <= 1e-10
    count = [0]

    def mv(q):
        count[0] += q.shape[1] if q.ndim > 1 else 1
        assert count[0] <= 960
        return S @ q

    def trial(label, q, y, family):
        value = q @ y / (q @ q)
        v = np.zeros(1470)
        v[free] = q * scale[free]
        a = (T[op] @ v[idx][..., None])[:, :, 0]
        part = evaluate_energy(a, plan.transpose(1, 0, 2, 3), a).sum(axis=1)
        gap = abs(part.sum() - q @ y) / abs(q @ y)
        rel = np.linalg.norm(y - value * q) / np.linalg.norm(q) / abs(value)
        tables.append(
            dict(
                operator=key,
                field=label,
                family=family,
                rayleigh=value,
                relative=value / norm,
                residual_relative=rel,
                bound_inf=norm * peak(q) / peak(y),
                partition_gap=gap,
                **dict(zip(names, part / part.sum())),
                converged=bool(family == "Ritz" and rel <= 1e-6),
            )
        )
        vectors[key + "_" + label] = q
        return value, rel

    for label, q in tests.items():
        trial(label, q[free], mv(q[free]), "archived" if label[:2] in loads else "synthetic")
    Q = orthogonal(
        np.column_stack([tests[k][free] for k in ("FY" + str(op), "FZ" + str(op), "torsion_span", "drill_span")])
    )
    Y = mv(Q)
    previous = None
    yp = None
    for step in range(220):
        small = Q.T @ Y
        lam, z = np.linalg.eigh((small + small.T) / 2)
        Q = Q @ z
        Y = Y @ z
        res = Y - Q * lam
        rho = np.linalg.norm(res, axis=0) / np.abs(lam)
        if step % 10 == 0 or step == 219:
            for n in range(4):
                history.append(
                    dict(
                        operator=key,
                        iteration=step,
                        mode=n,
                        rayleigh=lam[n],
                        residual=rho[n],
                        products_including_probes=count[0],
                    )
                )
        if step == 219 or np.all(rho <= 1e-6):
            break
        direction = res / diag[:, None]
        if previous is None:
            span = Q
        else:
            span = orthogonal(np.column_stack([Q, previous]))
        direction -= span @ (span.T @ direction)
        direction -= span @ (span.T @ direction)
        Z = orthogonal(direction)
        V = np.column_stack([Q, Z])
        Yall = np.column_stack([Y, mv(Z)])
        if previous is not None:
            V = np.column_stack([V, previous])
            Yall = np.column_stack([Yall, yp])
        # Solve the projected problem with an orthonormal basis of at most 12 vectors.
        lengths = np.linalg.norm(V, axis=0)
        V = V / lengths
        Yall = Yall / lengths
        gram = V.T @ V
        lam0, H = np.linalg.eigh(0.5 * (gram + gram.T))
        keep = lam0 > 1e-10 * lam0.max()
        W = H[:, keep] / np.sqrt(lam0[keep])
        M = (V @ W).T @ (Yall @ W)
        _, H = np.linalg.eigh(0.5 * (M + M.T))
        coeff = W @ H[:, :4]
        previous = V[:, 4:] @ coeff[4:]
        yp = Yall[:, 4:] @ coeff[4:]
        nz = np.linalg.norm(previous, axis=0) > 1e-12
        previous = previous[:, nz]
        yp = yp[:, nz]
        Q = V @ coeff
        Y = Yall @ coeff
    # Fresh products for final residuals, to avoid recursive cancellation.
    Y = mv(Q)
    entries = [trial("Ritz" + str(n), Q[:, n], Y[:, n], "Ritz") for n in range(4)]
    result.update(
        products=count[0],
        probe_count=len(tests),
        ritz_count=4,
        iterations=step + 1,
        orthogonality=peak(Q.T @ Q - np.eye(4)),
        residuals=[v[1] for v in entries],
        ritz_values=[v[0] for v in entries],
        converged=sum(int(v[1] <= 1e-6) for v in entries),
        status="NOT_CERTIFIED",
    )
    print(key, count[0], entries, flush=True)
table(out / "RAYLEIGH.csv", tables)
table(out / "RITZ_HISTORY.csv", history)
np.savez_compressed(out / "trials.npz", **vectors)
save(out / "spectral.json", output)
