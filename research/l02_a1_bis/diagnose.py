"""Replay stored systems without product imports, FEM assembly or linear solves."""
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import file_digest
import json
import math
import os
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "l02_a1"))
from compare import decision, public_words, weighted_fraction


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def csr(arrays, prefix):
    matrix = csr_matrix((arrays[prefix + "_data"], arrays[prefix + "_indices"],
                         arrays[prefix + "_indptr"]), shape=tuple(arrays[prefix + "_shape"]))
    for field in ("data", "indptr", "indices"):
        stored = arrays[prefix + "_" + field]
        replayed = getattr(matrix, field)
        if replayed.dtype != stored.dtype or replayed.tobytes() != stored.tobytes():
            raise ValueError(f"{prefix} CSR changed on reload: {field}")
    return matrix


def fraction(value):
    return Fraction.from_float(float(value))


def rows(matrix, x, convert, zero):
    d = [convert(v) for v in matrix.data]
    for i, j in zip(matrix.indptr[:-1], matrix.indptr[1:]):
        yield sum((d[k] * x[matrix.indices[k]] for k in range(i, j)), zero)


def squared_norm(values):
    return sum(v * v for v in values)


def norm(values):
    return math.sqrt(float(squared_norm(values)))


def exact_metrics(matrix, raw_x, raw_b, native):
    x, b = [list(map(fraction, v)) for v in (raw_x, raw_b)]
    p = list(rows(matrix, x, fraction, Fraction()))
    residual = [u - v for u, v in zip(p, b)]
    evaluation_error = [fraction(u) - v for u, v in zip(native, residual)]
    norm_r2 = squared_norm(residual)
    reference2 = max(squared_norm(b), squared_norm(p))
    with localcontext() as ctx:
        ctx.prec = 100
        convert = lambda value: Decimal.from_float(float(value))
        xd, bd = [list(map(convert, v)) for v in (raw_x, raw_b)]
        pd = list(rows(matrix, xd, convert, Decimal(0)))
        rd = [u - v for u, v in zip(pd, bd)]
        decimal_ratio = float((squared_norm(rd) / max(squared_norm(bd), squared_norm(pd))).sqrt())
        row_delta = max(abs(Fraction(v) - exact) for v, exact in zip(rd, residual))
    ratio = math.sqrt(float(norm_r2 / reference2))
    if not math.isclose(ratio, decimal_ratio, rel_tol=1e-14):
        raise ValueError("dyadic and decimal residual calculations disagree")
    return residual, evaluation_error, {
        "dyadic_residual_l2": math.sqrt(float(norm_r2)),
        "dyadic_reference_l2": math.sqrt(float(reference2)), "dyadic_ratio": ratio,
        "dyadic_squared_ratio_fraction": str(norm_r2 / reference2),
        "decimal100_ratio": decimal_ratio, "decimal100_max_row_delta_N": float(row_delta),
        "evaluation_error_l2": norm(evaluation_error), "evaluation_error_relative": norm(evaluation_error)
        / math.sqrt(float(reference2)), "dyadic_above_binary64_limit": norm_r2 / reference2 > fraction(1e-7)**2,
    }


def check_mapping(a, b, k, arrays, model, reduction):
    dofs = {(node, name): index for index, node, name in reduction["dofs"]}
    fixed = sorted({dofs[bc["node"], name] for bc in model["fixed_dofs"] for name in bc["dofs"]})
    dim = len(dofs)
    free = sorted(set(range(dim)) - set(fixed))
    force = np.zeros(dim)
    for load in model["loads"]:
        force[dofs[load["node"], load["dof"]]] += load["value"]
    t = csr(arrays, "T")
    expected = k[free, :][:, free]
    checked = {
        "full_dofs": dim, "fixed_dofs": len(fixed), "free_dofs": len(free),
        "node_major_ux_uy_uz": reduction["dofs"] ==
        [[3 * n + j, n, name] for n in range(len(model["nodes"])) for j, name in enumerate(("UX", "UY", "UZ"))],
        "model_fixed_matches": np.array_equal(fixed, arrays["fixed"]),
        "independent_order_matches": np.array_equal(free, arrays["independent"]),
        "affine_map_is_expected_selection": bool((t != np.eye(dim)[:, free]).sum() == 0),
        "offset_is_zero": np.count_nonzero(arrays["offset"]) == 0,
        "full_load_matches_model": np.array_equal(force, arrays["force"]),
        "reduced_rhs_matches": np.array_equal(b, force[free]),
        "reduced_values_match_symmetrized_free_block": (a != (expected + expected.T) * 0.5).nnz == 0,
        "no_mpc": not reduction["constraints"],
    }
    if not all(checked[key] for key in checked if not key.endswith("_dofs")):
        raise ValueError(f"captured mapping inconsistent: {checked}")
    return checked


