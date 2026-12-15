"""Arithmetic of the archived systems. Refinement is the sole source of substitutions."""

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from common import FINE, HOME, digest, inf, load, no_product, origin, read, registered_inputs, save
from residuals import DEN, ONE, integer, precision
from scipy import sparse
from scipy.sparse.linalg import eigsh, splu


def open_system(tag):
    base, key, prior, _ = origin(tag)
    src = base / key
    p = read(src / "primary.npz")
    A = sparse.load_npz(src / "reduced.npz").tocsr()
    K = sparse.load_npz(src / "K.npz").tocsr()
    T = sparse.load_npz(src / "transform.npz").tocsr()
    assert all(M.has_canonical_format for M in (A, K, T))
    free, fix = p["free"], p["fixed"]
    assert np.array_equal(np.sort(np.r_[free, fix]), np.arange(len(p["u"])))
    assert np.array_equal(T.indices, np.arange(len(free))) and np.array_equal(T.nonzero()[0], free)
    assert np.all(T.data == 1) and np.all(p["offset"] == 0) and np.all(p["u"][fix] == 0)
    assert np.array_equal(p["audit_f"], p["f"])
    b = p["f"][free] - K[free, :][:, fix] @ p["u"][fix]
    assert np.array_equal(b, p["rhs"])
    sub = K[free, :][:, free]
    assert ((0.5 * (sub + sub.T)) != A).nnz == 0 and (A != A.T).nnz == 0
    assert A.shape == (31007, 31007) and K.shape == (31590, 31590)
    nodal, component = np.indices(p["dofs"].shape)
    d = np.empty(len(p["u"]), dtype=int)
    nodes = d.copy()
    d[p["dofs"].ravel()] = component.ravel()
    nodes[p["dofs"].ravel()] = nodal.ravel()
    return p, A, K, b, d[free], nodes[free], prior


class Dyadic:
    def __init__(self, A, b):
        self.A = A
        self.entries = list(map(integer, A.data))
        self.ptr = A.indptr.tolist()
        self.cols = A.indices.tolist()
        self.rhs = [integer(x) * ONE for x in b]

    def product(self, terms):
        coeff = [list(map(integer, x)) for x in terms]
        u = [sum(values) for values in zip(*coeff, strict=True)]
        return [
            sum(ai * u[j] for ai, j in zip(self.entries[lo:hi], self.cols[lo:hi]) if u[j])
            for lo, hi in zip(self.ptr, self.ptr[1:])
        ]

    def residual(self, terms):
        return np.array([(b - x) / DEN for b, x in zip(self.rhs, self.product(terms))])


def rounded(terms):
    return np.fromiter((math.fsum(xs) for xs in zip(*terms, strict=True)), dtype=float, count=len(terms[0]))


def metrics(A, b, terms, r):
    x = rounded(terms)
    # Archived B1 uses a 1 m characteristic length for rotations.
    den = max(inf(b), inf(b - r))
    rowabs = abs(A) @ abs(x) + abs(b)
    safe = np.divide(abs(r), rowabs, out=np.zeros_like(r), where=rowabs != 0)
    assert not np.any((rowabs == 0) & (r != 0))
    norm = inf(np.asarray(abs(A).sum(1)).ravel())
    csr = b - A @ x
    rhs_norm = np.linalg.norm(b)
    return dict(
        B1=inf(r) / den,
        abs_inf=inf(r),
        abs_l2=np.linalg.norm(r),
        rhs_relative_l2=np.linalg.norm(r) / rhs_norm,
        denominator=den,
        normwise=inf(r) / (norm * inf(x) + inf(b)),
        componentwise=inf(safe),
        B1_single_csr=inf(csr) / max(inf(b), inf(b - csr)),
        B1_single_dyadic=None,
        zero_component_denominators=int((rowabs == 0).sum()),
    )


def dof_stats(p, components, nodes, r):
    x, y = p["xyz"][nodes, :2].T
    band = np.minimum.reduce([x, 1 - x, y, 0.8 - y]) < 0.025 - 1e-14
    out = {}
    for i, k in enumerate(("UX", "UY", "UZ", "RX", "RY", "RZ")):
        out[k] = {}
        for name, zone in [("all", x >= 0), ("band25", band), ("interior25", ~band)]:
            use = (components == i) & zone
            rr = r[use]
            out[k][name] = dict(count=int(use.sum()), abs_inf=inf(rr), abs_l2=np.linalg.norm(rr))
    return out


def scaling(A):
    diag = A.diagonal()
    assert np.all(diag > 0)
    d = np.exp2(np.rint(-0.5 * np.log2(diag)))
    D = sparse.diags(d, format="csr")
    B = (D @ A @ D).tocsr()
    assert (B != B.T).nnz == 0 and np.all(np.isfinite(B.data))
    assert np.array_equal(B.data, (D @ A @ D).data)
    return d, B


