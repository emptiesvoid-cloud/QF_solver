"""Independent material-point checks, no assembly or element kernels."""
from decimal import Decimal as D, localcontext
import json

import numpy as np
import pytest

from solveur.materials.finite_strain_elastic import CompressibleNeoHookean

K, MU = 6e10, 3e10
LAW = CompressibleNeoHookean(K, MU)
IDENTITY = np.eye(3)
H = np.array([[.4, .1, -.2], [-.3, .7, .2], [.1, -.5, .2]])
STATES = [IDENTITY, np.diag([.8, 1., 1.]), np.diag([1.5, 1., 1.]), 1.2*IDENTITY, .6*IDENTITY, IDENTITY+.2*H, IDENTITY-.3*H]
SMALL = [f for d in (1e-9, 1e-12, 1e-8, 2.**-27, 2.**-45)
         for f in (np.diag([1+d, 1-d, 1.]), IDENTITY+np.diag([d, 0.], 1))]


def energy(a):
    jac = sum(a[0, i] * (a[1, (i+1)%3]*a[2, (i+2)%3] - a[1, (i+2)%3]*a[2, (i+1)%3])
              for i in range(3))
    invariant = sum(v*v for v in a.flat)
    return (D(MU)*((D(-2)*jac.ln()/3).exp()*invariant-3) + D(K)*jac.ln()**2)/2


def relative(x, y):
    return float(np.linalg.norm(x-y) / max(1., np.linalg.norm(y)))


def oracle(f):
    with localcontext() as ctx:
        ctx.prec = 110
        h = D("1e-22")
        a = np.vectorize(D.from_float, otypes=[object])(f)
        direction = np.vectorize(D.from_float, otypes=[object])(H)*h
        def grad(x):
            return np.array([(energy(x+h*b)-energy(x-h*b))/(2*h)
                             for b in np.eye(9, dtype=int).reshape(9, 3, 3)], dtype=object).reshape(3, 3)
        return float(energy(a)), grad(a).astype(float), ((grad(a+direction)-grad(a-direction))/(2*h)).astype(float)


def compare(f):
    r = LAW.evaluate(f)
    w, p, a = oracle(f)
    dp = np.einsum("ijkl,kl->ij", r.first_piola_tangent_dP_dF, H)
    return dict(F=f.tolist(), W=r.strain_energy_density, reference=w,
                error_W=abs(r.strain_energy_density-w)/(abs(w) or 1.),
                error_P=relative(r.first_piola_kirchhoff_stress, p), error_DP=relative(dp, a))


@pytest.mark.parametrize("f", SMALL+STATES)
def test_independent_energy_gradient_and_hessian(f):
    row = compare(f)
    print(json.dumps(row, allow_nan=False))
    assert row["error_W"] <= (3e-13 if np.linalg.norm(f-IDENTITY) < 1e-6 else 2e-12)
    assert max(row["error_P"], row["error_DP"]) <= 2e-11


def test_limits_and_transport():
    r = LAW.evaluate(IDENTITY)
    assert r.strain_energy_density == 0 and not r.first_piola_kirchhoff_stress.any()
    la = K-2*MU/3
    assert relative(np.einsum("ijkl,kl->ij", r.first_piola_tangent_dP_dF, H),
                    MU*(H+H.T)+la*np.trace(H)*IDENTITY) < 2e-11
    for g in [2.**-45, 1e-8, -.2, 1.25]:
        r = LAW.evaluate(IDENTITY+np.diag([g, 0.], 1))
        assert abs(r.strain_energy_density/(.5*MU*g*g)-1) < 3e-13
        assert abs(r.first_piola_kirchhoff_stress[0, 1]/(MU*g)-1) < 2e-11
        assert abs(r.first_piola_tangent_dP_dF[0, 1, 0, 1]/MU-1) < 2e-11
    for lam in (.6, 1.2, 1.+1e-9):
        r = LAW.evaluate(lam*IDENTITY)
        assert abs(r.strain_energy_density/(4.5*K*np.log(lam)**2)-1) < 3e-13
        assert relative(r.cauchy_stress, 3*K*np.log(lam)*IDENTITY/lam**3) < 2e-11
    for lam in (.8, 1.5):
        r = LAW.evaluate(np.diag([lam, 1., 1.]))
        expected = MU*lam**(-2/3)*(lam-(lam*lam+2)/(3*lam))+K*np.log(lam)/lam
        assert abs(r.first_piola_kirchhoff_stress[0, 0]/expected-1) < 2e-11

