"""Local identities on the four rational geometries of M2-H2, audit/invariance.py."""

from fractions import Fraction as Q
import itertools

import numpy as np
import pytest

from solveur.experimental.shells.hct3 import basis, geometry, operators, q12, traces
from solveur.experimental.shells.hct3.dofs import addresses, local_map
from solveur.experimental.shells.model import Cell, PlateFrame
from types import SimpleNamespace

pytestmark = pytest.mark.numerical_unit

GEOMETRIES = (
    ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)),
    ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0)),
    ((-0.25, 0.125), (0.75, -0.125), (1.125, 0.875)),
    ((0.25, 0.0), (0.875, 0.25), (-0.125, 0.5)),
)
TRIANGLES = tuple(geometry.Triangle.from_points(x) for x in GEOMETRIES)


def analytic(tri, kind):
    """Values at nodes and exact Simpson means divided by the edge length."""
    X = q12.exact(tri.points)

    def data(x, y):
        u, v, z, w, p, q, g, h = [Q(0)] * 8
        if kind in ("plane", "mixed"):
            u, v, z = x / 2 - y / 4, 3 * x / 4 + y / 8, Q(1, 2)
        if kind in ("bend", "mixed"):
            w, p, q = x * x + x * y - y * y / 2, 2 * x + y, x - y
        if kind == "mixed":
            w += x**3 / 3 - x * x * y / 4
            p += x * x - x * y / 2
            q -= x * x / 4
            g, h = Q(1, 8) + x / 4 + y / 2, -Q(1, 4) - x / 8 + y / 8
        if kind == "shear":
            g, h = Q(1, 4), -Q(3, 8)
        return np.array([u, v, z, w, p, q, g, h], object)

    values = np.array([data(*x) for x in X])
    m = []
    for i, j in geometry.EDGES:
        d = X[j] - X[i]
        n = tri.signs[i] * np.array([-d[1], d[0]], object)
        m.append(n @ (values[i, 4:6] + values[j, 4:6] + 4 * data(*((X[i] + X[j]) / 2))[4:6]) / (6 * (d @ d)))
    return np.concatenate([values[:, :3].ravel(), values[:, 3:6].ravel(), m, values[:, 6:].ravel()])


def real(tri, kind):
    return np.array(analytic(tri, kind), float) * np.sqrt(np.asarray(basis.jets(tri).rad, float))


def closed(form):
    mat, d = q12.contract(form, 2, q12.moments(form, None, None, "closed"))
    return mat * Q(1, d)


def test_plate_geometry_and_templates():
    for tri in TRIANGLES:
        for i, k in geometry.EDGES:
            assert abs(tri.normal(i) @ (tri.points[k] - tri.points[i])) < 1e-14
    for v in (((0, 0), (1, 0), (1, 0)), ((0, 0), (1, 0), (2, 0)), ((0, 0), (1, 0), (1, np.nan)), GEOMETRIES[0][::-1]):
        with pytest.raises(ValueError):
            geometry.Triangle.from_points(v)
    with pytest.raises(ValueError):
        geometry.Triangle.from_points(GEOMETRIES[0], (1, 2, 1))
    X = np.array([[0.1, 0.2], [0.21, 0.19], [0.19, 0.31]])
    Y, offset, key = geometry._template(X, (0, 1, 2), 0, 10, True, 0, False)
    assert key == (0, 0, 11, -1, 9, 11, 0) and offset == (0.1, 0.2)
    assert np.array_equal(Y, np.array([[0, 0], [11, -1], [9, 11]]) / 100)
    with pytest.raises(ValueError):
        geometry._template(X + np.eye(3, 2) * 0.001, (0, 1, 2), 0, 10, True, 0, False)


def test_external_dofs_and_shared_edge():
    req = SimpleNamespace(nodes=range(4), elements=(Cell((0, 1, 2), None), Cell((0, 2, 3), None)))
    keys = addresses(req)
    ix = {k: i for i, k in enumerate(keys)}
    a, b = [local_map(c.nodes, ix) for c in req.elements]
    # The I1 double used 34. In the sorted V2 bijection 02 is the second edge.
    assert len(keys) == len(ix) == 37 and len(a) == len(b) == 27 and a[20] == b[18] == 33
    assert keys[33].edge == (0, 2) and len(set(a)) == len(set(b)) == 27
    assert tuple(k.edge for k in keys[32:]) == ((0, 1), (0, 2), (0, 3), (1, 2), (2, 3))
    assert TRIANGLES[0].dual[20] == -TRIANGLES[0].dual[18]


