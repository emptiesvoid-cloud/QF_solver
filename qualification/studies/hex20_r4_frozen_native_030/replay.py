"""Verify the sealed HEX20 R4 archive and recalculate its bounded observations."""
from fractions import Fraction
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from historical_checks import historical_checks, model_inputs
RECORD = HERE.parents[2] / "src/solveur/compatibility/hex20_r4_030_owner_promotion.json"


def digest(data):
    return sha256(data).hexdigest()


def exact(values):
    return [Fraction(float(value)) for value in values]


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def norm(values):
    return sqrt(float(dot(values, values)))


def words(parts):
    return [a + b for a, b in zip(exact(parts["high"]), exact(parts["low"]), strict=True)]


def csr(matrix, size, nnz):
    assert matrix["shape"] == [size, size]
    ptr, idx, data = (matrix[k] for k in ("indptr", "indices", "data"))
    assert len(ptr) == size + 1 and ptr[0] == 0 and ptr[-1] == len(idx) == len(data) == nnz
    assert all(a <= b for a, b in zip(ptr, ptr[1:]))
    values = [[0.0] * size for _ in range(size)]
    for row in range(size):
        i, j = ptr[row:row+2]
        cols = idx[i:j]
        assert cols == sorted(set(cols)) and all(0 <= k < size for k in cols) and all(data[i:j])
        for column, value in zip(cols, data[i:j], strict=True):
            values[row][column] = value
    return values


def balances(matrix, force, fixed, rotations, displacement):
    internal = [dot(row, displacement) for row in matrix]
    residual = [k - f for k, f in zip(internal, force, strict=True)]
    reactions = [value if index in fixed else Fraction() for index, value in enumerate(residual)]
    a = [dot(r, internal) for r in rotations]
    b = [sum(r[i] * residual[i] for i in range(60) if i not in fixed) for r in rotations]
    moment, ratio = moment_balance(rotations, force, reactions)
    assert moment == [x-y for x, y in zip(a, b, strict=True)]
    return internal, residual, reactions, a, b, moment, ratio


def sum_and_ratio(load, reaction):
    total = [a + b for a, b in zip(load, reaction, strict=True)]
    return total, norm(total) / max(norm(load), norm(reaction), 1.0)


def moment_balance(rotations, force, reactions):
    return sum_and_ratio([dot(r, force) for r in rotations], [dot(r, reactions) for r in rotations])


