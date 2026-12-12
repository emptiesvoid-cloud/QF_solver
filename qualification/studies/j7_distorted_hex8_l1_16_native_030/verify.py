"""Audit one sealed native observation. Python 3.11+, standard library, no solve."""

from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
import gzip
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
LEGACY = HERE.with_name("j7_distorted_hex8_l1_16")
REGISTRY = HERE.parents[2] / "src/solveur/compatibility/j7_hex8_l1_16_030_owner_promotion.json"
SHARED = {"operators.npz", "positive.npz", "spectrum.json", "reduced.json.gz"}
MANIFEST = "4eeb620e94b43dfcb8fa2e6724166512c47b086d1eb50f2842b5ac61d16264f3"
ARCHIVE = "b10c3424cfcf09baa149bff8a93eadce4b90017bd942a2a000589149ea8bd345"


def digest(data):
    return sha256(data).hexdigest()


def read(name, stage=""):
    """Read only relative evidence. Deduplicate identical files by checking every seal."""
    assert Path(name).name == name and name not in ("", ".", "..")
    if name == "loaded.json":
        return (HERE / "model.json").read_bytes()
    if name in SHARED:
        return (LEGACY / "data" / name).read_bytes()
    if name == "stderr.log":
        return b""
    p = DATA / stage / name
    if p.is_file():
        return p.read_bytes()
    compressed = p.with_name(name + ".gz")
    if compressed.is_file():
        return gzip.decompress(compressed.read_bytes())
    if stage:
        return read(name)
    raise FileNotFoundError(p)


def item(name, stage=""):
    return json.loads(read(name, stage))


def sha(name, stage=""):
    return digest(read(name, stage))


def check_inventory(inv, stage):
    for name, value in inv.items():
        assert sha(name, stage) == value, (stage, name)
    assert inv["entry.json"] == item("READY.json")["entry"]
    assert inv["loaded.json"] == item("manifest.json")["files"]["input.json"]
    assert item("process.json", stage)["status"] == "PASS"


