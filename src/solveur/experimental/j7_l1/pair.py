"""Three-section L1 patch, with 36 nodal translations in a material frame.

The caller supplies 70 decimal digits. The vector convention uses engineering
shears xy, yz and xz. K is the Hessian of half the internal work.
"""

from decimal import Decimal as D
from fractions import Fraction
from itertools import product
import numpy as np

ZERO = D(0)
ONE = D(1)
NDOF = 36
SIGNS = ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))
TR = np.array([ONE, ONE, ONE, ZERO, ZERO, ZERO], dtype=object)


def scalar(n):
    v = Fraction(n)
    return D(v.numerator) / D(v.denominator)


def matrix(rows):
    return np.vectorize(scalar, otypes=[object])(np.array(rows, dtype=object))


def zeros(*shape):
    return np.full(shape, ZERO, dtype=object)


def norm(a):
    d = np.asarray(a, dtype=object).ravel()
    return (d @ d).sqrt()


def normal(a):
    size = norm(a)
    if size <= D("1e-40"):
        raise ValueError("Undefined material frame")
    return a / size


def nearzero(t):
    return norm(t) < D("1e-45")


def cross(x, y):
    return np.array([x[(i + 1) % 3] * y[(i + 2) % 3] - x[(i + 2) % 3] * y[(i + 1) % 3] for i in range(3)], dtype=object)


def frame_and_curvature(nodes):
    # Physical axes from edge directions. Never align with a world coordinate by a tolerance branch.
    if nodes.shape != (12, 3):
        raise ValueError("Expected three ordered sections")
    lines = nodes.reshape(3, 4, 3)
    mid = lines.sum(axis=1) / D(4)
    dz = lines[:, 2:, :] - lines[:, :2, :]
    ez = normal(dz.sum(axis=(0, 1)))
    chord = mid[2] - mid[0]
    ex = normal(chord - (chord @ ez) * ez)
    ey = normal(cross(ez, ex))
    Q = np.array([ex, ey, ez], dtype=object).T
    # r_world = Q r_material. Row vectors act on the right by Q.
    local = (nodes - mid[1]) @ Q
    zedges = dz @ Q
    if not nearzero(zedges[:, :, :2]) or np.min(zedges[:, :, 2]) <= 0:
        raise ValueError("Incompatible thickness direction")
    x = local.reshape(3, 4, 3)
    hs = np.array([(mid[j + 1] - mid[j]) @ ex for j in (0, 1)], dtype=object)
    if np.min(hs) <= 0 or not nearzero(x[:, :, 0] - x[:, 0:1, 0]):
        raise ValueError("Non-monotone or skew section")
    if not nearzero(x[:, :, 1] - x[:1, :, 1]) or not nearzero((x[2] - x[1]) / hs[1] - (x[1] - x[0]) / hs[0]):
        raise ValueError("Noncollinear rows. Three-point affine precision is not guaranteed.")
    # Rows act on the 36 translations in the material frame.
    U = zeros(3, NDOF)
    for i in range(3):
        U[i, 12 * i + 2 : 12 * (i + 1) : 3] = ONE / 4
    kappa = -D(2) * ((U[2] - U[1]) / hs[1] - (U[1] - U[0]) / hs[0]) / sum(hs)
    s = np.array([kappa * h * h / 8 for h in hs], dtype=object)
    to_local = zeros(NDOF, NDOF)
    for i in range(0, NDOF, 3):
        to_local[i : i + 3, i : i + 3] = Q.T
    return dict(local=local, frame=Q, T=to_local, h=hs, kappa=kappa, s=s)


def reference_derivatives(parent):
    d = zeros(8, 3)
    n = zeros(8)
    for node, sg in enumerate(SIGNS):
        t = [ONE + sg[j] * parent[j] for j in range(3)]
        n[node] = t[0] * t[1] * t[2] / 8
        for j in range(3):
            d[node, j] = sg[j] * t[(j + 1) % 3] * t[(j + 2) % 3] / 8
    return n, d


def invert_gradient(J):
    cof = np.array([cross(J[(i + 1) % 3], J[(i + 2) % 3]) for i in range(3)], dtype=object)
    det = J[0] @ cof[0]
    if det <= 0:
        raise ValueError("Nonpositive Jacobian")
    return det, cof / det  # J^(-T)


def strain_dir(v, g):
    return np.array(
        [
            v[0] * g[0],
            v[1] * g[1],
            v[2] * g[2],
            v[0] * g[1] + v[1] * g[0],
            v[1] * g[2] + v[2] * g[1],
            v[0] * g[2] + v[2] * g[0],
        ],
        dtype=object,
    )


