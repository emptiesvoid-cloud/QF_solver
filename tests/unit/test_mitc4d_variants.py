"""Local transfer witnesses. Every displacement is prescribed, including archive slices."""

import numpy as np
from numpy.linalg import norm
import pytest
from scipy.spatial.transform import Rotation

from solveur.experimental.shells.mitc4d.geometry import (
    CORNERS,
    GAUSS,
    SITES,
    TIES,
    DomainError,
    transport,
    pull_stiffness,
    pull_effort,
)
from solveur.experimental.shells.mitc4d.loads import wrench
from solveur.experimental.shells.mitc4d.operators import BLOCKS, Element, material


# E/raw/local/RECOVERY.json [8:10], warped_2, parent 0.
EX = [
    [-0.43, -0.28, 0.08548399999999999],
    [-0.010000000000000009, -0.2515, 0.0017856500000000015],
    [0.05467607449411549, 0.0395423352235198, 0.0015350339631102431],
    [-0.36, 0.034999999999999976, -0.008945999999999994],
]
ED = [
    [0.18678984802460658, 0.28685583803778864, 0.9395867606871557],
    [0.17578021199154714, 0.006989272842606254, 0.98440462571919],
    [-0.02804289439600043, -0.03877553954158834, 0.9988543705701816],
    [-0.024069008691784036, 0.24756694654406458, 0.9685717783414107],
]
EQ = [
    [
        -0.0005190574554646242,
        -0.0020250120235987545,
        -0.001585531742553144,
        0.0024251904906422497,
        0.00152510757192623,
        0.004800181960845151,
    ],
    [
        0.00086069685766232,
        -0.00015875208902717665,
        -0.0009222186348825819,
        0.001678408981012136,
        0.004692808295356341,
        0.0018433534887964192,
    ],
    [
        -0.001261190643285186,
        -0.002315786367195494,
        0.0020085525430400095,
        0.0012840472929659856,
        0.0015785144769796518,
        0.004551242555071746,
    ],
    [
        0.0013306569318101184,
        0.0014522155650678354,
        0.0007430586132139633,
        0.0002507489004442456,
        0.0024806832970987775,
        -0.0018640824946861581,
    ],
]
E_ENERGY = [
    [1353.9116456103727, 0.008834313349835416, 0.0008375172367043823, 869.8610212073863, 0.06084086237144623],
    [1353.9116456103727, 0.008834313349835416, 0.0008375172367043823, 869.8610212073863, 0.05886455103820769],
]

# G/supplement/states/N07 and N08. One signed local slice only, parent 21.
GX = [
    [2.5, -14.694631307311829, 20.225424859373685],
    [5.0, -14.694631307311829, 20.225424859373685],
    [5.0, -13.247981605830123, 21.20120240391065],
    [2.5, -13.247981605830123, 21.20120240391065],
]
GD = [
    [0.0, -0.5877852522924731, 0.8090169943749475],
    [0.0, -0.5877852522924731, 0.8090169943749475],
    [0.0, -0.5299192642332049, 0.848048096156426],
    [0.0, -0.5299192642332049, 0.848048096156426],
]
GQ = [
    [
        0.006859242357750516,
        0.021468053430961708,
        -0.043537576051744416,
        0.0053605653419463144,
        0.017126745157906458,
        0.00850956836606911,
        0.007058486731466288,
        0.041764883267362926,
        -0.0849269374380933,
        0.010427166225044741,
        0.015927510569264836,
        0.007847377196835183,
        0.011091550988740229,
        0.03154968460054628,
        -0.06981329718606427,
        0.010482105720569273,
        0.01309897490149395,
        0.0059730469347617195,
        0.01108796641295828,
        0.016201415661045073,
        -0.03575766124411721,
        0.005384964966577595,
        0.014043130281849548,
        0.006454784418584102,
    ],
    [
        0.006859241269799623,
        0.02146804933275218,
        -0.04353756851408464,
        0.00536056377848349,
        0.017126835241666742,
        0.008509438634555836,
        0.007058485657706266,
        0.041764875637622184,
        -0.08492692335536846,
        0.010427163654012974,
        0.015927445258566455,
        0.007847462538073923,
        0.01109154946788016,
        0.03154967936288853,
        -0.06981328666503638,
        0.010482103376167553,
        0.013099012067519313,
        0.005972983470492403,
        0.011087964865700404,
        0.016201412962947446,
        -0.03575765582410647,
        0.005384963628936816,
        0.014043133218705199,
        0.006454775170462715,
    ],
]
G_ENERGY = [
    [3.672649747858166, 0.2887514290555459, 10.158748550860665, 0.007564289827544639, 1.0656692432796328e-05],
    [3.6726485503273736, 0.2887511957115285, 10.158744290740525, 0.007564237189064328, 1.2198391705409444e-05],
]