def chain(record):
    mf = item("manifest.json")
    ready = item("READY.json")
    hist = record["historical_execution"]
    assert sha("manifest.json") == MANIFEST == hist["manifest_sha256"]
    assert sha("archive.json") == ARCHIVE == hist["archive_sha256"]
    assert sha("READY.json") == hist["ready_sha256"]
    assert ready["contract"] == sha("CONTRACT.md") == record["contract_sha256"]
    assert item("case.json")["limits"]["resources"] == item("budgets.json") == ready["limits"]
    assert ready["limits"] == mf["limits"] and mf["BLAS_threads"] == 1
    assert ready["status"] == "READY" and not ready["reserved"]
    assert ready["initial_ledger"] == sha("ledger-initial.json")
    for p in (ready, item("ledger-initial.json")):
        assert (p["attempts"], p["maximum"], p["retries"]) == (0, 1, 0)
    assert item("ledger-initial.json")["state"] == "NOT_RUN"
    for name in ("budgets.json", "case.json", "CONTRACT.md"):
        assert sha(name) == mf["files"][name]
    for name, source in (("capture-source.py.txt", "test_case.py"), ("controller-source.py.txt", "control.py")):
        assert sha(name) == mf["files"][source]
    assert sha("build.json") in mf["prerequisites"].values()
    build = item("build.json")
    again = item("rebuild.json")
    assert build["clean"] and again["clean"] and build["source"] != again["source"]
    for k in ("head", "src_tree", "members", "wheel_sha256", "installed_files"):
        assert build[k] == again[k]
    assert build["head"] == mf["base"] == hist["source"] == ready["identity"]["head"]
    assert build["src_tree"] == mf["product_tree"]
    assert build["wheel_sha256"] == mf["wheel_sha256"] == hist["wheel_sha256"] == ready["identity"]["wheel"]
    assert build["installed_files"] == mf["installed_files"]
    for name, h in mf["installed_files"].items():
        assert build["members"][name] == h
    assert ready["identity"]["manifest"] == MANIFEST
    for stage in ("preflight", "double", ""):
        ident = item("identity.json", stage)
        assert ident == dict(ready["identity"], mode=stage or "physical")
        cap = item("capture.json", stage)
        if stage:
            fn = stage + "-receipt.json"
            receipt = item(fn)
            assert sha(fn) == ready[stage] and receipt["identity"] == ident and receipt["status"] == "PASS"
            assert cap["wheel_loaded_solves"] == cap["solves"] == 0
            check_inventory(receipt["files"], stage)
            if stage == "double":
                assert sha("archive.json", stage) == receipt["archive_sha256"]
                assert item("archive.json", stage) == receipt["files"]
                dummy = item("readback.json", stage)
                assert dummy["reader_pid"] != cap["pid"] and dummy["discarded_low_word_rejected"]
                assert dummy["stage"] == "PRESCRIBED" and not dummy["native_pass"]
                assert dummy["public_two_words"] and dummy["nonzero_low"] == 432
                assert sha("altered.npz", stage) != sha("state.npz", stage)
                assert sha("altered-public.json", stage) != sha("public-result.json", stage)
            else:
                assert cap["stage"] == "solver_entry"
        else:
            assert cap["wheel_loaded_solves"] == cap["solves"] == 1
            check_inventory(item("archive.json"), stage)
        assert cap["entry_sha256"] == ready["entry"]
        assert all(cap[k] == v for k, v in item("entry.json").items())
        assert cap["runtime"]["wheel_sha256"] == hist["wheel_sha256"]
        assert set(cap["runtime"]["blas"]) == {1}
        for name, h in cap["runtime"]["modules"].items():
            assert mf["installed_files"][name] == h
    refusals = item("refus.json")
    assert refusals["manifest"] == MANIFEST and refusals["ledger_unchanged"]
    assert set(refusals["fail_closed"]) == {"wrong_manifest", "missing_budget", "divergent_id", "consumed"}
    assert refusals["reservations"] == refusals["monitor_calls"] == 0
    reservation = item("reservation.json")
    once = item("launch-once.json")
    final = item("ledger-final.json")
    valid = item("validation.json")
    assert reservation["state"] == "RESERVED" and reservation["ready"] == sha("READY.json")
    assert once["reservation"] == final["reservation"] == sha("reservation.json")
    assert once["pid"] == cap["pid"] and once["start"] == "zero" and once["dispatch"] == cap["dispatch"]
    for p in (reservation, final):
        assert (p["manifest"], p["nodeid"], p["attempts"], p["maximum"], p["retries"]) == (
            MANIFEST,
            mf["nodeid"],
            1,
            1,
            0,
        )
    assert valid["ledger"] == final and final["state"] == "COMPLETE" and final["archive"] == ARCHIVE
    assert valid["status"] == "ARCHIVE_VALID" and valid["decision"] == final["decision"] == "CERTIFIED"
    assert valid["process"] == item("process.json")
    for key, name in (
        ("state", "state.npz"),
        ("public", "public-result.json"),
        ("capture", "capture.json"),
        ("readback", "readback.json"),
    ):
        assert sha(name) == valid[key + "_sha256"]
    for key, name in (
        ("state", "state.npz"),
        ("public_result", "public-result.json"),
        ("ledger", "ledger-final.json"),
        ("receipt", "validation.json"),
        ("readback", "readback.json"),
        ("terra_review", "RECU-TERRA.md"),
    ):
        assert sha(name) == hist[key + "_sha256"]
    return cap


def decimals(xs):
    return [D(x) for x in xs]


def matrix(rows):
    return [decimals(row) for row in rows]


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def norm(v):
    return dot(v, v).sqrt()


def mv(a, x):
    return [dot(row, x) for row in a]


def add_to(v, x, w):
    for i, c in enumerate(x):
        v[i] += w * c


def diff(x, y):
    return [a - b for a, b in zip(x, y, strict=True)]


