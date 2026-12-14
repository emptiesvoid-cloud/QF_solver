"""One common research solve. The installed public API is not invoked."""

from decimal import Decimal as D, localcontext
import json
from pathlib import Path
import sys
import time
import solveur

import numpy as np
from scipy.linalg import lu_factor, lu_solve
from scipy.sparse import csr_matrix
from threadpoolctl import threadpool_info

from fields import evaluate
from mesh import MESHES, build_mesh
from operators import decimal_fraction, pair_operator
from solveur.experimental.j7_l1 import pair


def number(value):
    return D.from_float(float(value))


def norm(values):
    return pair.norm(np.asarray(values, dtype=object))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main(family, shape_index, output):
    origin = Path(solveur.__file__).resolve()
    if not origin.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("unexpected product import origin")
    started = time.monotonic()
    shape = MESHES[int(shape_index)]
    if family not in ("full", "sri", "l1"):
        raise ValueError("unregistered family")
    pools = [p for p in threadpool_info() if p.get("user_api") == "blas"]
    if not pools or any(pool["num_threads"] != 1 for pool in pools):
        raise ValueError("BLAS thread identity")
    with localcontext() as context:
        context.prec = 80
        mesh = build_mesh(*shape)
        model_record = {
            "mesh": list(shape),
            "coordinates_exact": [[str(v) for v in node] for node in mesh["coordinates"]],
            "cells": [list(cell) for cell in mesh["cells"]],
            "pairs": [list(nodes) for nodes in mesh["pairs"]],
            "tip_node_weights": [[node, str(weight)] for node, weight in mesh["tip"]],
            "fixed_nodes": mesh["fixed"],
            "total_force_N": str(mesh["total_force_N"]),
            "young_Pa": str(mesh["young_Pa"]),
            "poisson": str(mesh["poisson"]),
        }
        write(output / "model.json", model_record)
        n = len(mesh["coordinates"]) * 3
        fixed = {3 * node + j for node in mesh["fixed"] for j in range(3)}
        free = np.array([i for i in range(n) if i not in fixed], dtype=int)
        force = pair.zeros(n)
        for node, weight in mesh["tip"]:
            force[3 * node + 2] = decimal_fraction(mesh["total_force_N"] * weight)
        stiffness = pair.zeros(n, n)
        blocks = []
        build_start = time.monotonic()
        for nodes in mesh["pairs"]:
            indices = np.array([3 * node + axis for node in nodes for axis in range(3)])
            coordinates = [mesh["coordinates"][node] for node in nodes]
            operator, frame, internal = pair_operator(coordinates, family, mesh["young_Pa"], mesh["poisson"])
            stiffness[np.ix_(indices, indices)] += operator
            blocks.append((indices, frame, internal))
        assembly_seconds = time.monotonic() - build_start
        reduced = stiffness[np.ix_(free, free)]
        rhs = force[free]
        if not np.array_equal(reduced, reduced.T):
            raise ValueError("non-symmetric reduced matrix")
        solve_start = time.monotonic()
        rounded = np.asarray(reduced, dtype=float)
        eigenvalues = np.linalg.eigvalsh(rounded)
        singular = np.linalg.svd(rounded, compute_uv=False)
        factors = lu_factor(rounded)
        solution = pair.zeros(len(free))
        history = []
        for update in range(9):
            residual = rhs - reduced @ solution
            ratio = norm(residual) / norm(rhs) if norm(rhs) else (D(0) if not norm(residual) else D("Infinity"))
            history.append(str(ratio))
            if ratio <= D("1e-12") or update == 8:
                break
            correction = lu_solve(factors, np.asarray(residual, dtype=float))
            solution += np.array([number(value) for value in correction], dtype=object)
        solve_seconds = time.monotonic() - solve_start
        displacement = pair.zeros(n)
        displacement[free] = solution
        post_start = time.monotonic()
        action = stiffness @ displacement
        residual = action - force
        force_norm = norm(force)
        force_sum = pair.zeros(3)
        moment = pair.zeros(3)
        for node, coordinates in enumerate(mesh["coordinates"]):
            position = np.array([decimal_fraction(value) for value in coordinates], dtype=object)
            net = np.array(
                [force[3 * node + j] + (residual[3 * node + j] if 3 * node + j in fixed else D(0)) for j in range(3)]
            )
            force_sum += net
            moment += pair.cross(position, net)
        external = displacement @ force
        internal_work = displacement @ action
        energy_error = abs(internal_work - external) / D(2)
        energy_scale = abs(external) / D(2)
        residual_norm = norm(residual[free])
        force_error, moment_error = norm(force_sum), norm(moment)
        moment_scale = D(20) * force_norm
        readout = sum((decimal_fraction(weight) * displacement[3 * node + 2] for node, weight in mesh["tip"]), D(0))
        hi = np.asarray(displacement, dtype=float)
        lo = np.asarray(displacement - np.array([number(x) for x in hi], dtype=object), dtype=float)
        reduced_hi = hi[free]
        product = csr_matrix(rounded) @ reduced_hi
        raw_norm = np.linalg.norm(product - np.asarray(rhs, dtype=float))
        raw_reference = max(np.linalg.norm(product), np.linalg.norm(np.asarray(rhs, dtype=float)))
        native_ratio = raw_norm / raw_reference if raw_reference else (0 if raw_norm == 0 else float("inf"))
        exact_rhs = np.array([number(x) for x in np.asarray(rhs, dtype=float)], dtype=object)
        rounded_matrix = np.array([[number(x) for x in row] for row in rounded], dtype=object)
        exact_hi = np.array([number(x) for x in reduced_hi], dtype=object)
        exact_product = rounded_matrix @ exact_hi
        exact_denominator = max(norm(exact_product), norm(exact_rhs))
        rounded_ratio = norm(exact_product - exact_rhs) / exact_denominator if exact_denominator else D(0)
        fields = evaluate(blocks, displacement, family)
        post_seconds = time.monotonic() - post_start
        primary = {
            "family": family,
            "mesh": shape,
            "status": "RETURNED_EXPERIMENTAL" if ratio <= D("1e-12") else "RESIDUAL_LIMIT",
            "global_solves": 1,
            "factorizations": 1,
            "updates": len(history) - 1,
            "history": history,
            "weighted_uz_m": str(readout),
            "compliance_Nm": str(external),
            "full_work_Nm": str(internal_work),
            "native_csr_ratio": float(native_ratio),
            "rounded_binary64_ratio": str(rounded_ratio),
            "precision_digits": 80,
            "max_displacement_m": str(max(abs(value) for value in displacement)),
            "free_dofs": len(free),
            "matrix_eigenvalue_min_64": float(eigenvalues[0]),
            "matrix_condition2_64": float(singular[0] / singular[-1]),
            "balances": {
                "energy": [str(energy_error), str(energy_scale)],
                "free_residual": [str(residual_norm), str(force_norm)],
                "force": [str(force_error), str(force_norm)],
                "moment": [str(moment_error), str(moment_scale)],
            },
            "times_seconds": {
                "assembly": assembly_seconds,
                "solve_and_stability": solve_seconds,
                "postprocess": post_seconds,
                "total": time.monotonic() - started,
            },
            "product_origin": str(origin),
            "blas_pools": pools,
            "fields": fields,
            "displacement_decimal": [str(value) for value in displacement],
        }
        np.savez_compressed(
            output / "state.npz",
            displacement_hi=hi,
            displacement_lo=lo,
            free=free,
            matrix64=rounded,
            rhs64=np.asarray(rhs, dtype=float),
        )
        write(output / "result.json", primary)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