def _relative(actual, expected, limit=1e-10):
    den = norm(expected)
    error = norm(actual - expected)
    assert error <= limit * den
    return float(error / den) if den else 0.0


def test_archived_local_fields_and_single_projection(tmp_path):
    for tag, x, d, states, section, expected in (
        ("E", EX, ED, [EQ, EQ], (0.0076, 61e9, 0.27), E_ENERGY),
        ("G", GX, GD, GQ, (0.25, 432e6, 0.0), G_ENERGY),
    ):
        cell = Element(x, d)
        law = material(*section)
        assert law[8, 8] == 1e-4 * section[1] * section[0]
        np.testing.assert_array_equal(cell.rows("N")[:, :, :8], cell.rows("D")[:, :, :8])
        np.testing.assert_array_equal(cell.stiffness("N", law)[:4], cell.stiffness("D", law)[:4])
        _relative(cell.drill("N") - cell.drill("D"), np.einsum("gij,gj->gi", cell.relative, cell.n - cell.d))
        for choice, q, target in zip(("N", "D"), states, expected):
            z: np.ndarray = np.ravel(q)
            values = cell.recover(z, choice, *section)
            k = cell.stiffness(choice, law)
            np.testing.assert_allclose(values["energy"], target, rtol=1e-10, atol=0.0)
            same = cell.recover(z, "D" if choice == "N" else "N", *section)
            for key in ("raw", "N", "M", "Q", "plus", "minus", "v", "vs"):
                np.testing.assert_array_equal(values[key], same[key])
            for key, count in (("S", 8), ("density", 4), ("energy", 4)):
                np.testing.assert_array_equal(values[key][..., :count], same[key][..., :count])
            np.testing.assert_array_equal(values["forces"][:4], same["forces"][:4])
            assert not np.array_equal(values["alpha"], same["alpha"])
            for i, (name, _) in enumerate(BLOCKS):
                err = _relative(k[i] @ z, values["forces"][i])
                print("action", tag, choice, name, err)
            np.savez(
                tmp_path / f"parent-{tag}-{choice}.npz",
                **values,
                **{key: getattr(cell, key) for key in ("X", "axes", "W", "n", "d", "ds", "sites", "nodes")},
                directors=d,
                q=z,
                K=k,
                rows=cell.rows(choice),
                law=law,
            )
    for option in ("C/n", "D/d", "", None, "ND", ["D"], True):
        with pytest.raises(DomainError):
            cell.rows(option)


def _independent(x, d, q, site, choice):
    # Differentiate the normalized fibre directly for ONE displacement direction.
    def chart(pt):
        xi, eta = pt
        a, b = CORNERS.T
        h = (1 + xi * a) * (1 + eta * b) / 4
        grad = np.array([a * (1 + eta * b), b * (1 + xi * a)]) / 4
        u, w = q[:, :3], np.cross(q[:, 3:], d)
        t, du = grad @ x, grad @ u
        rho = norm(h @ d)
        fibre = h @ d / rho
        dr = (grad @ d) @ fibre
        ds = (grad @ d - np.outer(dr, fibre)) / rho
        dt = fibre @ (h @ w)
        v = (h @ w - fibre * dt) / rho
        dv = (grad @ w - ds * dt - np.outer(ds @ (h @ w) + (grad @ w) @ fibre, fibre) - np.outer(dr, v)) / rho
        return h, t, du, ds, dv, fibre, du @ fibre + t @ v

    h, t, du, ds, dv, fibre, _ = chart(site)
    xi, eta = site
    edge = [chart(pt)[-1] for pt in TIES]
    cov = np.array([(1 - eta) * edge[0][0] + (1 + eta) * edge[1][0], (1 - xi) * edge[2][1] + (1 + xi) * edge[3][1]]) / 2
    normal = np.cross(*t)
    area = norm(normal)
    n = normal / area
    e = t[0] / norm(t[0])
    f = np.cross(n, e)
    jac = t @ np.stack((e, f)).T
    # Lower triangular Jacobian. Use explicit dual coordinates.
    g = np.array([[1 / jac[0, 0], 0.0], [-jac[1, 0] / (jac[0, 0] * jac[1, 1]), 1 / jac[1, 1]]])

    def strain(a):
        tensor = g @ (a + a.T) @ g.T / 2
        return tensor[0, 0], tensor[1, 1], 2 * tensor[0, 1]

    u, v = g @ du
    spin = (v @ n) * e - (u @ n) * f + 0.5 * (u @ f - v @ e) * n
    alpha = (h @ q[:, 3:] - spin) @ (n if choice == "N" else fibre)
    return np.r_[strain(t @ du.T), strain(t @ dv.T + ds @ du.T), g @ cov, alpha], area