def elastic(E, nu):
    mu = E / (2 * (1 + nu))
    k = E / (3 * (1 - 2 * nu))
    dev = zeros(6, 6)
    for j in range(6):
        dev[j, j] = 2 * mu if j < 3 else mu
    dev -= 2 * mu / 3 * np.outer(TR, TR)
    return dict(mu=mu, bulk=k, dev=dev, full=dev + k * np.outer(TR, TR))


def chol_solve(A, B):
    # Positive definite local 5x5 only. Multiple columns, no inverse.
    n = A.shape[0]
    if A.shape != (5, 5):
        raise ValueError("Element modes only")
    L = zeros(n, n)
    for j in range(n):
        diag = A[j, j] - L[j, :j] @ L[j, :j] if j else A[j, j]
        if diag <= 0:
            raise ValueError("Singular internal mode matrix")
        L[j, j] = diag.sqrt()
        for i in range(j + 1, n):
            v = A[i, j] - L[i, :j] @ L[j, :j] if j else A[i, j]
            L[i, j] = v / L[j, j]
    X = B.copy()
    for i in range(n):
        if i:
            X[i] -= L[i, :i] @ X[:i]
        X[i] /= L[i, i]
    for i in range(n - 1, -1, -1):
        if i < n - 1:
            X[i] -= L[i + 1 :, i] @ X[i + 1 :]
        X[i] /= L[i, i]
    return X