def test_reference_cubics_and_jets():
    assert basis.reference().shape == (3, 10, 12)
    for tri in TRIANGLES:
        form = basis.jets(tri)
        for k in range(3):
            w, p, B = form.sample(k, np.eye(3))
            assert np.max(abs(w[0] - np.eye(12)[3 * k])) <= 1e-10
            assert np.max(abs(p[0] - np.eye(12)[3 * k + 1 : 3 * k + 3])) <= 1e-10
            assert np.array_equal(B, basis.divide_roots(form.strain[k], form.rad))
            assert np.array_equal(form.strain[k], q12.polar(tri).B[k])


def test_normal_mean_and_c1_traces():
    L = np.array([[1 - u, u, 0] for u in (0, 0.5, 1.0)])
    for tri in TRIANGLES:
        form = basis.jets(tri)
        for k in range(3):
            _, p, _ = form.sample(k, L)
            derivatives = tri.signs[k] * tri.normal(k) @ p
            assert np.max(abs(np.array([1, 4, 1]) @ derivatives / 6 - np.eye(12)[9 + k])) < 1e-10
            assert abs(derivatives[1, 9 + k] - 1) > 0.25
            ray = np.array([[1 - u, 0, u] for u in (0, 0.25, 0.5, 0.75, 1.0)])
            a = form.sample(k, ray)
            b = form.sample((k + 2) % 3, ray[:, [1, 0, 2]])
            for i in (0, 1):
                assert np.max(abs(a[i] - b[i])) <= 1e-8


def test_six_rigid_modes():
    for tri in TRIANGLES:
        form = basis.jets(tri)
        rigid = operators.rigid(tri)
        exact = q12.exact(rigid)
        for i, j in geometry.EDGES:
            d = q12.exact(tri.points[j]) - q12.exact(tri.points[i])
            exact[18 + i, 3:5] = tri.signs[i] * d / (d @ d)
        assert not np.any(form.strain @ exact)
        assert np.max(abs(basis.divide_roots(form.strain, form.rad) @ rigid)) <= 1e-10
        assert np.linalg.matrix_rank(rigid) == 6


def test_constant_translations_and_lost_bits():
    observed = False
    for tri in TRIANGLES:
        u = real(tri, "plane") + real(tri, "bend") + real(tri, "shear")
        form = q12.polar(tri)
        A, d = q12.contract(form, 2, q12.moments(form, None, None, "closed"))
        matrix = q12.encode(A, d, form.rad)
        old = np.array(q12.action(matrix, u), object)
        for mode in operators.rigid(tri).T[:3]:
            for amplitude in (2**-20, 1e-6, 1.0, 2**20, 2**50):
                v = u + amplitude * mode
                lost = q12.exact(v) - q12.exact(u) - Q(amplitude) * q12.exact(mode)
                diff = np.array(q12.action(matrix, v), object) - old
                err = diff - matrix @ np.array([int(loss * (1 << 384)) for loss in lost], object)
                assert max(abs(err)) <= 27 * q12.grid(amplitude, 384)
                if amplitude == 2**50:
                    observed |= max(abs(lost)) > 0
                assert not np.any(lost[18:])
                value = traces.fields(tri, 0.002, False, mode, 1, [[0.25, 0.25, 0.5]])
                assert np.max(abs(np.r_[value["U"][0], value["w"][0]] - mode[[0, 1, 9]])) <= 1e-10

    assert observed


def test_kirchhoff_compatible_field():
    for tri in TRIANGLES:
        B = basis.jets(tri).strain
        a = B @ analytic(tri, "bend")
        assert np.all(a[:, :, :3] == [-2, 1, -2]) and not np.any(a[:, :, 3:])
        f = traces.fields(tri, 0.002, False, real(tri, "bend"), 1, [[0.25, 0.5, 0.25]])
        assert np.max(abs(f["chi"] - [-2, 1, -2])) <= 1e-10
        assert not f["Q"].any() and np.array_equal(f["v"], -f["p"])


def test_independent_physical_shear():
    for tri in TRIANGLES:
        for k in range(3):
            f = traces.fields(tri, 0.002, False, real(tri, "shear"), k, np.eye(3))
            assert np.all(f["g"] == [0.25, -0.375]) and np.array_equal(f["g"], f["v"])
            assert not f["chi"].any() and np.all(f["Q"] != 0)
            x, y = tri.vertices(k).T
            mix = traces.fields(tri, 0.002, False, real(tri, "mixed"), k, np.eye(3))
            target = np.column_stack([-1.75 - 2 * x + y / 2, np.full(3, 1.125), x - 2 + 0.375])
            assert np.max(abs(mix["chi"] - target)) <= 1e-10


