"""Pre-solve element checks for the L02-A2 experimental kernels."""

from decimal import Decimal as D, localcontext
import json
from pathlib import Path
import sys

import numpy as np

from threadpoolctl import threadpool_info
import solveur

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh import MESHES, build_mesh  # noqa: E402
from operators import pair_operator, rigid_fields  # noqa: E402
from solveur.experimental.j7_l1 import pair  # noqa: E402


def main(output):
    origin = Path(solveur.__file__).resolve()
    if not origin.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("unexpected product import origin")
    pools = [p for p in threadpool_info() if p.get("user_api") == "blas"]
    if not pools or any(p["num_threads"] != 1 for p in pools):
        raise ValueError("BLAS thread identity")
    report = []
    with localcontext() as ctx:
        ctx.prec = 80
        for shape in MESHES:
            mesh = build_mesh(*shape)
            coords = [mesh["coordinates"][i] for i in mesh["pairs"][0]]
            modes = rigid_fields(coords)
            for family in ("full", "sri", "l1"):
                operator, frame, internal = pair_operator(coords, family, mesh["young_Pa"], mesh["poisson"])
                norm_k = pair.norm(operator)
                rigid = max(pair.norm(operator @ mode) / (norm_k * pair.norm(mode)) for mode in modes)
                coords_dec = pair.matrix(coords)
                affine = pair.zeros(36)
                affine[::3] = coords_dec[:, 0] * D("0.0001")
                affine_energy = affine @ operator @ affine / D(2)
                elastic = pair.elastic(D(1000000), D(99) / D(200))
                volume = D(40) / D(shape[0]) / D(shape[1]) / D(25) / D(shape[2])
                analytic = elastic["full"][0, 0] * D("0.0001") ** 2 * volume / D(2)
                affine_relative = abs(affine_energy - analytic) / abs(analytic)
                if affine_relative > D("1e-45"):
                    raise ValueError(f"affine field failure {shape} {family}: {affine_relative}")
                matrix64 = np.asarray(operator, dtype=float)
                sv = np.linalg.svd(matrix64, compute_uv=False)
                tol = len(sv) * np.finfo(float).eps * sv[0]
                local_points = [point for brick in frame["raw"] for point in brick["pts"]]
                jacobians = [point["w"] for point in local_points]
                if min(jacobians) <= 0 or rigid > D("1e-50"):
                    raise ValueError(f"preflight rigid/Jacobian failure {shape} {family}: {rigid}")
                report.append(
                    {
                        "mesh": shape,
                        "family": family,
                        "minimum_gauss_jacobian": str(min(jacobians)),
                        "symmetry_norm": str(pair.norm(operator - operator.T)),
                        "rigid_relative_max": str(rigid),
                        "affine_energy": str(affine_energy),
                        "affine_energy_exact": str(analytic),
                        "affine_relative": str(affine_relative),
                        "floating_svd_rank": int(np.count_nonzero(sv > tol)),
                        "svd_threshold": tol,
                        "smallest_singular_values": sv[-8:].tolist(),
                        "l1_condensation_checked": internal is not None,
                    }
                )
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "l02_a1"))
    import microchecks

    microchecks.main(output.parent / "historical_counterexamples.json")
    output.write_text(
        json.dumps(
            {"elements": report, "global_solves": 0, "product_origin": str(origin), "blas_pools": pools}, indent=2
        )
        + "\n"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
