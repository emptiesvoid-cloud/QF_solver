"""Second TET4 assembly and exact contractions using explicit scalar loops."""
from decimal import Decimal
from fractions import Fraction


def tensor_stiffness(oracle):
    gradients = oracle["shape_gradients_per_m"]
    volume, lame, mu = map(Fraction, (oracle["volume_m3"], oracle["lame_Pa"], oracle["mu_Pa"]))

    def entry(row, column):
        i, a = divmod(row, 3)
        j, b = divmod(column, 3)
        left, right = gradients[i], gradients[j]
        dot = sum(left[k] * right[k] for k in range(3))
        return volume * (lame * left[a] * right[b] + mu * (a == b) * dot + mu * left[b] * right[a])

    return [[entry(i, j) for j in range(12)] for i in range(12)]


def barycentric_mass(oracle):
    # Integral of a simplex monomial is product(alpha!)/(sum(alpha)+3)!.
    from math import factorial, prod

    rho = oracle["density_kg_m3"]
    jac = oracle["det_jacobian_m3"]

    def moment(i, j):
        powers = [int(k == i) + int(k == j) for k in range(4)]
        return Fraction(rho * jac * prod(map(factorial, powers)), factorial(sum(powers) + 3))

    return [[(i % 3 == j % 3) * moment(i // 3, j // 3) for j in range(12)] for i in range(12)]


def norm_square(vector):
    return sum(value * value for value in vector)


def actions(K, M, value, vector):
    vec = list(map(Fraction, vector))
    stiff = [sum(Fraction(k) * v for k, v in zip(row, vec)) for row in K]
    inertia = [Fraction(value) * sum(Fraction(m) * v for m, v in zip(row, vec)) for row in M]
    return stiff, inertia


def exact_gram(matrix, vectors):
    columns = [list(map(Fraction, column)) for column in zip(*vectors)]
    return [[sum(a[i] * Fraction(matrix[i][j]) * b[j] for i in range(3) for j in range(3))
             for b in columns] for a in columns]


def exact_projector(basis):
    # The metric is a positive scalar multiple of the identity for this witness.
    left, right = [list(map(Fraction, col)) for col in zip(*basis)]
    a, d = norm_square(left), norm_square(right)
    b = sum(x*y for x, y in zip(left, right))
    determinant = a*d - b*b
    assert determinant > 0
    return [[(d*left[i]*left[j] - b*(left[i]*right[j] + right[i]*left[j]) + a*right[i]*right[j]) / determinant
             for j in range(3)] for i in range(3)]


def decimal(value):
    value = Fraction(value)
    return Decimal(value.numerator) / Decimal(value.denominator)