def replay():
    if not __debug__:
        raise RuntimeError("Run with verification checks enabled")
    record = json.loads(RECORD.read_bytes())
    proof = record["historical_execution"]
    archive = HERE / "native-evidence.zip"
    assert digest(archive.read_bytes()) == proof["archive_sha256"]
    assert digest((HERE / "model.json").read_bytes()) == record["input_json_sha256"]
    assert digest((HERE / "contract.json").read_bytes()) == record["contract_sha256"]
    assert json.loads((HERE / "model.json").read_bytes()) == model_inputs()
    with ZipFile(archive) as source:
        read = lambda name: json.loads(source.read(name))
        prefix = "attempt-0001/output/"
        seal_data, capture_data = [source.read(prefix + name) for name in ("seal.json", "capture.json")]
        assert digest(seal_data) == proof["seal_sha256"] and digest(capture_data) == proof["capture_sha256"]
        seal = json.loads(seal_data)
        assert seal["state"] == "SEALED_CAPTURE_PROTOCOL_COMPLETE" and len(seal["files"]) == 18
        for item in seal["files"]:
            raw = source.read(prefix + item["path"])
            assert len(raw) == item["bytes"] and digest(raw) == item["sha256"]
        ledger = read("attempt-ledger.json")
        assert digest(source.read("attempt-ledger.json")) == proof["ledger_sha256"]
        assert digest(source.read("execution-manifest.json")) == seal["manifest_sha256"] == proof["manifest_sha256"]
        manifest = read("execution-manifest.json")
        assert manifest["source_bindings"]["wheel_sha256"] == proof["wheel_sha256"]
        assert manifest["source_bindings"]["frozen_input_sha256"] == record["input_json_sha256"]
        assert manifest["criteria"] == json.loads((HERE / "contract.json").read_bytes())["historical_comparators"]
        assert manifest["criteria"]["moment_balance_relative_error"] == seal["historical_moment_limit"] == 1e-12
        assert (ledger["attempts_reserved"], ledger["attempts_executed"], ledger["max_attempts"]) == (1, 1, 1)
        assert not ledger["implicit_retry"] and ledger["state"] == "CAPTURE_PROTOCOL_COMPLETE"
        assert ledger["attempt"]["native_solve_attempts"] == 1
        assert digest(source.read("attempt-0001/reservation.json")) == seal["reservation_sha256"] == ledger["attempt"]["reservation_sha256"]
        assert digest(source.read("attempt-0001/attempt-final.json")) == ledger["attempt"]["final_receipt_sha256"]
        for prior in record["history"]:
            name = "history/" + prior["attempt"] + "-ledger.json"
            assert digest(source.read(name)) == prior["ledger_sha256"]
            assert read(name)["state"] == prior["controller_state"]
        wrapper = json.loads(capture_data)
        capture = wrapper["capture"]
        observed = capture["solution"]
        ops = capture["operators"]
        assert wrapper["solve_invocations"] == 1 and capture["model"] == manifest["model"] == model_inputs()
        saved_checks = read(prefix + "historical-checks.json")

    gen = observed["generation"]
    raw = bytes.fromhex(gen["Ke_f64_hex"])
    assert gen["source"] == "wheel_generated" and "injection" not in observed
    assert gen["local_dofs"] == list(range(60)) and len(raw) == 28800
    assert digest(raw) == gen["Ke_sha256"] == record["representation"]["stiffness_sha256"]
    matrix = csr(ops["K"], 60, 3408)
    assert struct.pack("<3600d", *(x for row in matrix for x in row)) == raw
    fixed = set(ops["fixed"])
    free = [i for i in range(60) if i not in fixed]
    linear = observed["linear_input"]
    assert len(fixed) == 24 and linear["free"] == free
    assert csr(linear["K"], 36, 1200) == [[matrix[i][j] for j in free] for i in free]
    assert linear["rhs_N"] == [ops["F_N"][i] for i in free]
    force = exact(ops["F_N"])
    nodes = [exact(row) for row in capture["model"]["nodes"]]
    rotations = [
        [part for x, y, z in nodes for part in components(x, y, z)]
        for components in (lambda x,y,z: (0,-z,y), lambda x,y,z: (z,0,-x), lambda x,y,z: (-y,x,0))
    ]
    stiffness = [exact(row) for row in matrix]
    refined = observed["refinement"]
    assert refined["schema"] == record["representation"]["schema"]
    assert refined["factorization_count"] == refined["correction_steps"] == 1
    displacement = words(refined["U_m"])
    reactions = words(refined["R_N"])
    assert all(displacement[i] == 0 for i in fixed) and all(reactions[i] == 0 for i in free)
    assert refined["U_m"]["high"] == observed["displacements"]
    internal, residual, operator_reaction, a, b, m, operator_ratio = balances(
        stiffness, force, fixed, rotations, displacement,
    )
    for i, value in enumerate(operator_reaction):
        high = float(value)
        low = float(value - Fraction(high))
        assert high == refined["R_N"]["high"][i] and low == refined["R_N"]["low"][i]
    exported, moment_ratio = moment_balance(rotations, force, reactions)
    _, force_ratio = sum_and_ratio([sum(force[i::3]) for i in range(3)], [sum(reactions[i::3]) for i in range(3)])
    work = dot(displacement, force)
    strain_twice = dot(displacement, internal)
    eq = observed["equilibrium"]
    assert eq["moment_imbalance_about_origin"] == list(map(float, exported))
    recomputed = {
        "moment_balance_relative_error": moment_ratio,
        "force_balance_relative_error": force_ratio,
        "secant_internal_energy": float(strain_twice / 2),
        "external_work_at_final_load": float(work),
        "linear_energy_identity_relative_error": float(abs(work - strain_twice) / max(abs(work), 1)),
        "free_relative_residual": norm([residual[i] for i in free]) / max(norm([force[i] for i in free]), 1.0),
    }
    assert all(eq[k] == v for k, v in recomputed.items())
    checks = historical_checks({**observed, "equilibrium": recomputed})
    assert checks == saved_checks and len(checks) == 13 and all(checks.values())
    assert record["observations"][0]["ratio"] == moment_ratio
    high_only = balances(stiffness, force, fixed, rotations, exact(refined["U_m"]["high"]))[-1]
    assert moment_ratio <= 1e-12 < high_only
    assert high_only == record["representation"]["single_word_displacement_ratio"]
    return {
        "state": ledger["state"], "ledger_sha256": proof["ledger_sha256"], "generated_Ke_sha256": digest(raw),
        "historical_checks": checks, "A_Nm": list(map(float, a)), "B_Nm": list(map(float, b)),
        "M_operator_Nm": list(map(float, m)), "M_export_Nm": list(map(float, exported)),
        "operator_moment_ratio": operator_ratio, "exported_moment_ratio": moment_ratio,
        "single_word_displacement_moment_ratio": high_only, "moment_limit": 1e-12,
        "new_native_resolutions": 0,
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, allow_nan=False))