@pytest.mark.parametrize("f", STATES)
def test_objectivity_material_tangent_and_steps(f):
    r = LAW.evaluate(f)
    c = r.material_tangent_dS_dE
    a = r.first_piola_tangent_dP_dF
    p = r.first_piola_kirchhoff_stress
    s = r.second_piola_kirchhoff_stress
    assert relative(p, f@s) < 2e-11
    assert relative(r.cauchy_stress, p@f.T/np.linalg.det(f)) < 2e-11
    assert relative(a, a.transpose(2, 3, 0, 1)) < 2e-11
    for b in (c.swapaxes(0, 1), c.swapaxes(2, 3), c.transpose(2, 3, 0, 1)):
        assert relative(c, b) < 2e-11
    rot = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
    for q in (rot, np.array([[.6, 0., .8], [0., 1., 0.], [-.8, 0., .6]])):
        rq = LAW.evaluate(q@f)
        assert abs(rq.strain_energy_density-r.strain_energy_density) <= 2e-11*max(1., r.strain_energy_density)
        assert np.linalg.norm(rq.first_piola_kirchhoff_stress-q@p) <= 2e-11*max(MU, np.linalg.norm(p))
        assert relative(rq.first_piola_tangent_dP_dF, np.einsum("ia,kb,ajbl->ijkl", q, q, a)) < 2e-11
    de = .5*(f.T@H+H.T@f)
    dp = np.einsum("ijkl,kl->ij", a, H)
    ds = np.einsum("ijkl,kl->ij", c, de)
    assert relative(dp, H@s+f@ds) < 2e-11
    for step in (1e-4, 3e-5, 1e-5):
        u, v = LAW.evaluate(f+step*H), LAW.evaluate(f-step*H)
        assert relative((u.first_piola_kirchhoff_stress-v.first_piola_kirchhoff_stress)/(2*step), dp) < 2e-7
        assert relative((u.second_piola_kirchhoff_stress-v.second_piola_kirchhoff_stress)/(2*step), ds) < 2e-7
        assert abs((u.strain_energy_density-v.strain_energy_density)/(2*step)-np.sum(p*H)) < 2e-7*MU


def test_domain():
    for k in (0., -1., np.nan, np.inf, True, 2j, [2.]):
        for pair in ((k, MU), (K, k)):
            with pytest.raises(ValueError):
                CompressibleNeoHookean(*pair)
    for f in (np.eye(2), np.zeros((3, 3)), np.diag([1., 1., -1.]), IDENTITY*1e150,
              np.diag([1., 1., np.nan]), np.diag([np.inf, 1., 1.]), IDENTITY*1e-150,
              IDENTITY.astype(complex), IDENTITY.astype(bool), np.diag([1., 1., 1e-300])):
        with np.errstate(all="ignore"), pytest.raises(ValueError):
            LAW.evaluate(f)
    for t in (1e-6, .001, 1., 1e3):
        r = LAW.evaluate(np.diag([1., 1., t]))
        assert np.isfinite(r.first_piola_tangent_dP_dF).all()
        assert r.jacobian_determinant == t

@pytest.mark.parametrize("f", STATES)
def test_all_tangent_columns(f):
    r = LAW.evaluate(f)
    inv = np.linalg.inv(f).T
    trace = float(np.sum(f*f))
    ell = np.log(np.linalg.det(f))
    factor = MU*np.exp(-2*ell/3)
    # Differentiate first Piola directly, without dS/dE or the dyadic evaluator.
    for h in np.eye(9).reshape(9, 3, 3):
        a = float(np.sum(inv*h))
        t = inv@h.T@inv
        expected = factor*(h - 2*np.sum(f*h)*inv/3 + trace*t/3
                           - 2*a*(f-trace*inv/3)/3) + K*(a*inv-ell*t)
        actual = np.einsum("ijkl,kl->ij", r.first_piola_tangent_dP_dF, h)
        assert relative(actual, expected) < 2e-11
    # Six independent symmetric increments of E via C = IDENTITY+2 E.
    for i, j in zip(*np.triu_indices(3), strict=True):
        e = np.zeros((3, 3))
        e[i, j] = e[j, i] = 1
        expected = np.einsum("ijkl,kl->ij", r.material_tangent_dS_dE, e)
        step = 1e-5
        plus, minus = [LAW.evaluate(np.linalg.cholesky(f.T@f+sign*2*step*e).T)
                       for sign in (1, -1)]
        measured = (plus.second_piola_kirchhoff_stress-minus.second_piola_kirchhoff_stress)/(2*step)
        assert relative(measured, expected) < 2e-7


