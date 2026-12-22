"""Deux contre-épreuves, à partir de la capture locale antérieure. Aucune résolution."""

import gzip, json, sys, hashlib
from pathlib import Path
from fractions import Fraction as Q

P = Path(__file__).resolve().parent


def check():
    contract = P / "data/contrat-J7-L1-16.json"
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha(contract) == "261100490f1a89bf5a3a36898f58e0ded97ede2dde2ee213a388f124575db7a1"
    source = P / "data/L1-local.json.gz"
    raw = gzip.decompress(source.read_bytes())
    raw_sha = hashlib.sha256(raw).hexdigest()
    assert raw_sha == json.loads(contract.read_bytes())["provenance_sha256"]["luna/L1.json"]
    previous = json.loads(raw, parse_float=Q)
    collision = previous["collision"]
    h = Q(5, 4)
    a = Q(1, 500)
    c = Q(3, 10_000)
    mu = Q(10**6, 2) / (1 + Q(99, 200))
    bulk = Q(10**6, 3) / (1 - 2 * Q(99, 200))
    V = 2 * h / 100
    F = []
    S = []
    for x in (-h, Q(0), h):
        slope = a if x <= 0 else -a
        for z in (-Q(1, 100), Q(1, 100)):
            for _y in range(2):
                F.extend([slope * x * z, 0, -slope * x * x / 2])
                S.extend([slope * x * z, 0, a * h * x / 2])
    assert F == S == collision["nodal"] and collision["trace_identical"]
    wxz = mu * V * (a * h) ** 2 / 12
    assert abs(wxz - collision["exact_S_xz"]) < Q(1, 10**18) and collision["exact_F_xz"] == 0
    assert collision["L1"]["W_xz"] < Q(1, 10**130)
    # X uniform across a pair, Y & w uniform on the half-section.
    # Z = (w-1/4)/25 + c*(x*(y-1/2) - (75/4)*(-1/4)).
    varx = h * h / 3
    vary = varw = Q(1, 48)
    varz = varw / 625 + c * c * (varx * vary + Q(75, 4) ** 2 * vary + varx / 16)
    full = V * (bulk + 4 * mu / 3) * a * a * varz
    mean = V * a * a * (4 * mu * varz / 3 + bulk * (c * h / 8) ** 2)
    result = previous["cases"]["warped_equal"]["fields"]["F"]
    l1 = result["W_J"]["total"]
    assert abs(result["ref_full_J"]["total"] - full) < Q(1, 10**19)
    assert abs(result["ref_mean_J"]["total"] - mean) < Q(1, 10**20)
    assert abs(result["W_from_K_J"] - l1) < Q(1, 10**20)
    assert 0 < mean < l1 < full
    return dict(
        patch_source=raw_sha,
        opposite_slopes=dict(
            identical_translations=36,
            exact_field_F_xz_J=0,
            exact_field_S_xz_J=str(wxz),
            field_S_xz_mJ=float(1000 * wxz),
            L1_xz_J=float(collision["L1"]["W_xz"]),
        ),
        warped_equal_F=dict(
            law_full_J=str(full),
            law_mean_J=str(mean),
            full_microJ=float(10**6 * full),
            mean_microJ=float(10**6 * mean),
            L1_microJ=float(10**6 * l1),
            removed_volumetric_microJ=float(10**6 * (full - mean)),
            L1_vs_full_pct=float(100 * (l1 / full - 1)),
            L1_vs_mean_pct=float(100 * (l1 / mean - 1)),
        ),
        loaded_solves=0,
    )


if __name__ == "__main__":
    if sys.flags.optimize:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]:
        raise SystemExit("usage: python verify_limits.py")
    x = check()
    print(json.dumps(x, indent=2))