def test_independent_operator_columns_and_weak_blocks():
    x, d = np.array(EX), np.array(ED)
    el = Element(x, d)
    t, E, nu = 0.0076, 61e9, 0.27
    c = E / (1 - nu**2)
    shear = E / (2 * (1 + nu))
    membrane = np.array([[c, nu * c, 0], [nu * c, c, 0], [0, 0, shear]]) * t
    laws = [
        membrane,
        membrane[:2, :2] * t * t / 12,
        [[shear * t**3 / 12]],
        np.eye(2) * t * shear * 5 / 6,
        [[E * t / 10000]],
    ]
    for opt in ("N", "D"):
        direct = []
        weights = []
        for pt in GAUSS:
            samples = [_independent(x, d, basis.reshape(4, 6), pt, opt) for basis in np.eye(24)]
            direct.append(np.stack([v for v, _ in samples]))
            weights.append(samples[0][1])
        _relative(el.W, np.array(weights), 1e-12)
        for i, (name, ids) in enumerate(BLOCKS):
            op = np.array(direct)[:, :, ids]
            err = _relative(el.rows(opt)[:, :, ids], op)
            k = sum(w * np.einsum("ij,jk,lk->il", b, laws[i], b) for w, b in zip(weights, op))
            err_k = _relative(el.stiffness(opt, material(t, E, nu))[i], k)
            print("operator", opt, name, err, err_k)


