"""Exact TET4 reference. No product dependency or captured output."""
import json
import sys
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

PI = Decimal("3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117")
GRADIENTS = [(-1, -1, -1), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
VOLUME = F(1, 6)
E, NU, RHO = 210_000_000_000, F(3, 10), 7800
MU = E / (2 * (1 + NU))
LAME = E * NU / ((1 + NU) * (1 - 2 * NU))
FREE = [3, 4, 5]


def decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def reference():
    columns = []
    for a, b, c in GRADIENTS:
        columns.extend([(a, 0, 0, b, 0, c), (0, b, 0, a, c, 0), (0, 0, c, 0, b, a)])
    stiffness = [
        [VOLUME * (
            LAME * sum(left[:3]) * sum(right[:3])
            + 2 * MU * sum(left[i] * right[i] for i in range(3))
            + MU * sum(left[i] * right[i] for i in range(3, 6))
        ) for right in columns]
        for left in columns
    ]
    mass = [
        [RHO * VOLUME / 20 * (1 + (i // 3 == j // 3)) * (i % 3 == j % 3) for j in range(12)]
        for i in range(12)
    ]
    values = [stiffness[i][i] / mass[i][i] for i in [4, 5, 3]]
    with localcontext() as context:
        context.prec = 80
        omega = [decimal(value).sqrt() for value in values]
        frequency = [value / (2 * PI) for value in omega]
    return {
        "young_Pa": E, "poisson": str(NU), "density_kg_m3": RHO,
        "lame_Pa": str(LAME), "mu_Pa": str(MU),
        "volume_m3": str(VOLUME), "physical_mass_kg": str(RHO * VOLUME),
        "jacobian_m": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "det_jacobian_m3": 1,
        "shape_gradients_per_m": GRADIENTS, "B_per_m": list(map(list, zip(*columns))),
        "free_indices": FREE,
        "K_local_N_m": [[str(v) for v in row] for row in stiffness],
        "M_local_kg": [[str(v) for v in row] for row in mass],
        "K_ff_N_m": [[str(stiffness[i][j]) for j in FREE] for i in FREE],
        "M_ff_kg": [[str(mass[i][j]) for j in FREE] for i in FREE],
        "eigenvalues_s_2": list(map(str, values)),
        "omega_rad_s_80_digits": list(map(str, omega)),
        "frequency_Hz_80_digits": list(map(str, frequency)),
        "P_YZ": [[0, 0, 0], [0, 1, 0], [0, 0, 1]],
        "P_X": [[1, 0, 0], [0, 0, 0], [0, 0, 0]],
    }


if __name__ == "__main__":
    output = Path(sys.argv[1]) / "ANALYTICAL_REFERENCE.json"
    output.write_bytes((json.dumps(reference(), indent=2, allow_nan=False) + "\n").encode())
