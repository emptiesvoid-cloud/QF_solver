"""Direct tying and absolute internal variables. No numpy arithmetic until comparison."""

from decimal import Decimal as F
from decimal import getcontext

getcontext().prec = 60
one = F(1)


def exact(x):
    return F.from_float(float(x))


def lin(a, x, y):
    return [a * xi + yi for xi, yi in zip(x, y)]


def minus(x, y):
    return lin(-1, y, x)


def dot(x, y):
    return sum(i * j for i, j in zip(x, y))


def inv(A, f):
    (a, b), (c, d) = A
    return [(d * f[0] - b * f[1]) / (a * d - b * c), (a * f[1] - c * f[0]) / (a * d - b * c)]


def interpol(N, y):
    return [dot(N, v) for v in zip(*y)]


def sample(nx, ny):
    return [(0, 0), (0, 1), (0, ny // 2), (nx // 4, ny // 4), (nx // 2 - 1, ny // 2), (nx // 2, ny // 2)]


def check():
    assert 1.0 + 2.0**-100 == 1.0 and (one + one / 2**100) - one > 0
    assert (one + F("1e-55")) - one == F("1e-55")
    return dict(
        decimal_digits=getcontext().prec,
        binary64_plus_2m100_minus_one=1.0 + 2.0**-100 - 1.0,
        decimal_plus_2m100_minus_one=str((one + one / 2**100) - one),
        decimal_increment_test="1e-55",
    )


def calc(x, u, t):
    E = F(70000000000)
    nu = exact(0.30)
    t = exact(t)
    S = E * 5 * t / (12 * (1 + nu))
    D = E * t**3 / (12 * (1 - nu**2))
    x = [[exact(i) for i in p] for p in x]
    w = [exact(p[2]) for p in u]
    v = [[exact(p[4]), -exact(p[3])] for p in u]
    zero = [F(0), F(0)]
    if len(x) == 4:

        def compatible(r, s):
            N = [(1 - r) * (1 - s), r * (1 - s), r * s, (1 - r) * s]
            d = [[s - 1, 1 - s, s, -s], [r - 1, -r, r, 1 - r]]
            J = [interpol(y, x) for y in d]
            return J, [dot(y, w) + dot(row, interpol(N, v)) for y, row in zip(d, J)]

        bottom, m, n, p = [
            compatible(r, s)[1][j]
            for r, s, j in [(one / 2, 0, 0), (one / 2, 1, 0), (0, one / 2, 1), (1, one / 2, 1)]
        ]

        def Q(r, s):
            return [
                S * g for g in inv(compatible(r, s)[0], [(1 - s) * bottom + s * m, (1 - r) * n + r * p])
            ]

        return Q, None
    J = [minus(y, x[0]) for y in x[1:]]
    c = one / 3
    d = exact(0.0001)

    def tie(r, s, internal):
        b = 27 * r * s * (1 - r - s)
        V = interpol([1 - r - s - b / 3, r - b / 3, s - b / 3, b], v + [internal])
        return [w[k + 1] - w[0] + dot(row, V) for k, row in enumerate(J)]

    def coefs(internal):
        A, B, C, P, R, T = [
            tie(r, s, internal)
            for r, s in [
                (c / 2, 2 * c),
                (2 * c, c / 2),
                (c / 2, c / 2),
                (c + d, c - 2 * d),
                (c - 2 * d, c + d),
                (c + d, c + d),
            ]
        ]
        tau = T[0] - P[0] - T[1] + R[1]
        return (2 * B[0] - B[1] + sum(C)) / 3, (2 * A[1] - A[0] + sum(C)) / 3, tau

    def gamma(r, s, abc):
        a, b, tau = abc
        return inv(J, [a + tau * (s - c), b + tau * (c - r)])

    pts = [(c, c, F(".1125"))]
    for i, j, wt in [
        (".059715871789770", ".470142064105115", ".066197076394253"),
        (".797426985353087", ".101286507323456", ".062969590272414"),
    ]:
        pts.extend((F(a), F(b), F(wt)) for a, b in [(i, j), (j, i), (j, j)])

    # Energy derivatives at the absolute internal values (0,0), (1,0), (0,1).
    def residual(internal):
        co = coefs(internal)
        R = zero
        for r, s, wt in pts:
            br, bs = 27 * s * (1 - 2 * r - s), 27 * r * (1 - r - 2 * s)
            bx, by = inv(J, [br, bs])
            (xx, yx), (xy, yy) = [
                inv(
                    J,
                    [
                        dot(dn, k)
                        for dn in [
                            [-1 - br / 3, 1 - br / 3, -br / 3, br],
                            [-1 - bs / 3, -bs / 3, 1 - bs / 3, bs],
                        ]
                    ],
                )
                for k in zip(*(v + [internal]))
            ]
            mx, my, mxy = D * (xx + nu * yy), D * (yy + nu * xx), D * (1 - nu) * (xy + yx) / 2
            gx, gy = gamma(r, s, co)
            R = lin(wt, [mx * bx + mxy * by + S * gx / 2, my * by + mxy * bx + S * gy / 2], R)
        return R

    f = residual(zero)
    A = list(zip(*[minus(residual(e), f) for e in [[one, 0], [0, one]]]))
    internal = inv(A, [-z for z in f])
    co = coefs(internal)

    def Q(r, s):
        return [S * y for y in gamma(r, s, co)]

    return Q, internal


def compare(case, nx, ny, field, u):
    tri = field.tri
    center = one / (3 if tri else 2)
    locs = [(center, center), (one / 6, one / 6), (one / 6, 2 * one / 3), (2 * one / 3, one / 6)]
    points = [field.shear(float(r), float(s))[0] for r, s in locs]
    for i, j in sample(nx, ny):
        for part in range(1 + tri):
            e = (i * ny + j) * (1 + tri) + part
            Q, internal = calc(field.x[e], u[e], case["t"])
            for (r, s), q in zip(locs, points):
                hp = Q(r, s)
                diff = [exact(q[e, k]) - hp[k] for k in range(2)]
                yield dict(
                    id=case["id"],
                    i=i,
                    j=j,
                    element=e,
                    r=float(r),
                    s=float(s),
                    Qx60=str(hp[0]),
                    Qy60=str(hp[1]),
                    Qx64=q[e, 0],
                    Qy64=q[e, 1],
                    abs_dQ=float(dot(diff, diff).sqrt()),
                    abs_dRmax=max(abs(float(exact(field.internal[e, k]) - internal[k])) for k in range(2))
                    if tri
                    else None,
                )