def test_plane_identity_tying_thickness_and_faces():
    x, y = CORNERS.T
    nodes = np.c_[x, y, np.zeros(4)]
    d = np.tile([0.0, 0.0, 1.0], (4, 1))
    el = Element(nodes, d)
    law = material(0.04, 61e9, 0.27)
    np.testing.assert_array_equal(el.rows("N"), el.rows("D"))
    np.testing.assert_array_equal(el.stiffness("N", law), el.stiffness("D", law))
    for opt in ("N", "D"):
        k = el.stiffness(opt, law)
        doubled = el.stiffness(opt, material(0.08, 61e9, 0.27))
        for i, mult in enumerate((2, 8, 8, 2, 2)):
            _relative(doubled[i], mult * k[i])
        b = Element(nodes, d, SITES)
        a = 0.0023
        for index in (3, 5, 7):
            q = np.zeros((4, 6))
            if index == 3:
                q[:, 2] = -0.5 * a * x**2
                q[:, 4] = a * x
            if index == 5:
                q[:, 2] = -a * x * y
                q[:, 4] = a * y
                q[:, 3] = -a * x
            if index == 7:
                q[:, 2] = a * y
            target = np.zeros((9, 9))
            target[:, index] = a * (2 if index == 5 else 1)
            np.testing.assert_allclose(b.fields(q, opt)["S"], target, atol=2e-13, rtol=0)
        tied = Element(nodes, d, TIES)
        for j in range(4):
            _relative(tied.B[j, :, 6 + j // 2], tied.raw[j, :, j // 2])
        q = np.cos(0.71 * np.arange(24)).reshape(4, 6) * 0.001
        flip = np.array([0, 3, 2, 1])
        front = b.stresses(q, opt, 0.04, 61e9, 0.27)
        back = Element(nodes[flip], -d[flip], SITES).stresses(q[flip], opt, 0.04, 61e9, 0.27)
        new = np.r_[0, 1 + flip, 5 + flip]
        for left, right, sign in (("plus", "minus", 1), ("minus", "plus", 1), ("M", "M", -1), ("N", "N", 1)):
            _relative(front[left], sign * back[right][new][:, [1, 0, 2]])
        _relative(front["Q"], -back["Q"][new][:, ::-1])


def _ter():
    # TER C1/C2, half-angle 2 degrees, distortion 0.35.
    x = 1.25 * (CORNERS[:, 0] + 0.35 * np.array([0.4, -0.23, -0.76, 0.11]))
    s = 25 * np.deg2rad(2.0) * (CORNERS[:, 1] + 0.35 * np.array([-0.31, 0.7, 0.13, -0.51]))
    d = np.c_[np.zeros(4), np.sin(s / 25), np.cos(s / 25)]
    return x[:, None] * [1.0, 0.0, 0.0] + 25 * (d - [0.0, 0.0, 1.0]), d


def test_six_rigid_modes_objectivity_virtual_work_and_orders():
    nodes, d = _ter()
    el = Element(nodes, d)
    size = el.size
    scale = np.tile([1.0, 1.0, 1.0, 1 / size, 1 / size, 1 / size], 4)
    section = (size * 0.01, 432e6, 0.23)
    law = material(*section)
    rot = Rotation.from_rotvec([0.57, -1.15, 0.88]).as_matrix()
    moved = Element(transport(nodes, rot) + size * np.array([3.0, -8.0, 1.75]), transport(d, rot))
    q = np.sin(0.73 * np.arange(24) + 0.17) * size * 0.001
    v = np.cos(0.41 * np.arange(24) - 0.27) * size * 0.001
    for option in ("N", "D"):
        k = el.stiffness(option, law).sum(0) * np.outer(scale, scale)
        a = el.scaled_root(option, law)
        _relative(k, k.T)
        _relative(a.T @ a, k)
        sol = el.recover(q * scale, option, *section)
        force = sol["forces"].sum(0) * scale
        _relative(force, k @ q)
        rigid = []
        for h in np.eye(6):
            mode = np.tile(h, (4, 1))
            mode[:, :3] += np.cross(h[3:], (nodes - nodes.mean(0)) / size)
            r = mode.ravel()
            values = el.fields(r * scale, option)
            np.testing.assert_allclose(values["S"], 0, atol=2e-13, rtol=0.0)
            np.testing.assert_allclose(values["v"], np.cross(h[3:] / size, el.d), atol=2e-13, rtol=0.0)
            np.testing.assert_allclose(values["vs"], np.cross(h[3:] / size, el.ds), atol=2e-13, rtol=0.0)
            np.testing.assert_allclose(values["spin"], np.tile(h[3:] / size, (4, 1)), atol=2e-13, rtol=0.0)
            gap = norm(k @ r) / (norm(k, 2) * norm(r))
            assert gap <= 1e-10
            rigid.append(r)
        inc = np.array([0.1, -0.4, 0.7, -0.2, 0.19, 0.33]) @ rigid * size * 0.001
        _relative(el.fields((q + inc) * scale, option)["S"], sol["S"])
        for o in (np.zeros(3), [0.4, -1.7, 0.3]):
            balance = wrench(nodes / size, force, o)
            assert norm(balance) <= 1e-10 * norm(force)
        _relative(2 * sol["energy"].sum(), q @ force)
        work = v @ force
        den = norm(a @ q) * norm(a @ v)
        assert abs(work - (a @ v) @ (a @ q)) <= 1e-10 * den

        def energy(z):
            return 0.5 * norm(a @ z) ** 2

        fd = [abs((energy(q + h * v) - energy(q - h * v)) / (2 * h) - work) / den for h in (1e-2, 1e-3, 1e-4, 1e-5)]
        assert max(fd) <= 1e-7
        other = moved.recover(transport(q * scale, rot), option, *section)
        for key in ("S", "N", "M", "Q", "plus", "minus", "energy"):
            _relative(other[key], sol[key])
        _relative(pull_effort(other["forces"], rot), sol["forces"])
        _relative(pull_stiffness(moved.stiffness(option, law), rot), el.stiffness(option, law))
        gaps = []
        for sign, start in ((1, np.arange(4)), (-1, np.array([0, 3, 2, 1]))):
            for i in range(4):
                order = np.roll(start, -i)
                p = np.argsort((6 * order[:, None] + np.arange(6)).ravel())
                perm = Element(nodes[order], sign * d[order])
                k2 = perm.stiffness(option, law).sum(0)[np.ix_(p, p)] * np.outer(scale, scale)
                gaps.append(_relative(k2, k))
        print("TER", option, "orders", gaps, "fd", list(map(float, fd)), "work", float(work))


def test_root_gram_and_remote_origin_witnesses():
    nodes, d = _ter()
    el = Element(nodes, d)
    size = el.size
    far = Element(nodes + size * np.array([1.0e6, -2.0e6, 1.0e6]), d)
    scale = np.tile([1.0, 1.0, 1.0, 1 / size, 1 / size, 1 / size], 4)
    for option, ratio in (("N", 0.0011472094767878214), ("D", 0.001148494121560442)):
        law = material(0.01 * size, 432e6, 0.23)
        info = el.spectrum(option, law)
        info.require_separation()
        np.testing.assert_allclose(info.weak_ratio, ratio, rtol=1e-10, atol=0.0)
        a = el.scaled_root(option, law)
        b = np.sqrt(far.W)[:, None, None] * ((far.rows(option) * scale[None, :, None]) @ np.linalg.cholesky(law))
        a1 = b.transpose(0, 2, 1).reshape(36, 24)
        delta = norm(a1.T @ a1 - a.T @ a, 2) / norm(a.T @ a, 2)
        assert delta > 1e-10
        print("remote", option, float(delta), "ordinary", info)
        for ordinary in (0.1, 0.0001):
            el.spectrum(option, material(ordinary * size, 432e6, 0.23)).require_separation()
        for thin in (1e-6, 1e-7):
            weak = el.spectrum(option, material(thin * size, 432e6, 0.23))
            assert (weak.physical_null, weak.stabilized_null, weak.gram_null) == (10, 6, 10)
            with pytest.raises(DomainError, match="GRAM_SEPARATION"):
                weak.require_separation()
            print("thin", option, thin, weak)