def points(nodes, cell):
    xyz = nodes[cell]
    unit = matrix([[1, 0, 0], [0, 1, 0], [0, 0, 1]])
    _, dc = reference_derivatives([ZERO] * 3)
    J = dc.T @ xyz
    invert_gradient(J)
    if not nearzero([J[0, 1], J[1, 0], J[2, 0], J[2, 1]]):
        raise ValueError("Unsupported local centre frame")
    px, py = J[0, 2] / J[0, 0], J[1, 2] / J[1, 1]
    trans = [normal(unit[2] - px * unit[0]), -unit[1], normal(py * unit[1] - unit[2]), -unit[0], unit[1], -unit[0]]
    if any(not nearzero([v @ J[i // 2]]) for i, v in enumerate(trans)):
        raise ValueError("Bad transverse mode")
    pts = []
    z = ONE / D(3).sqrt()
    for sign in product((-1, 1), repeat=3):
        q = np.array([z * i for i in sign], dtype=object)
        N, d = reference_derivatives(q)
        Jg = d.T @ xyz
        det, invT = invert_gradient(Jg)
        grad = d @ invT
        B = zeros(6, NDOF)
        for k, idn in enumerate(cell):
            for j in range(3):
                B[:, 3 * idn + j] = strain_dir(unit[j], grad[k])
        bubble = -D(2) * q[:, None] * invT
        M = np.array([strain_dir(v, bubble[i // 2]) for i, v in enumerate(trans)], dtype=object).T
        pts.append(dict(q=q, N=N, w=det, B=B, M=M))
    vol = sum(p["w"] for p in pts)
    mean = sum((p["w"] * p["M"] for p in pts), zeros(6, 6)) / vol
    div = sum((p["w"] * (TR @ p["B"]) for p in pts), zeros(NDOF)) / vol
    for p in pts:
        p["M"] = p["M"] - mean
    return dict(pts=pts, vol=vol, div=div, directions=np.array(trans, dtype=object))


def _tied_brick(data, material, s):
    """First eliminate five coordinates with the curvature coordinate tied."""
    dev = material["dev"]
    H = zeros(5, 5)
    C = zeros(5, NDOF)
    Kb = zeros(NDOF, NDOF)
    T = s / data["directions"][0, 2]
    pts = []
    for src in data["pts"]:
        M = src["M"].copy()
        # The thickness bubble oriented along -x contributes only to material xz.
        M[:5, 5] = ZERO
        w = src["w"]
        J = src["B"] + np.outer(M[:, 0], T)
        Z = M[:, 1:]
        H += w * ((Z.T @ dev) @ Z)
        C += w * ((Z.T @ dev) @ J)
        Kb += w * ((J.T @ dev) @ J)
        pts.append(dict(src, M=M, J=J, Z=Z))
    Kb += material["bulk"] * data["vol"] * np.outer(data["div"], data["div"])
    A = zeros(6, NDOF)
    A[0] = T
    A[1:] = -chol_solve(H, C)
    K = Kb + C.T @ A[1:]
    for p in pts:
        p["R"] = p["B"] + p["M"] @ A
    return dict(points=pts, H=H, T=T, A=A, K=K, div=data["div"], vol=data["vol"], directions=data["directions"])


def assemble(nodes, cells, E, nu):
    frame = frame_and_curvature(nodes)
    if len(cells) != 2 or cells[0] != [0, 4, 5, 1, 2, 6, 7, 3] or cells[1] != [4, 8, 9, 5, 6, 10, 11, 7]:
        raise ValueError("Expected a single ordered pair")
    frame["raw"] = [points(frame["local"], c) for c in cells]
    frame["material"] = elastic(E, nu)
    return frame


def recover(element, mat, v):
    # Material-frame input is the full 36-vector. Return internal force from virtual work
    # separately from condensed K to retain the effect of the prescribed coordinate.
    alpha = element["A"] @ v
    raw = []
    strains = []
    r = zeros(6)
    fbase = zeros(NDOF)
    div = element["div"] @ v
    for p in element["points"]:
        eu = p["B"] @ v
        e = eu + p["M"] @ alpha
        raw.append(eu)
        strains.append(e)
        d = div
        sd = mat["dev"] @ e
        stress = sd + mat["bulk"] * d * TR
        fbase += p["w"] * (p["B"].T @ stress)
        r += p["w"] * (p["M"].T @ sd)
    delta = element["T"] * r[0]
    return dict(
        alpha=alpha,
        strain=np.array(strains, dtype=object),
        q1=np.array(raw, dtype=object),
        force=fbase + delta,
        linked_force=delta,
        stationarity=r[1:],
        conjugate_link=r[0],
    )


def pair(frame):
    """Condense a curvature difference, retaining the shared weighted mean."""
    tied = [_tied_brick(data, frame["material"], s) for data, s in zip(frame["raw"], frame["s"], strict=True)]
    p2 = dict(bricks=tied, K=tied[0]["K"] + tied[1]["K"])
    h = frame["h"]
    w = [b["vol"] * x * x for b, x in zip(p2["bricks"], h)]
    # da0 = d*theta, ||d||_2 = 1, theta measured in metres
    d = np.array(
        [b * t * t / (8 * e["directions"][0, 2]) for b, t, e in zip([w[1], -w[0]], h, p2["bricks"], strict=True)],
        dtype=object,
    )
    d = d / norm(d)
    m = frame["material"]["dev"]
    H = zeros(11, 11)
    slope = zeros(36)
    reduced = ZERO
    motion = []
    for i, el in enumerate(p2["bricks"]):
        rhs = zeros(5)
        for q in el["points"]:
            rhs += q["w"] * (q["Z"].T @ m @ (q["M"][:, 0] * d[i]))
        t = np.array([d[i], *(-chol_solve(el["H"], rhs))], dtype=object)
        motion.append(t)
        for q in el["points"]:
            v = q["M"] @ t
            reduced += q["w"] * (v @ m @ v)
            slope += q["w"] * (v @ m @ q["R"])
            raw = zeros(6, 11)
            raw[:, i * 5 : (i + 1) * 5] = q["Z"]
            raw[:, 10] = q["M"][:, 0] * d[i]
            H += q["w"] * (raw.T @ m @ raw)
    if reduced <= 0:
        raise ValueError("Nonpositive curvature pivot")
    theta = -slope / reduced
    bricks = []
    for i, el in enumerate(p2["bricks"]):
        A = el["A"] + np.outer(motion[i], theta)
        # Exact effective T includes theta(u). Its extra conjugate contributions
        # sum to zero by stationarity. T is needed for the force from the common link.
        local = dict(el, A=A, T=A[0], points=[dict(q, R=q["B"] + q["M"] @ A) for q in el["points"]])
        bricks.append(local)
    K = p2["K"] + np.outer(slope, theta)
    trans = frame["T"]
    effective = np.array([e["directions"][0, 2] * e["A"][0] for e in bricks], dtype=object)
    constraint = sum(
        wi * (8 * s / (hi * hi) - frame["kappa"]) for wi, hi, s in zip(w, h, effective, strict=True)
    ) / sum(w)
    if norm(constraint) >= D("1e-50"):
        raise ValueError("Broken weighted curvature link")
    # K for each constituent is re-integrated with the effective basis. Individual
    # energy derivatives now include the coupling to the other brick.
    check = zeros(36, 36)
    for el in bricks:
        check += frame["material"]["bulk"] * el["vol"] * np.outer(el["div"], el["div"])
        Ke = frame["material"]["bulk"] * el["vol"] * np.outer(el["div"], el["div"])
        for q in el["points"]:
            term = q["w"] * (q["R"].T @ m @ q["R"])
            Ke += term
            check += term
        el["K"] = Ke
    if norm(K - check) / norm(K) >= D("1e-50"):
        raise ValueError("Inconsistent L1 virtual work")
    return dict(
        model="L1",
        bricks=bricks,
        K=K,
        K_world=trans.T @ K @ trans,
        H_pair=H,
        effective=effective,
        theta=theta,
        condensed_pivot=reduced,
        d=d,
        weights=w,
        residual_row=constraint,
        penalty=np.outer(slope, slope) / reduced,
        old=p2,
    )
