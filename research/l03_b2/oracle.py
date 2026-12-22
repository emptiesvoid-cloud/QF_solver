"""Decimal physical oracle on matrices derived in B1, without product imports."""
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FIXED, FORCE, FREE, HERE, PI, read, save


def dec(value):
    ratio = Fraction(value)
    return Decimal(ratio.numerator) / Decimal(ratio.denominator)


def evaluate(study):
    b1 = study / "evidence/b1"
    ref = read(b1 / "ANALYTICAL_REFERENCE.json")
    archived = read(b1 / "MODAL_BASIS.json")
    inputs = read(study / "FREQUENCIES.json")
    with localcontext() as context:
        context.prec = 80
        K = [[dec(value) for value in row] for row in ref["K_local_N_m"]]
        M = [[dec(value) for value in row] for row in ref["M_local_kg"]]
        for exact, native in ((K, archived["K_global"]), (M, archived["M_global"])):
            max_value = max(abs(value) for row in exact for value in row)
            max_delta = max(abs(value - Decimal(native[i][j])) for i, row in enumerate(exact)
                            for j, value in enumerate(row))
            assert max_delta / max_value < Decimal("1e-14")
        assert all(K[i][j] == 0 == M[i][j] for i in FREE for j in FREE if i != j)
        rows = []
        for item in inputs:
            frequency = Decimal(item["input_hz"])
            omega = 2 * Decimal(PI) * frequency
            Z = [K[i][i] - omega**2 * M[i][i] for i in FREE]
            assert min(abs(z) for z in Z) > 0
            u = [Decimal(force) / zz for force, zz in zip(FORCE, Z)]
            reactions = [sum((K[i][j] - omega**2 * M[i][j]) * value for j, value in zip(FREE, u))
                         for i in FIXED]
            rows.append(dict(**item, exact_binary64_frequency_hz=str(frequency), omega_rad_s=str(omega),
                             impedance_N_per_m=list(map(str, Z)), response_m=list(map(str, u)),
                             supports_reference_N=list(map(str, reactions))))
    return rows


if __name__ == "__main__":
    save(HERE / "ANALYTICAL_SWEEP.json", evaluate(HERE))
