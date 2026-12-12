"""Relecture autonome du J7 L1. Python 3.11+ standard, aucun solveur, aucune écriture."""

import ast, gzip, hashlib, json, math, struct, sys, zipfile
from itertools import product
from pathlib import Path
from fractions import Fraction as Q
from collections import Counter

P = Path(__file__).resolve().parent
DATA = P / "data"
H = "9228929db09181fce52a3f325d5430f09605598aba9b75309472b314091654d4"
HF = "6e2e6ce40479cc2bdd77cb97e3f20996e5d17649c86dbae509cbad1a8de2a4ea"


def get(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def compare_hashes(root, files):
    for name, digest in files.items():
        path = (root / name).resolve()
        assert path.is_relative_to(root.resolve()) and sha(path) == digest, name


def read_npz(path):
    def field(name):
        data = z.read(name + ".npy")
        assert data[:8] == b"\x93NUMPY\x01\x00"
        h = 10 + int.from_bytes(data[8:10], "little")
        metadata = ast.literal_eval(data[10:h].decode("ascii").strip())
        assert not metadata["fortran_order"]
        if name == "stage":
            assert metadata["shape"] == () and metadata["descr"] == "<U13"
            return data[h:].decode("utf-32le")
        assert metadata["descr"] == "<f8" and metadata["shape"] == (459,)
        return struct.unpack("<459d", data[h:])

    with zipfile.ZipFile(path) as z:
        assert field("stage") == "INTERNAL_PASS"
        high, low = field("u_hi"), field("u_lo")
    assert all(abs(b) <= math.ulp(a) / 2 for a, b in zip(high, low, strict=True))
    return [Q(a) + Q(b) for a, b in zip(high, low, strict=True)], high, low


def check_chain():
    provenance = get(P / "provenance.json")
    assert provenance["execution_manifest_sha256"] == H
    assert sha(DATA / "ledger-final.json") == HF
    compare_hashes(DATA, provenance["sha256"])
    assert {p.name for p in DATA.iterdir()} == set(provenance["sha256"])
    ready, final, initial = (get(DATA / name) for name in ("READY.json", "ledger-final.json", "ledger-initial.json"))
    assert ready["identity"]["manifest"] == H == initial["manifest"] == final["manifest"]
    assert ready["status"] == "READY" and not ready["reserved"]
    assert ready["initial_ledger"] == sha(DATA / "ledger-initial.json")
    assert initial["attempts"] == ready["attempts"] == 0
    assert initial["maximum"] == 1 and initial["retries"] == 0 and initial["state"] == "NOT_RUN"
    assert ready["contract"] == sha(DATA / "contrat-J7-L1-16.json")
    assert ready["identity"]["wheel"] == provenance["wheel_sha256"]
    assert ready["identity"]["head"] == provenance["reference_checkout"]
    assert final["reservation"] == sha(DATA / "reservation.json")
    reservation = get(DATA / "reservation.json")
    assert (
        reservation["ready"] == sha(DATA / "READY.json")
        and reservation["attempts"] == 1
        and reservation["mode"] == "physical"
    )
    assert final["state"] == "COMPLETE" and final["maximum"] == final["attempts"] == 1 and final["retries"] == 0
    assert final["archive"] == sha(DATA / "archive.json")
    archive = get(DATA / "archive.json")
    for name in archive.keys() & provenance["sha256"].keys():
        assert archive[name] == sha(DATA / name), name
    readback_digest = hashlib.sha256(gzip.decompress((DATA / "readback.json.gz").read_bytes())).hexdigest()
    assert readback_digest == archive["readback.json"]
    validation = get(DATA / "validation.json")
    assert validation["status"] == "ARCHIVE_VALID" and validation["ledger"] == final
    assert validation["capture_sha256"] == sha(DATA / "capture.json")
    assert validation["state_sha256"] == sha(DATA / "state.npz")
    assert validation["readback_sha256"] == readback_digest
    cap, rb = get(DATA / "capture.json"), get(DATA / "readback.json.gz")
    assert cap["state_sha256"] == sha(DATA / "state.npz") == rb["sha256"]
    assert cap["entry_sha256"] == ready["entry"] == archive["entry.json"]
    launch = get(DATA / "launch-once.json")
    assert launch["reservation"] == final["reservation"]
    assert cap["manifest"] == H and cap["mode"] == "physical"
    assert cap["runtime"]["wheel_sha256"] == provenance["wheel_sha256"]
    assert cap["system"]["formulation"] == provenance["source_formulation_id"]
    assert get(DATA / "process.json") == validation["process"]
    assert validation["process"]["elapsed_seconds"] <= ready["limits"]["timeout_seconds"]
    assert validation["process"]["peak_rss_bytes"] <= ready["limits"]["rss_soft_limit_mib"] * 2**20
    assert validation["process"]["peak_process_count"] <= ready["limits"]["process_tree_limit"]
    assert cap["state_sha256"] == sha(DATA / "state.npz") == rb["sha256"]
    assert cap["pid"] != rb["reader_pid"] and cap["solves"] == 1 and cap["wheel_loaded_solves"] == 0
    assert cap["system"]["seed"] == "zero" and not cap["system"]["old_state_seed"]
    assert cap["updates"] == 8 and all(Q(i) > Q(j) for i, j in zip(cap["history_N"], cap["history_N"][1:]))
    assert Q(cap["history_N"][-1]) <= Q(1, 10**22) < Q(cap["history_N"][-2])
    assert rb["numerical_pass"] and rb["local_pass"] and rb["clamp_preserved"]
    assert sha(DATA / "loaded.json") == archive["loaded.json"] == cap["system"]["model"]
    assert get(DATA / "process.json")["status"] == "PASS"
    assert cap["runtime"]["blas"] and set(cap["runtime"]["blas"]) == {1}
    return cap, rb


def integration(x):
    # Intégration de 4 |x-1/2| N_i(x) sur les deux demi-intervalles.
    # Simpson est exact sur chaque morceau polynomial de degré deux.
    result = []
    for i in range(3):

        def val(s):
            return 4 * abs(s - Q(1, 2)) * max(0, 1 - abs(2 * s - i))

        result.append(sum((b - a) * (val(a) + 4 * val((a + b) / 2) + val(b)) / 6 for a, b in zip(x, x[1:])))
    return result


def check_model(ct, cap):
    m = get(DATA / "loaded.json")
    assert m["units"] == {"system": "SI"} and m["materials"]["solid"] == {
        "type": "isotropic_3d",
        "E": 1000000,
        "nu": 0.495,
    }
    pos = [list(map(Q, v)) for v in m["nodes"]]
    cells = [el["nodes"] for el in m["elements"]]
    assert len(pos) == 153 and len(cells) == 64

    def ix(i, j, k):
        return i + 17 * j + 51 * k

    geom = []
    for k, j, i in product(range(3), range(3), range(17)):
        x, y, z = pos[ix(i, j, k)]
        assert x == Q(5 * i, 4) and y == Q(j, 2)
        geom.append(abs(z - Q(k, 50) - Q(3, 10000) * x * (y - Q(1, 2))))
    assert max(geom) == Q(cap["geometry"]["exact_nominal_gap_m"]) < Q(4, 10**18)
    faces = Counter()
    for b, (k, j, i) in enumerate(product(range(2), range(2), range(16))):
        cell = [ix(i + di, j + dj, k + dk) for dk in (0, 1) for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1))]
        assert cells[b] == cell
        for face in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            faces[tuple(sorted(cell[s] for s in face))] += 1
        if not i % 2:
            pair = ct["pairs"][b // 2]
            assert pair["bricks"] == [b, b + 1]
            assert pair["nodes"] == [ix(i + di, j + dj, k + dk) for di in (0, 1, 2) for dk in (0, 1) for dj in (0, 1)]
    assert max(faces.values()) == 2 and sum(n == 2 for n in faces.values()) == 124
    fixed = [3 * i + j for i in range(0, 153, 17) for j in range(3)]
    assert fixed == ct["fixed_zero"] and m["fixed_dofs"] == [
        dict(node=n, dofs=["UX", "UY", "UZ"]) for n in range(0, 153, 17)
    ]
    hat = integration([Q(0), Q(1, 2), Q(1)])
    assert hat == [Q(1, 3)] * 3
    weights = {3 * ix(16, j, k) + 2: hat[j] * hat[k] for k, j in product(range(3), repeat=2)}
    assert list(weights) == [r["uz"] for r in ct["reading_and_load"]]
    assert [str(q) for q in weights.values()] == [r["reading"] for r in ct["reading_and_load"]]
    f = [Q(0)] * 459
    assert len(m["loads"]) == 9
    for v in m["loads"]:
        dof = 3 * v["node"] + 2
        assert v["dof"] == "UZ" and not f[dof] and v["value"] == float(-weights[dof])
        f[dof] = Q(v["value"])
    scale = -sum(f)
    assert sum(weights.values()) == 1 and scale == Q(2**54 - 1, 2**54)
    assert sum(f[i] * pos[i // 3][1] for i in weights) == -scale / 2
    assert -sum(f[i] * pos[i // 3][0] for i in weights) == 20 * scale
    return pos, f, fixed, weights, scale


def dyadic_matrix(path, key):
    # Cas figé des deux matrices 432 x 432. Respecte les deux ordres NPY.
    with zipfile.ZipFile(path) as z:
        data = z.read(key + ".npy")
    assert data[:8] == b"\x93NUMPY\x01\x00"
    h = 10 + int.from_bytes(data[8:10], "little")
    meta = ast.literal_eval(data[10:h].decode("ascii").strip())
    assert meta["descr"] == "<f8" and meta["shape"] == (432, 432)
    vec = struct.unpack("<186624d", data[h:])
    den = max(x.as_integer_ratio()[1] for x in vec)
    flat = [int(x * den) for x in vec]
    assert all(v / den == x for v, x in zip(flat, vec, strict=True))
    rows = [flat[i : i + 432] for i in range(0, len(flat), 432)]
    if meta["fortran_order"]:
        rows = list(zip(*rows))
    return rows, den


def check_positivity(proof, st, fixed):
    # Vérification autonome, sans BLAS. Produit par lignes creuses pour A et
    # contraction sur le triangle inférieur du congruent symétrique.
    mat, da = dyadic_matrix(DATA / "operators.npz", "preconditioner_matrix")
    W, dw = dyadic_matrix(DATA / "positive.npz", "W")
    assert all(mat[i][j] == mat[j][i] for i in range(432) for j in range(i))
    assert all(not any(row[i + 1 :]) for i, row in enumerate(W))
    nz = [[(k, v) for k, v in enumerate(row) if v] for row in mat]
    d = dw * dw * da
    f2 = 0
    for i, wi in enumerate(W):
        y = [0] * 432
        for k, r in enumerate(wi[: i + 1]):
            if r:
                for j, a in nz[k]:
                    y[j] += r * a
        for j in range(i + 1):
            t = sum(a * b for a, b in zip(y, W[j][: j + 1]))
            f2 += (t - d) ** 2 if j == i else 2 * t * t
    ps = st["proof64"]
    rho = Q(ps["residual_F_upper"])
    w2 = Q(sum(x * x for row in W for x in row), dw**2)
    assert Q(f2, d * d) <= rho**2 < 1 and w2 == Q(ps["W_squared_F"])
    lam = (1 - rho) / w2
    assert lam == Q(ps["lambda_min_lower_N_m"])
    # Contrôler chaque coefficient de la réduction, y compris les zéros.
    red = json.loads(gzip.decompress((DATA / "reduced.json.gz").read_bytes()))
    free = [j for j in range(459) if j not in fixed]
    assert red["dofs"] == free and len(red["rows"]) == 432
    indexes = {a: i for i, a in enumerate(free)}
    cmp = [{} for _ in free]
    for i, row in enumerate(red["rows"]):
        for j, v in row:
            assert j >= i and j not in cmp[i]
            cmp[i][j] = cmp[j][i] = Q(v)
    rnd = max(
        sum(abs(Q(v, da) - row.get(j, 0)) for j, v in enumerate(mr) if v or j in row)
        for row, mr in zip(cmp, mat, strict=True)
    )
    assert rnd == Q(st["rounding_inf_N_m"])
    ik = [{} for _ in free]
    for rec in proof["pairs"]:
        idx = [indexes.get(3 * z + t) for z in rec["pair"]["nodes"] for t in (0, 1, 2)]
        for i, k in enumerate(idx):
            if k is None:
                continue
            for j, h in enumerate(idx):
                if h is None:
                    continue
                l, u = ik[k].get(h, (0, 0))
                ik[k][h] = (l + rec["lo"][i][j], u + rec["hi"][i][j])
    errs = []
    for row, iv in zip(cmp, ik, strict=True):
        assert row.keys() <= iv.keys()
        errs.append(sum(max(abs(Q(t, 2**512) - row.get(k, 0)) for t in ends) for k, ends in iv.items()))
    dev = max(errs)
    assert dev <= Q(st["interval_comparison"]["infinity_absolute_N_m"])
    assert lam - rnd - dev >= Q(st["re_integrated_min_N_m"]) > 0
    return dict(
        congruence_F_upper=float(rho),
        A64_to_decimal_inf=float(rnd),
        decimal_to_ideal_free_inf=float(dev),
        ideal_lower_floor_N_m=str(math.floor((lam - rnd - dev) * 10**19)) + "e-19",
    )


def contract_at_state(ct, rb, u, pos, f, fixed, scale):
    # Appliquer séparément les 32 matrices d'intervalles aux traces.
    # Les produits et l'assemblage sont entiers, à dénominateur commun.
    proof = json.loads(gzip.decompress((DATA / "intervalles-32.json.gz").read_bytes()))
    assert int(proof["denominator"]) == 2**512 and proof["contract"] == sha(DATA / "contrat-J7-L1-16.json")
    assert proof["reproduced_16_level"] == get(DATA / "borne-L1.json")["results"]["16"]
    assert len(proof["pairs"]) == len(ct["pairs"]) == 32
    unit = max(v.denominator for v in u)
    n = [int(v * unit) for v in u]
    assert all(Q(v, unit) == y for v, y in zip(n, u, strict=True))
    den = unit * 2**512
    a = [0] * 459
    b = [0] * 459
    for p, r in zip(ct["pairs"], proof["pairs"], strict=True):
        assert r["pair"] == p
        dof = [3 * j + k for j in p["nodes"] for k in (0, 1, 2)]
        for row, lo, hi in zip(dof, r["lo"], r["hi"], strict=True):
            for j, lower, upper in zip(dof, lo, hi, strict=True):
                assert lower <= upper
                x, y = lower * n[j], upper * n[j]
                a[row] += min(x, y)
                b[row] += max(x, y)
    K = [(Q(l, den), Q(h, den)) for l, h in zip(a, b, strict=True)]
    residual = [(l - t, h - t) for (l, h), t in zip(K, f, strict=True)]

    def dot(coef, vec):
        lower = upper = Q(0)
        for c, (x, y) in zip(coef, vec, strict=True):
            lower += min(c * x, c * y)
            upper += max(c * x, c * y)
        return lower, upper

    def maxabs(I):
        return max(map(abs, I))

    ex = rb["J7_exact"]
    T = sum(x * y for x, y in zip(u, f, strict=True))
    work = dot(u, K)
    assert T == Q(ex["external_work_exact_J"]) and work == tuple(map(Q, ex["W_J"]))
    assert [residual[j] for j in fixed] == [tuple(map(Q, row)) for row in ex["reactions_N"]]
    loads = [K[i] if i in fixed else (q, q) for i, q in enumerate(f)]
    torque = []
    total = []
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        total.append(dot([1] * 153, loads[i::3]))
        torque.append(dot([v[j] for v in pos] + [-v[k] for v in pos], loads[k::3] + loads[j::3]))
    assert total == [tuple(map(Q, z)) for z in ex["force_N"]]
    assert torque == [tuple(map(Q, z)) for z in ex["moment_Nm"]]
    norms = [max(1, abs(T) / 2), 1, 1, 20 * scale / 3]
    assert norms == list(map(Q, ex["denominators"]))

    def norm2sq(I):
        return sum(maxabs(v) ** 2 for v in I)

    sq = [
        (maxabs([t - T for t in work]) / 2) ** 2,
        norm2sq([v for j, v in enumerate(residual) if j not in fixed]),
        norm2sq(total),
        norm2sq(torque),
    ]
    upper = list(map(Q, ex["ratios_upper"]))
    assert all(0 <= q <= Q(1, 10**10) and z <= (norm * q) ** 2 for q, z, norm in zip(upper, sq, norms, strict=True))
    assert all(0 <= x <= Q(y) for x, y in zip(upper, ex["decimal_upper_40"], strict=True))
    return T, upper, check_positivity(proof, get(DATA / "spectrum.json"), fixed)


def terra_results(rb, st):
    terra = {}
    for s in [
        "jacobian-a703039abf9745978250b581c8b61e57",
        "jacobian-f3e1f24e51e7459e9fb6d6dfd7d744a8",
        "constraints-2281ad792ab748f5a3c0feecee6f7fb3",
        "positive-f8239c72d2224f918a76e77915ba7dc1",
    ]:
        rec = get(DATA / ("recu-" + s + ".json.gz"))
        assert rec["return_code"] == 0 and not rec["stop_reason"] and not rec["stderr"]
        terra[s[:11]] = rec["result"]
    positive = terra["positive-f8"]
    for k in (
        "exact_positive",
        "W_squared_fraction_match",
        "residual_F2_exact_le_upper_squared",
        "lambda_lower_matches_formula",
        "lambda_is_conservative",
    ):
        assert positive[k]
    t90, t110 = terra["jacobian-a7"], terra["jacobian-f3"]
    assert [t90["digits"], t110["digits"]] == [90, 110]
    refs = [Q(v) for row in rb["J7"]["reactions_N"] for v in row]
    reac = []
    ratios = []
    channels = []
    for q in (t90, t110, terra["constraints"]):
        assert q["D_fraction"] == rb["D_exact"] and q["error_max"] == rb["precision"]["error_max"]
        assert q["state_sha256"] == sha(DATA / "state.npz") and q["precision_decision"] == "CERTIFIED"
        assert len(q["pairs"]) == 32
        assert all(Q(j["force_gap_N"]) < Q(1, 10**38) and Q(j["stationarity_N"]) < Q(1, 10**38) for j in q["pairs"])
        for key in ("virtual_action", "gram_action"):
            rows = q[key]["reactions"]
            assert [i for i, v in rows] == get(DATA / "capture.json")["geometry"]["fixed"]
            reac.extend(abs(Q(v) - w) for (i, v), w in zip(rows, refs, strict=True))
            ratios.extend(abs(Q(v) - Q(w)) for v, w in zip(q[key]["ratios"], rb["J7"]["ratios"], strict=True))
        channels.extend(abs(Q(t) - Q(rb["work"][k])) for k, t in q["work_channels"].items())
        assert abs(Q(q["contrast_relaxation_J"]) - Q(rb["relaxed_from_P2_J"])) < Q(1, 10**50)
    assert max(reac + ratios + channels) < Q(1, 10**50)
    return dict(
        corrected_digits=[90, 110],
        signed_reaction_max_delta_N=float(max(reac)),
        ratio_max_delta=float(max(ratios)),
        channel_max_delta_J=float(max(channels)),
        stored_slope_residual_N=float(t110["virtual_action"]["ratios"][1]),
        SPD_exact=positive["exact_positive"],
        factor_rank=st["factor_rank"],
        rank_K_binary64=st["svd_rank_K"],
    )


def run():
    cap, rb = check_chain()
    ct = get(DATA / "contrat-J7-L1-16.json")
    pos, f, fixed, weights, scale = check_model(ct, cap)
    u, hi, lo = read_npz(DATA / "state.npz")
    assert all(hi[i] == lo[i] == 0 for i in fixed) and sum(x != 0 for x in lo) == 432
    s = get(DATA / "borne-L1.json")["results"]["16"]
    assert sha(DATA / "eas6-archive.json") == s["sha_archive"]
    assert sha(DATA / "eas6-state.npz") == s["sha_state"] == get(DATA / "eas6-archive.json")["state.npz"]
    old, _, _ = read_npz(DATA / "eas6-state.npz")

    def displacement(a):
        return sum(t * a[i] for i, t in weights.items())

    d, d0 = map(displacement, (u, old))
    assert d == Q(rb["D_exact"]) < 0 and d0 == Q(ct["existing_EAS6"]["D_m"])
    assert d - d0 == Q(rb["comparison"]["delta_D_m"])
    T, upper, spd = contract_at_state(ct, rb, u, pos, f, fixed, scale)
    assert T == -scale * d
    assert (
        hashlib.sha256(gzip.decompress((DATA / "certificat-Hxy.json.gz").read_bytes())).hexdigest()
        == "8e1c91d0cddc8fcf264ac4e3eb14fbed768cbaaa33800186eb565e7abb26a608"
    )
    con = get(DATA / "certificat-Hxy.json.gz")["exact_and_outward"]
    L, U = [Q(con[k]["exact"]) for k in ("lower_m", "new_upper_m")]
    assert [L, U] == list(map(Q, ct["exact_certificate_m"])) and L < -d < U
    err_min = max(0, 1 + d / L, -d / U - 1)
    err_max = max(abs(1 + d / L), abs(1 + d / U))
    assert err_max == Q(rb["precision"]["error_max"]) <= Q(1, 50)
    assert err_min == Q(rb["precision"]["error_min"]) == 0
    assert Q(49, 50) * U <= -d <= Q(51, 50) * L
    assert get(DATA / "validation.json")["decision"] == rb["decision"] == "CERTIFIED"
    st = get(DATA / "spectrum.json")
    assert st["factor_rank"] == 432 and st["svd_rank_K"] == 431
    assert Q(st["re_integrated_min_N_m"]) > Q(99, 10**21)
    assert len(st["pairs"]) == 32
    for z, r in zip(st["pairs"], rb["pairs"], strict=True):
        assert z["rank_K"] == z["rank_factor"] == 30 and z["rank_H"] == 11 and z["cond_H"] <= 1e12
        assert max(*z["rigid_relative"], z["factor_relative"], z["symmetry"]) <= 1e-12
        assert Q(r["stationarity_N"]) <= Q(1, 10**38) and Q(r["action_gap_N"]) <= Q(1, 10**38)
        assert len(r["free_residual_N"]) == 11 and sum(Q(v) ** 2 for v in r["free_residual_N"]) <= Q(1, 10**76)
    a, b = map(Q, ct["ideal_prediction_before_execution"]["16"]["stored"]["exact_D_abs_m"])
    pad = Q(rb["J7_exact"]["residual_padding_m"])
    assert (pad * scale) ** 2 * Q(99, 10**21) >= scale * b * upper[1] ** 2 and a - pad <= -d <= b + pad
    audit = terra_results(rb, st)
    pct = math.ceil(100 * err_max * 10**15)
    return dict(
        case="J7 L1 16x2x2",
        status="ARCHIVE_VERIFIED",
        state=sha(DATA / "state.npz"),
        manifest=H,
        ledger=HF,
        D_exact_m=str(d),
        delta_from_EAS6_m=str(d - d0),
        T_J=str(T),
        J7_ratio_ceil=rb["J7_exact"]["decimal_upper_40"],
        ideal_consistent=True,
        reference_exact_m=list(map(str, (L, U))),
        relative_min=str(err_min),
        relative_max=str(err_max),
        max_pct_outward=f"{pct // 10**15}.{pct % 10**15:015d}",
        positivity=spd,
        audit=audit,
        decision="CERTIFIED",
        new_solves=0,
        new_reservations=0,
    )


if __name__ == "__main__":
    if sys.flags.optimize:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]:
        raise SystemExit("usage: python verify.py")
    print(json.dumps(run(), indent=2))