def comparison_inverse(M):
    """Approximate absolute triangular comparison. Overflow is reported."""
    rhs = np.empty(M.shape[0])
    for i, (lo, hi) in enumerate(zip(M.indptr, M.indptr[1:])):
        js = M.indices[lo:hi]
        vals = M.data[lo:hi]
        mask = js < i
        rhs[i] = 1 + np.dot(np.abs(vals[mask]), rhs[js[mask]])
        if not np.isfinite(rhs[i]):
            return None
    return inf(rhs)


def audit(tag, out):
    no_product()
    t = time.perf_counter()
    p, A, K, b, d, nodes, prior = open_system(tag)
    input_seconds = time.perf_counter() - t
    old = p["u"][p["free"]].copy()
    exact = Dyadic(A, b)
    r = exact.residual([old])
    summary = metrics(A, b, [old], r)
    native = p["native_residual"][p["free"]]
    full = Dyadic(K, p["f"])
    r_global = full.residual([p["u"]])[p["free"]]
    np.testing.assert_array_equal(-native, (p["f"] - K @ p["u"])[p["free"]])
    np.testing.assert_array_equal(-r_global, read(prior / "residual.npz")["dyadic"][p["free"]])
    B1old = load(prior / "review.json")["metrics"]["residual"]
    assert abs(inf(native) / max(inf(b), inf(b + native)) - B1old) < 1e-17
    D, B = scaling(A)
    v = old / D
    rayleigh = (v @ (B @ v)) / (v @ v)
    val, x = eigsh(B, k=1, which="LA", v0=np.random.default_rng(413).normal(size=len(b)), tol=1e-7, maxiter=300)
    # Restrict the conditioning audit to matvecs. The Rayleigh quotient only
    # supplies a lower estimate of the condition number under SPD.
    result = dict(
        tag=tag,
        initial=summary,
        historical_B1=B1old,
        global_B1_dyadic=inf(r_global) / max(inf(b), inf(b - r_global)),
        global_vs_reduced_residual_inf=inf(r_global - r),
        Kff_sym_difference_inf=inf((K[p["free"], :][:, p["free"]] - A).data),
        dofs=dof_stats(p, d, nodes, r),
        precision=precision(),
        load_seconds=input_seconds,
        structure=dict(
            global_csr=list(K.shape),
            global_nnz=K.nnz,
            reduced_csr=list(A.shape),
            reduced_nnz=A.nnz,
            fixed=len(p["fixed"]),
            condensed=2 * len(p["conn"]),
            symmetric=True,
            scale_min=D.min(),
            scale_max=D.max(),
            diag_ranges={
                k: [A.diagonal()[d == i].min(), A.diagonal()[d == i].max()]
                for i, k in enumerate(("UX", "UY", "UZ", "RX", "RY", "RZ"))
            },
        ),
        conditioning=dict(
            lambda_max_scaled_ritz=val[0],
            scaled_ritz_residual=np.linalg.norm(B @ x[:, 0] - val[0] * x[:, 0]),
            native_trial_rayleigh_scaled=rayleigh,
            scaled_kappa_lower_indicator=val[0] / rayleigh,
            native_trial_rayleigh=(old @ (A @ old)) / (old @ old),
            kappa_lower_indicator=A.diagonal().max() / ((old @ (A @ old)) / (old @ old)),
        ),
    )
    out.mkdir()
    np.savez_compressed(
        out / "residuals.npz",
        dyadic=r,
        csr_reduced=b - A @ old,
        dyadic_global=r_global,
        csr_global=-native,
        component=d,
        node=nodes,
    )
    save(out / "audit.json", result)
    print(tag, "audit", summary, result["conditioning"], flush=True)