def mechanics(path, model, arrays, k):
    api = json.loads((path / "api_return.json").read_bytes())
    result_file = path / "result.json"
    if digest(result_file) != api["primary_sha256"] or api["pid"] == os.getpid():
        raise ValueError("saved result identity")
    result = json.loads(result_file.read_bytes())
    high, low = public_words(result, len(model["nodes"]), require_low=False)
    if not np.array_equal(np.array(high)[arrays["independent"]], arrays["x"]):
        raise ValueError("accepted API displacements differ from the guarded candidate")
    u = list(map(fraction, high))
    force = list(map(fraction, arrays["force"]))
    ku = list(rows(k, u, fraction, Fraction()))
    fixed = set(arrays["fixed"])
    residual = [a - b for a, b in zip(ku, force)]
    net = [force[i] + (residual[i] if i in fixed else 0) for i in range(len(u))]
    resultant = [sum(net[j::3]) for j in range(3)]
    moment = [Fraction()] * 3
    for node, coords in enumerate(model["nodes"]):
        x, y, z = map(fraction, coords)
        fx, fy, fz = net[3 * node:3 * node + 3]
        for j, term in enumerate((y*fz - z*fy, z*fx - x*fz, x*fy - y*fx)):
            moment[j] += term
    external = sum(x*y for x, y in zip(u, force))
    internal = sum(x*y for x, y in zip(u, ku))
    nf = norm(force)
    measures = {
        "energy_identity": (float(abs(internal - external) / 2), max(1.0, float(abs(external) / 2))),
        "free_residual": (norm([r for i, r in enumerate(residual) if i not in fixed]), max(1.0, nf)),
        "force_closure": (norm(resultant), max(1.0, nf)),
        "moment_closure": (norm(moment), max(1.0, 20 * nf)),
    }
    tip = [i for i, point in enumerate(model["nodes"]) if point[0] == 20.0]
    return {"api_status": result["status"], "producer_pid": api["pid"], "reader_pid": os.getpid(),
            "primary_sha256": api["primary_sha256"], "accuracy": decision(weighted_fraction(high, low, tip)),
            "criteria": {name: {"numerator": n, "denominator": d, "ratio": n/d,
                                "limit": 1e-10, "passes": n/d <= 1e-10}
                         for name, (n, d) in measures.items()}}


def main(path, output):
    guard = json.loads((path / "guard.json").read_bytes())
    model = json.loads((path / "model.json").read_bytes())
    artifact = path / "operands.npz"
    if digest(artifact) != guard["operands_sha256"]:
        raise ValueError("binary capture hash mismatch")
    with np.load(artifact, allow_pickle=False) as data:
        arrays = dict(data)
    for key, meta in guard["arrays"].items():
        if arrays[key].dtype.str != meta["dtype"] or list(arrays[key].shape) != meta["shape"]:
            raise ValueError("archive array metadata mismatch: " + key)
    a, k = (csr(arrays, name) for name in ("A", "K"))
    b, x = arrays["b"], arrays["x"]
    if not all(values.dtype == np.float64 for values in (a.data, b, x)):
        raise ValueError("expected native binary64 inputs")
    product = a @ x
    native = product - b
    native_ratio = float(np.linalg.norm(native) / max(np.linalg.norm(b), np.linalg.norm(product)))
    event, = guard["guards"]
    if not math.isclose(native_ratio, event["relative"], rel_tol=1e-14):
        raise ValueError("native replay does not reproduce the observed ratio")
    exact, error, precise = exact_metrics(a, x, b, native)
    dense = a.toarray()
    singular = np.linalg.svd(dense, compute_uv=False)
    lam = np.linalg.eigvalsh(dense)
    diagonal = np.diag(dense)
    scale = np.sqrt(diagonal)
    sym_scaled = dense / scale[:, None] / scale[None, :]
    scaled_singular = np.linalg.svd(sym_scaled, compute_uv=False)
    abs_action = abs(a) @ abs(x)
    norm_den = np.linalg.norm(dense, ord=np.inf) * np.linalg.norm(x, ord=np.inf) + np.linalg.norm(b, ord=np.inf)
    component_den = abs_action + abs(b)
    component_ratios = [abs(float(r)) / d if d else (0 if not r else math.inf)
                        for r, d in zip(exact, component_den)]
    mapping = check_mapping(a, b, k, arrays, model, guard["reductions"][0])
    case = json.loads((path / "reservation.json").read_bytes())["case"]
    recommended = case.endswith("0") and event["decision"] == "REJECT_RAW" and precise["dyadic_above_binary64_limit"]
    report = {
        "case": case, "operands_sha256": digest(artifact), "guard_event": event,
        "native_norm": float(np.linalg.norm(native)), "native_ratio": native_ratio, **precise,
        "A_shape": list(a.shape), "A_nnz": a.nnz, "mapping": mapping,
        "rhs_l2": float(np.linalg.norm(b)), "x_inf": float(np.max(abs(x))), "abs_A_abs_x_l2": float(np.linalg.norm(abs_action)),
        "matrix_inf_norm": float(np.linalg.norm(dense, ord=np.inf)),
        "backward_eta_inf": float(max(map(abs, exact))) / norm_den,
        "backward_componentwise_max": max(component_ratios),
        "diagnostic_cond2": float(singular[0] / singular[-1]),
        "diagnostic_cond2_after_symmetric_diagonal_scaling": float(scaled_singular[0] / scaled_singular[-1]),
        "diagnostic_lambda_min": float(lam[0]), "diagnostic_lambda_max": float(lam[-1]),
        "diagonal_min": float(min(diagonal)), "diagonal_max": float(max(diagonal)),
        "full_K_relative_asymmetry_inf": float(np.linalg.norm((k - k.T).toarray(), ord=np.inf)
                                              / np.linalg.norm(k.toarray(), ord=np.inf)),
        "refinement_history": guard["refinement_history"],
        "recommend_opt_in_trial": recommended,
        "recommendation_basis": ("The stored candidate has a true defect above the native threshold. "
                                 "A bounded correction trial can test whether the existing update reduces it; "
                                 "the evaluation error may still prevent acceptance." if recommended else None),
        "algebraic_replays": {"native_csr": 1, "exact_dyadic": 1, "decimal100": 1},
        "native_fem_calls": 0, "linear_solves": 0,
        "accepted_mechanics": mechanics(path, model, arrays, k) if (path / "api_return.json").exists() else None,
    }
    np.savez_compressed(output / "residuals.npz", native=native,
                        dyadic_rounded=np.array(list(map(float, exact))),
                        evaluation_error_rounded=np.array(list(map(float, error))))
    (output / "diagnostic.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
