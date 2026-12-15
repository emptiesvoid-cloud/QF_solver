"""Reproduce the four readings before any permitted inverse operator is created."""

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import (
    L,
    P,
    free,
    idx,
    conn,
    dofs,
    scale,
    loads,
    sparse_norm,
    peak,
    info,
    read,
    save,
    assemble,
    physical_geometry,
    reading,
    cube,
    wrench,
    authenticate,
    Products,
)
from certificate import certify

home, out = map(Path, sys.argv[1:3])
root = home / "inputs"
authenticate(root)
geo = cube(home / "study/geometry.npz")
X = geo["X"]
assert peak(X - physical_geometry()) <= 1e-14
baseline = read(home / "study/results.json")
r = dict(environment=info(), operators={}, directions={}, states={})
U, F, K, raw, ops = {}, {}, [], [], []
for o in (0, 1):
    mv = Products(out, o)
    T = geo["T"][o]
    blocks = T[:, None].transpose(0, 1, 3, 2) @ geo["planar"] @ T[:, None]
    ops.append(blocks)
    al = cube(root / "FY" / f"K{o}" / "elements.npz")["K" if o else "Ke"]
    A = assemble(al)
    blockerr = sparse_norm(A - assemble(blocks.sum(1))) / sparse_norm(A)
    assert blockerr < 1e-10
    for j, c in enumerate(loads):
        v, B, R = reading(root, c, o)
        assert B.shape == (1470, 1470) and R.shape == (1440, 1440)
        assert np.array_equal(v["xyz"], X) and np.array_equal(v["conn"], conn) and np.array_equal(v["dofs"], dofs)
        assert np.array_equal(v["free"], free) and np.array_equal(v["fixed"], np.arange(30))
        assert np.array_equal(al, cube(root / c / f"K{o}" / "elements.npz")["K" if o else "Ke"])
        assert sparse_norm(A - B) / sparse_norm(A) < 1e-10 and sparse_norm(B - B.T) / sparse_norm(A) < 1e-10
        rawfree = B[30:, 30:]
        assert (R - 0.5 * (rawfree + rawfree.T)).nnz == 0 and (R - R.T).nnz == 0
        if not j:
            K.append(R)
            raw.append(rawfree)
        assert (R - K[o]).nnz == 0
        u, f = v["u"], v["f"]
        target = np.zeros((245, 6))
        target[240:, j + 1] = P * np.array([1, 2, 2, 2, 1]) / 8
        assert np.array_equal(F.setdefault(c, f), f) and peak(f - target.ravel()) / P < 1e-10
        assert not peak(u[:30]) and not peak(v["offset"]) and np.array_equal(f[free], v["rhs"])
        U[c, o] = u
        y = mv.apply(R, u[30:], c + " reduced")
        den = max(peak(y * scale[free]), peak(f[free] * scale[free]))
        res = peak((y - f[30:]) * scale[30:]) / den
        force = mv.apply(B, u, c + " full") - f
        reaction = peak((force[:30] - v["reactions"][:30]) * scale[:30]) / P
        tau = wrench(X, v["reactions"] + f)
        mm = np.linalg.norm(tau[3:]) / (P * L)
        C = f @ u
        b4c = baseline["states"][c + str(o)]
        assert max(res, reaction, abs(mm - b4c["moment_over_PL"]), abs(C / b4c["W_J"] - 1)) < 1e-8
        assert (mm > 1e-8) == (o == 0)
        r["states"][c + str(o)] = dict(
            api=b4c["api"],
            policy=b4c["policy"],
            C=C,
            moment=mm,
            residual=res,
            force=np.linalg.norm(tau[:3]) / P,
            reaction=reaction,
        )
    cert = certify(root, o, al, X[conn] if o else X[conn] + geo["d"], R)
    r["operators"][str(o)] = dict(assembly_gap=blockerr, nnz=R.nnz, products=mv.n, certificate=cert)
    print("Operator", o, "certificate", cert["certified"], cert["lower_m"], cert["assembly_error"], flush=True)
for c in loads:
    u0, u1 = U[c, 0], U[c, 1]
    dc = F[c] @ (u1 - u0)

    def bilinear(x, a, y):
        return np.einsum("ei,ebij,ej->b", x[idx], a, y[idx], optimize=True)

    terms = bilinear(u1, ops[0] - ops[1], u0)
    # Exact same support, local actions only.
    energies = np.array([[0.5 * bilinear(x, z, x) for z in ops] for x in (u0, u1)])
    archived = cube(home / "study" / (c + ".npz"))["energy"].sum(-1)
    gap = np.max(abs(energies - archived) / archived.sum(-1, keepdims=True))
    ref = baseline["directions"][c]
    residuals = []
    skew = 0.0
    for o, x in enumerate((u0, u1)):
        ke = cube(root / c / f"K{o}" / "elements.npz")["K" if o else "Ke"]
        g = np.zeros(1470)
        np.add.at(g, idx, np.einsum("eij,ej->ei", ke, x[idx]))
        residuals.append(g[30:] - F[c][30:])
        if o == 1:
            skew = np.einsum("ei,eij,ej->", u1[idx], ke - ke.transpose(0, 2, 1), u0[idx])
    corr = -u1[30:] @ residuals[0] + u0[30:] @ residuals[1] + skew
    close = abs(terms.sum() + corr - dc) / abs(dc)
    assert max(gap, close, peak(terms - ref["blocks_J"]) / abs(dc), abs(dc / ref["change_J"] - 1)) < 1e-8
    r["directions"][c] = dict(delta=dc, blocks=terms, closure=close, correction=corr, energy_gap=gap, energies=energies)
r["ok"] = True
save(out / "archive.json", r)