def local_work(ct, u, f, fixed, rows, reported):
    """Independent 90-digit contraction of the archived pointwise operators.

    The inputs are rounded decimal coefficients. The rigorous interval
    and dyadic checks are performed separately by the shared verifier.
    """
    nu = D.from_float(0.495)
    mu = D(500000) / (1 + nu)
    bulk = D(1000000) / (3 * (1 - 2 * nu))
    value = [D(x.numerator) / x.denominator for x in u]
    assembled = [D(0)] * 459
    works = []
    upper = D("1e-38")
    worst = D(0)
    operators = json.loads(gzip.decompress(read("operators.json.gz")))
    assert len(operators) == len(rows) == 32
    for op, ordering, record in zip(operators, ct["pairs"], rows, strict=True):
        assert op["pair"] == ordering
        assert matrix(op["axes"]) == [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
        idx = [3 * n + i for n in ordering["nodes"] for i in range(3)]
        v = [value[i] for i in idx]
        k = dot(decimals(op["kappa"]), v)
        assert abs(k - (2 * sum(v[14:24:3]) - sum(v[2:12:3]) - sum(v[26:36:3])) / (4 * D("1.25") ** 2)) < D("1e-60")
        force = [D(0)] * 36
        residual = []
        conjugate = []
        weights = decimals(op["weights"])
        constraint = D(0)
        work = D(0)
        for b, h, weight, out in zip(op["bricks"], decimals(op["h"]), weights, record["amplitudes_m"], strict=True):
            alpha = mv(matrix(b["alpha"]), v)
            assert norm(diff(alpha, decimals(out))) < D("1e-58")
            assert h == D("1.25") and abs(weight - D(b["volume"]) * h * h) < D("1e-66")
            q = 8 * alpha[0] * D(b["directions"][0][2]) / (h * h)
            constraint += weight * (q - k)
            dilatation = dot(decimals(b["mean_div"]), v)
            r = [D(0)] * 6
            work += bulk * D(b["volume"]) * dilatation**2
            assert len(b["integration"]) == 8
            for point in b["integration"]:
                B, M = matrix(point["B"]), matrix(point["M"])
                assert all(row[5] == 0 for row in M[:5])
                w = D(point["w"])
                assert abs(w - D("0.0015625")) < D("1.5625e-15")
                e = mv(B, v)
                add_to(e, mv(M, alpha), D(1))
                avg = sum(e[:3]) / 3
                dev = [2 * mu * (t - avg) for t in e[:3]] + [mu * t for t in e[3:]]
                work += w * dot(dev, e)
                for i in range(6):
                    add_to(r, M[i], w * dev[i])
                    add_to(force, B[i], w * (dev[i] + (bulk * dilatation if i < 3 else 0)))
            # The common component is prescribed by the trace. Its virtual
            # force is essential even when the free difference is stationary.
            add_to(force, decimals(b["link0"]), r[0])
            conjugate.append(r[0])
            residual.extend(r[1:])
        residual.append(dot(conjugate, decimals(op["d"])))
        assert len(residual) == 11 and norm(residual) <= upper
        assert abs(constraint) / sum(weights) <= D("1e-35")
        assert abs(work - D(record["work_J"])) <= upper
        assert abs(work - dot(v, force)) <= upper
        gap = norm(diff(force, mv(matrix(op["K"]), v)))
        assert gap <= upper
        worst = max(worst, gap)
        works.append(work)
        for row, x in zip(idx, force, strict=True):
            assembled[row] += x
    assert abs(sum(works) - D(reported["W_J"])) <= upper
    support = [D(x) for row in reported["reactions_N"] for x in row]
    assert norm(diff([assembled[i] for i in fixed], support)) <= upper
    load = [D(x.numerator) / x.denominator for x in f]
    free = norm([a - b for i, (a, b) in enumerate(zip(assembled, load, strict=True)) if i not in fixed])
    assert abs(free - D(reported["absolute"][1])) <= upper
    return {"pairs": len(works), "max_decimal_pair_gap_N": str(worst), "free_N": str(free)}


def words(rows):
    assert [row["node"] for row in rows] == list(range(153))
    return tuple(row["dofs"][d] for row in rows for d in ("UX", "UY", "UZ"))


def check_transfer(record):
    """Only the inspection API, the new record and wheel RECORD may differ."""
    a, b = item("build.json"), item("public-build.json")
    assert b["head"] == "e8cfc317952d33bf8f44eeeeaade9af8a0691de6" and b["clean"]
    assert sha("REVUE-PUBLICATION.md") == "e1a0eff0b485cf5b2920b288977c25132560558a49ec3238fb0aab8dedf56247"
    changed = {k for k in a["members"].keys() | b["members"].keys() if a["members"].get(k) != b["members"].get(k)}
    decision = "solveur/compatibility/" + REGISTRY.name
    assert changed == {decision, "solveur/api/qualification_scope.py", "qf_solver-0.3.0.dist-info/RECORD"}
    assert b["installed_files"][decision] == b["members"][decision] == digest(REGISTRY.read_bytes())
    for name in item("capture.json")["runtime"]["modules"]:
        assert b["installed_files"][name] == a["installed_files"][name]
    assert not any("qualification/studies/" in name or name.endswith((".npz", ".h5")) for name in b["members"])
    before, after = item("trial-scopes.json"), item("public-scopes.json")
    for result, build in ((before, a), (after, b)):
        assert result["source"] == build["head"] and result["wheel_sha256"] == build["wheel_sha256"]
        assert result["status"] == "PASS" and result["installed_console_script"] and result["loaded_solves"] == 0
        assert all(row["cli_exit"] == 0 and row["matches_api"] for row in result["cases"].values())
    assert len(before["cases"]) == 16 and after["cases"].keys() - before["cases"].keys() == {record["scope_id"]}
    assert all(after["cases"][k] == v for k, v in before["cases"].items())
    assert len(before["variants"]) == 14 and before["variants"] == after["variants"]
    for row in after["variants"].values():
        assert row["cli_exit"] == 1 and row["matches_api"] and "observable_qualification" not in row
    assert before["j7"]["cli_exit"] == 1 and "observable_qualification" not in before["j7"]
    case = after["j7"]
    assert case["cli_exit"] == 0 and case["route_status"] == "EXPERIMENTAL_ROUTE"
    assert case["qualified_scope"] is None and case["verdict"] == "NOT_QUALIFIED_BY_SCOPE"
    obs = case["observable_qualification"]
    assert obs["verdict"] == record["status"] and obs["evidence_kind"] == "ARCHIVED_NATIVE"
    for k in ("input_json_sha256", "loaded_model_sha256", "scope_id", "scope", "observations", "exclusions"):
        assert obs[k] == record[k]
    return {"wheel": b["wheel_sha256"], "previous_scopes": 16, "excluded_variants": 14}


def run():
    for line in (HERE / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        expected, name = line.split("  ", 1)
        path = (HERE / name).resolve()
        assert path.is_relative_to(HERE) and digest(path.read_bytes()) == expected, name
    assert (
        digest((LEGACY / "verify.py").read_bytes())
        == "3196e2cf1ed43ce6f6f274f5b3ed25048274e27bd4db45a56da645bd6e850c72"
    )
    record = json.loads(REGISTRY.read_bytes())
    cap = chain(record)
    spec = spec_from_file_location("research_l1", LEGACY / "verify.py")
    old = module_from_spec(spec)
    spec.loader.exec_module(old)
    # The PR 161 verifier checks the interval matrices, 432-dimensional
    # positivity witness, 27 reactions, balances and Hxy certificate.
    previous = old.run()
    assert previous["status"] == "ARCHIVE_VERIFIED"
    assert sha("state.npz") == previous["state"]
    rb = item("readback.json")
    earlier = old.get(old.DATA / "readback.json.gz")
    # Only the research run makes an additional EAS6 comparison.
    for key, v in earlier.items():
        if key not in {"reader_pid", "reader_runtime", "readback_seconds", "comparison"}:
            assert rb[key] == v, key
    assert rb["native_pass"] and rb["public_two_words"] and rb["reader_pid"] != cap["pid"]
    assert (
        rb["operator_rebuilt_and_compared"] and rb["discarded_low_word_rejected"] is None
    )  # Alteration tested on the double only.
    assert rb["public_sha256"] == cap["public_sha256"] == sha("public-result.json")
    assert rb["sha256"] == cap["state_sha256"] == sha("state.npz")
    model = item("loaded.json")
    canonical = item("canonical-model.json")
    earlier_model = old.get(old.DATA / "loaded.json")
    assert earlier_model["analysis"]["parameters"].pop("experimental_eas_exact_residual_acceptance") is True
    for el in earlier_model["elements"]:
        assert el["type"] == "HEX8_EAS_EXPERIMENTAL"
        el["type"] = "HEX8_L1_EXPERIMENTAL"
    assert earlier_model == model == {k: canonical[k] for k in model}
    canonical_sha = digest(json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())
    system = cap["system"]
    assert system["model"] == record["input_json_sha256"] == sha("loaded.json")
    assert canonical_sha == system["loaded_hash"] == record["loaded_model_sha256"]
    assert system["seed"] == "zero" and system["old_state_seed"] is False
    assert system["native_port"] == record["historical_execution"]["source"]
    for key, name in (
        ("coefficients", "operators.json.gz"),
        ("operators_npz", "operators.npz"),
        ("reduced", "reduced.json.gz"),
        ("force_file", "rhs.npy"),
    ):
        assert system[key] == sha(name)
    assert system["local_proof"] == old.sha(old.DATA / "intervalles-32.json.gz")
    ct = old.get(old.DATA / "contrat-J7-L1-16.json")
    _, f, fixed, weights, scale = old.check_model(ct, cap)
    assert cap["geometry"]["fixed"] == fixed and cap["geometry"]["shared_Q1_faces"] == 124
    assert Q(cap["geometry"]["stored_scale"]) == scale
    rhs = read("rhs.npy")
    assert rhs[:8] == b"\x93NUMPY\x01\x00"
    reduced = struct.unpack("<432d", rhs[10 + int.from_bytes(rhs[8:10], "little") :])
    assert list(map(Q, reduced)) == [v for i, v in enumerate(f) if i not in fixed]
    u, hi, lo = old.read_npz(DATA / "state.npz")
    out = item("public-result.json")
    assert words(out["displacements"]) == hi and words(out["displacements_low"]) == lo
    assert all(hi[i] == lo[i] == 0 for i in fixed) and sum(x != 0 for x in lo) == 432
    assert out["status"] == cap["returned_status"] == "PASS" and out["run_verdict"] == "WARNING"
    assert not cap["profile"]["blocking_errors"]
    assert cap["profile"]["warnings"] == record["historical_execution"]["warnings"]
    solver = out["solver"]
    assert solver["backend"] == record["backend"] == "scipy" and solver["method"] == "direct"
    assert solver["loaded_model_sha256"] == canonical_sha
    assert solver["formulation"] == system["formulation"] == "HEX8_L1_EXPERIMENTAL"
    assert solver["integration"] == record["conditions"]["integration"]
    assert solver["link"] == record["conditions"]["link"]
    assert (solver["local_free"], solver["amplitudes_per_pair"], solver["precision_digits"]) == (11, 12, 70)
    st = solver["stability"]
    assert st == cap["stability"]["native"] and (st["certified_rank"], st["svd_rank_K64"]) == (432, 431)
    assert Q(st["lambda_min_lower_N_m"]) > 0 and Q(st["residual_frobenius_upper"]) < 1
    assert solver["history_N"] == cap["history_N"]
    history = list(map(Q, solver["history_N"]))
    assert len(history) == cap["updates"] + 1 == 9 and all(b < a for a, b in zip(history, history[1:]))
    assert 0 <= history[-1] <= Q(1, 10**22) < history[-2] and cap["stage"] == "INTERNAL_PASS"
    j = solver["j7"]
    assert j["recovery_pass"] and j["recovered"] == rb["J7"] and j["condensed"] == rb["J7_schur"]
    assert item("validation.json")["J7"] == rb["passed_J7"] == 4 and rb["J7_hi_only"]["passed"] == 3
    for a in (j["recovered"], j["condensed"]):
        assert a["passed"] == len(a["ratios"]) == 4 and max(map(Q, a["ratios"])) <= Q(1, 10**10)
    for k, v in j["recovery_maxima"].items():
        assert Q(v) <= Q(1, 10 ** (35 if k == "link_error_inv_m" else 38))
    with localcontext() as ctx:
        ctx.prec = 90
        check = local_work(ct, u, f, fixed, j["pairs"], j["recovered"])
    (obs,) = record["observations"]
    assert record["scope"] == "SIGNED_OBSERVATIONS_ONLY" and record["status"] == "QUALIFIED_BOUNDED"
    assert obs["component"] == "UZ" and obs["signed"] and obs["unit"] == "m"
    assert j["tip_uz_zero_based"] == list(weights) == [3 * i + 2 for i in obs["nodes_zero_based"]]
    assert set(weights.values()) == {Q(obs["weight_per_node"])} == {Q(1, 9)}
    d = sum(v * u[i] for i, v in weights.items())
    assert d == Q(obs["exact_m"]) == Q(j["signed_weighted_tip_fraction_m"]) == Q(rb["D_exact"]) < 0
    assert float(d) == obs["archived_value"] == j["signed_weighted_tip_m"]
    assert -d * scale == Q(previous["T_J"])
    L, U = map(Q, previous["reference_exact_m"])
    assert [L, U] == list(map(Q, cap["geometry"]["continuous_bounds"]))
    assert (
        digest(gzip.decompress((old.DATA / "certificat-Hxy.json.gz").read_bytes()))
        == record["conditions"]["continuous_certificate_sha256"]
    )
    e = max(abs(1 + d / L), abs(1 + d / U))
    assert L <= -d <= U and e == Q(previous["relative_max"]) <= Q(str(obs["relative_error_upper"]))
    assert Q(str(obs["relative_error_limit"])) == Q(1, 50) and e <= Q(1, 50)
    return dict(
        observation=record["scope_id"],
        transfer=check_transfer(record),
        signed_tip_m=rb["D_interval_m"],
        status=record["status"],
        weighted_tip_2pct=rb["decision"],
        error_min_pct=0,
        error_max_pct_outward=previous["max_pct_outward"],
        J7_ratio_ceil=previous["J7_ratio_ceil"],
        recovery=check,
        positivity=previous["positivity"],
        svd_rank=431,
        certified_rank=432,
        run_verdict=out["run_verdict"],
        archive=ARCHIVE,
        ledger=item("ledger-final.json")["state"],
        new_solves=0,
        new_reservations=0,
    )


if __name__ == "__main__":
    if not __debug__ or sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11+ with assertions enabled")
    print(json.dumps(run(), indent=2))
