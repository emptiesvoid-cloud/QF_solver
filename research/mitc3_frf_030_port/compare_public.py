"""Read a prospective installed CLI result and compare it with archived R2 responses."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile

from installed_probe import GRID, extract_tip


def compare(result, archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != "01123f06c0e4d22b76a7af02d9da99a30b74edb519834ce643929c91c2422656":
        raise ValueError("Unexpected R2 archive")
    u = [complex(*parts) for parts in extract_tip(json.loads(result.read_bytes()))]
    with ZipFile(archive) as source:
        qf, aster = (json.loads(source.read(f"native/{name}.json")) for name in ("qf", "aster"))
    assert [row["frequency_Hz"] for row in qf] == [row["frequency_Hz"] for row in aster] == GRID
    original = [complex(*row["mean_UZ_m"]) for row in qf]
    reference = [complex(*row["mean_UZ_m"]) for row in aster]
    assert all(value != 0 for value in u + reference)
    delta = [abs(a - b) for a, b in zip(u, reference, strict=True)]
    scale = max(map(abs, reference))
    ratio = math.sqrt(math.fsum(d*d for d in delta) / len(GRID)) / scale
    return dict(ratio=ratio, denominator_m=scale, verdict="PASS" if ratio <= 0.01 else "FAIL",
                points=[dict(frequency_Hz=hz, public_UZ_m=[p.real, p.imag],
                             delta_from_R2_QF_m=abs(p - q), delta_from_Aster_m=abs(p - a),
                             phase_delta_deg=math.degrees(cmath.phase(p/a)))
                        for hz, p, q, a in zip(GRID, u, original, reference, strict=True)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.result, args.archive), indent=2, allow_nan=False))