def test_block_ranks_symmetry_and_drill():
    for tri in TRIANGLES:
        for p0, t in ((True, 0.02), (False, 0.002), (False, 0.2)):
            result = operators.construct(tri, t, p0)
            assert [v["rank"] for v in result.checks] == [6, 15]
            assert max(v["symmetry"] for v in result.checks) <= 1e-12
            assert max(v["rigid"] for v in result.checks) <= 1e-10
            assert result.gaps["p/g"]["norm"] == 0
            assert result.gaps["m/g"]["norm"] > 0
            assert result.gaps["w/g"]["norm"] > 0
            assert result.data[0]["drilling"].any()
            assert result.data[1]["points"].shape == (3, 64, 2)
            assert result.data[0]["points"].shape == (9, 2)
            print("BLOCKS", tri.xy, t, result.checks, result.gaps)


def test_polarization_and_energy():
    for tri in TRIANGLES:
        K = closed(q12.polar(tri))
        mixed = analytic(tri, "mixed")
        for kind in ("plane", "bend", "shear", "mixed"):
            v = analytic(tri, kind)
            assert v @ K @ mixed == mixed @ K @ v
            assert (v + mixed) @ K @ (v + mixed) - (v - mixed) @ K @ (v - mixed) == 4 * (v @ K @ mixed)
            assert v @ K @ v > 0
        a, b = operators.construct(tri, 0.002, False).raw
        u = real(tri, "mixed")
        work = u[:9] @ a @ u[:9] + u[9:] @ b @ u[9:]
        energy = sum(
            w @ traces.fields(tri, 0.002, False, u, k, L)["energy_density"]
            for k, (_, w, L, _) in enumerate(operators.samples(tri))
        )
        assert abs(work - 2 * energy) <= 1e-8 * abs(work)
        assert abs(work - float(mixed @ K @ mixed)) <= 1e-8 * abs(work)


def test_signed_permutations_and_duals():
    for tri in TRIANGLES:
        X = q12.exact(tri.points)
        original = closed(q12.polar(tri))
        for perm in itertools.permutations(range(3)):
            order = [s + b * i + j for s, b in ((0, 3), (9, 3)) for i in perm for j in range(b)]
            order += [
                18 + next(k for k, e in enumerate(geometry.EDGES) if set(e) == {perm[i], perm[j]})
                for i, j in geometry.EDGES
            ]
            order += [21 + 2 * i + j for i in perm for j in (0, 1)]
            for sg in (-1, 1):
                signs = tuple(sg * (1 if perm[i] < perm[j] else -1) for i, j in geometry.EDGES)
                form = q12.physical_net(X[list(perm)], signs)
                dual = np.array([1] * 18 + [sg] * 3 + [1] * 6, object)
                assert np.array_equal(closed(form), original[np.ix_(order, order)] * np.outer(dual, dual))
                f = np.arange(27, dtype=object)
                u = analytic(tri, "mixed")
                assert f @ u == (dual * f[order]) @ (dual * u[order])


def test_frame_and_origin_invariance():
    R = np.array([[Q(3, 5), Q(-4, 5)], [Q(4, 5), Q(3, 5)]], object)
    T = np.eye(27, dtype=object)
    for i in [0, 3, 6, 10, 13, 16, 21, 23, 25]:
        T[i : i + 2, i : i + 2] = R
    for tri in TRIANGLES:
        X = q12.exact(tri.points)
        form = q12.polar(tri)
        other = q12.physical_net(X @ R.T, tri.signs)
        assert np.array_equal(closed(form), T.T @ closed(other) @ T)
        for shift in (-1, 2**20):
            moved = q12.physical_net(X + [shift, -shift], tri.signs)
            assert np.array_equal(moved.B, form.B)
        with pytest.raises(ValueError):
            geometry.Triangle.from_points(tri.points + float(2**55))
    frame = PlateFrame((4, 8, -3), ((0.6, 0.8, 0), (0, 0, 1), (0.8, -0.6, 0)))
    local = [[0, 0], [2.7, 0], [0, 1]]
    world = geometry.forward(frame, local)
    geometry.check_return(frame, local, world)
    world[1, 0] = np.nextafter(world[1, 0], np.inf)
    with pytest.raises(ValueError):
        geometry.check_return(frame, local, world)