@pytest.mark.parametrize("e", [-244, -238, -100, 0, 100, 250, 265, 275, 276, 277])
def test_extreme_dilation(e):
    with localcontext() as ctx:
        ctx.prec = 130
        lam = D(2)**e
        k, mu = D(K), D(MU)
        ell = 3*lam.ln()
        response = LAW.evaluate(float(lam)*IDENTITY)
        assert response.jacobian_determinant == float(lam**3)
        assert response.strain_energy_density == float(k*ell**2/2)
        assert response.first_piola_tangent_dP_dF[0, 1, 0, 1] == float(mu/lam**2)
        assert response.material_tangent_dS_dE[0, 1, 0, 1] == float((mu-k*ell)/lam**4)
        assert response.material_tangent_dS_dE[0, 0, 1, 1] == float((k-2*mu/3)/lam**4)
        for power, stress in enumerate((response.first_piola_kirchhoff_stress,
                                        response.second_piola_kirchhoff_stress,
                                        response.cauchy_stress), start=1):
            np.testing.assert_array_equal(stress, float(k*ell/lam**power)*IDENTITY)


@pytest.mark.parametrize("e", [-359, -245, 278, 300, 342])
def test_refuse_unrepresentable_response(e):
    with pytest.raises(ValueError):
        LAW.evaluate(2.**e*IDENTITY)


def test_scaling_and_structural_zeros():
    law = CompressibleNeoHookean(2., 3.)
    state = law.evaluate(IDENTITY)
    assert state.material_tangent_dS_dE[0, 0, 1, 1] == 0.
    assert not np.any(state.first_piola_kirchhoff_stress)
    tiny = np.nextafter(0., 1.)
    assert CompressibleNeoHookean(2*tiny, 3*tiny).evaluate(IDENTITY).first_piola_tangent_dP_dF[0, 1, 0, 1] == 3*tiny
    with pytest.raises(ValueError):
        CompressibleNeoHookean(1., 1.).evaluate(IDENTITY+np.diag([2.**-600, 0.], 1))
    with pytest.raises(ValueError):
        CompressibleNeoHookean(1e308, 1e308).evaluate(IDENTITY)
    for f in (IDENTITY+.2*H, np.diag([2., .5, 1.]), IDENTITY+np.diag([2.**-45, 0.], 1)):
        ordinary = LAW.evaluate(f)
        for e in (-800, 800):
            scaled = CompressibleNeoHookean(K*2.**e, MU*2.**e).evaluate(f)
            for key in ("first_piola_kirchhoff_stress", "second_piola_kirchhoff_stress",
                        "cauchy_stress", "first_piola_tangent_dP_dF", "material_tangent_dS_dE",
                        "strain_energy_density"):
                np.testing.assert_array_equal(getattr(scaled, key), np.ldexp(getattr(ordinary, key), e))


@pytest.mark.parametrize("e", [-180, 175, 245])
def test_scaled_distortion(e):
    # Compare against a unit-scale calculation with the exact logarithmic
    # volume shift. No large products of inverse C in the oracle.
    f = IDENTITY + .2*H
    ref = LAW.evaluate(f)
    actual = LAW.evaluate(np.ldexp(f, e))
    g = np.linalg.inv(f).T
    inv = g.T @ g
    shift = K*(3*e*np.log(2.))
    for value, order, target in (
        (actual.first_piola_kirchhoff_stress, 1, ref.first_piola_kirchhoff_stress+shift*g),
        (actual.second_piola_kirchhoff_stress, 2, ref.second_piola_kirchhoff_stress+shift*inv),
        (actual.cauchy_stress, 3, ref.cauchy_stress+shift*IDENTITY/np.linalg.det(f)),
    ):
        assert relative(np.ldexp(value, order*e), target) < 2e-11
    for h in np.eye(9).reshape(9, 3, 3):
        dp = np.einsum("ijkl,kl->ij", ref.first_piola_tangent_dP_dF, h) - shift*g@h.T@g
        ds = np.einsum("ijkl,kl->ij", ref.material_tangent_dS_dE, h) - shift*inv@(h+h.T)@inv
        for array, power, target in ((actual.first_piola_tangent_dP_dF, 2, dp),
                                     (actual.material_tangent_dS_dE, 4, ds)):
            assert relative(np.einsum("ijkl,kl->ij", np.ldexp(array, power*e), h), target) < 2e-11


@pytest.mark.parametrize("lam", [1025/1024, 9/8, 7/8, 2.**40])
def test_exact_zero_and_one_ulp(lam):
    # A finite dilation has nonzero log J, but that term vanishes in 1122.
    for bulk in (2e10, np.nextafter(2e10, 0.), np.nextafter(2e10, np.inf)):
        point = CompressibleNeoHookean(bulk, 3e10).evaluate(lam*IDENTITY)
        with localcontext() as ctx:
            ctx.prec = 120
            delta = D.from_float(float(bulk))-D(20000000000)
            for tensor, power in ((point.first_piola_tangent_dP_dF, 2),
                                  (point.material_tangent_dS_dE, 4)):
                assert tensor[0, 0, 1, 1] == float(delta/D.from_float(lam)**power)