def refine(tag, out):
    no_product()
    gate = registered_inputs()
    assert tag in FINE and gate["backend"] == "SciPy 1.15.2 SuperLU splu"
    assert out == HOME / "solves" / tag
    assert (HOME / "history/review.json").is_file() and (HOME / "audits" / tag / "audit.json").is_file()
    out.mkdir(parents=True, exist_ok=False)
    t = time.perf_counter()
    p, A, K, b, d, nodes, prior = open_system(tag)
    load_seconds = time.perf_counter() - t
    old = p["u"][p["free"]].copy()
    D, B = scaling(A)
    exact = Dyadic(A, b)
    r0 = exact.residual([old])
    r = r0.copy()
    terms = [old]
    rows = [dict(step=0, **metrics(A, b, terms, r))]
    save(out / "factor-start.json", dict(tag=tag, gate=digest(HOME / "gate.json"), factorizations=1))
    t = time.perf_counter()
    F = splu(
        B.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"Equil": False, "SymmetricMode": True}
    )
    seconds = time.perf_counter() - t
    save(out / "factor-end.json", dict(seconds=seconds, nnz_L=F.L.nnz, nnz_U=F.U.nnz))
    pivot = F.U.diagonal()
    assert np.all(np.isfinite(pivot)) and np.all(pivot != 0)
    count = 0
    for step in range(1, 7):
        save(out / f"substitution-{step:02d}-start.json", dict(step=step, rhs_inf=inf(D * r)))
        t = time.perf_counter()
        update = D * F.solve(D * r)
        sub_seconds = time.perf_counter() - t
        assert np.all(np.isfinite(update))
        terms.append(update)
        before = r
        r = exact.residual(terms)
        row = dict(
            step=step,
            seconds=sub_seconds,
            delta_inf=inf(update),
            delta_l2=np.linalg.norm(update),
            contraction=inf(r) / inf(before) if inf(before) > 0 else None,
            **metrics(A, b, terms, r),
        )
        rows.append(row)
        save(out / f"substitution-{step:02d}-end.json", row)
        np.savez_compressed(out / f"step-{step:02d}.npz", update=update, residual=r)
        print(tag, row, flush=True)
        count = step
        if step >= 3 and row["B1"] <= 1e-10 and inf(update) <= 1e-9 * inf(rounded(terms[1:])):
            break
        if not inf(r):
            break
        if step >= 3 and rows[-1]["B1"] >= rows[-2]["B1"] >= rows[-3]["B1"]:
            break
    x = rounded(terms)
    corrected = rounded(terms[1:])
    rows[-1]["B1_single_dyadic"] = metrics(A, b, [x], exact.residual([x]))["B1"]
    Kdelta = np.array([v / DEN for v in exact.product(terms[1:])])
    energy = math.fsum(corrected * Kdelta)
    dual = math.fsum(corrected * r0)
    same = np.array_equal(F.perm_r, F.perm_c)
    L = F.L.tocsr()
    U = F.U.tocsr()
    factor_asymmetry = inf((U - sparse.diags(pivot) @ L.T).data) / inf(U.data) if same else None
    comp_row = comparison_inverse(L)
    rev = np.arange(len(b) - 1, -1, -1)
    comp_col = comparison_inverse(L.T.tocsr()[rev, :][:, rev])
    indicator = None
    if same and pivot.min() > 0 and comp_row is not None and comp_col is not None:
        indicator = (comp_row * comp_col) / pivot.min()
        if not np.isfinite(indicator):
            indicator = None
    response = []
    for step in range(count):
        v = terms[step + 1] / D
        rhs = (r0 if step == 0 else read(out / f"step-{step:02d}.npz")["residual"]) * D
        response.append(np.linalg.norm(v) / np.linalg.norm(rhs) if np.any(rhs) else 0)
    global_system = Dyadic(K, p["f"])

    def expand(v):
        full = np.zeros_like(p["u"])
        full[p["free"]] = v
        return full

    gr = global_system.residual([expand(a) for a in terms])[p["free"]]
    assert np.array_equal(expand(terms[0]), p["u"])
    np.savez_compressed(
        out / "solution.npz",
        global_final_r=gr,
        terms=np.array(terms),
        rounded=x,
        delta=corrected,
        final_r=r,
        start_r=r0,
        free=p["free"],
        fixed=p["fixed"],
        Kdelta=Kdelta,
    )
    save(
        out / "summary.json",
        dict(
            tag=tag,
            load_seconds=load_seconds,
            factor_seconds=seconds,
            substitutions=count,
            rows=rows,
            corrected_global_B1=inf(gr) / max(inf(b), inf(b - gr)),
            global_vs_reduced_corrected_inf=inf(gr - r),
            initial_extended=dof_stats(p, d, nodes, r0),
            final_extended=dof_stats(p, d, nodes, r),
            energy=energy,
            dual=dual,
            energy_identity_relative=abs(energy - dual) / max(abs(energy), abs(dual)),
            energy_distance=math.sqrt(max(0, energy)),
            factor_nnz_L=L.nnz,
            factor_nnz_U=U.nnz,
            factors=dict(
                positive_pivots=int((pivot > 0).sum()),
                min_pivot=pivot.min(),
                max_pivot=pivot.max(),
                identical_permutations=same,
                U_vs_DLT=factor_asymmetry,
                comparison_row=comp_row,
                comparison_col=comp_col,
                inverse_comparison_estimate=indicator,
                inverse_response_lower_indicators=response,
            ),
            relative_delta_l2=np.linalg.norm(corrected) / np.linalg.norm(old),
            public_calls=0,
            new_assemblies=0,
        ),
    )
    no_product()


if __name__ == "__main__":
    mode, tag = sys.argv[1:]
    assert tag in FINE
    if mode == "audit":
        audit(tag, HOME / "audits" / tag)
    elif mode == "refine":
        refine(tag, HOME / "solves" / tag)
    else:
        raise ValueError(mode)
