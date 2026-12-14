"""Energy and infinitesimal kinematics sampled at all integration points."""

from decimal import Decimal as D
from solveur.experimental.j7_l1 import pair


def evaluate(blocks, displacement, family):
    energies = {"deviatoric": D(0), "volumetric": D(0), "xz_deviatoric": D(0)}
    max_gradient = D(0)
    max_rotation = D(0)
    max_linear = D(0)
    max_quadratic = D(0)
    force_closure = D(0)
    local_stationarity = D(0)
    field = []
    for indices, frame, internal in blocks:
        u = frame["T"] @ displacement[indices]
        mat = frame["material"]
        pair_force = pair.zeros(36)
        for brick_index, raw in enumerate(frame["raw"]):
            base_div = raw["div"] @ u
            if family in ("sri", "l1"):
                energies["volumetric"] += mat["bulk"] * raw["vol"] * base_div * base_div / D(2)
            if family == "l1":
                recovered = pair.recover(internal["bricks"][brick_index], mat, u)
                strains = recovered["strain"]
                pair_force += recovered["force"]
                local_stationarity = max(local_stationarity, pair.norm(recovered["stationarity"]))
            for point_index, q in enumerate(raw["pts"]):
                linear_voigt = q["B"] @ u
                strain = strains[point_index] if family == "l1" else linear_voigt
                dev_work = q["w"] * (strain @ mat["dev"] @ strain) / D(2)
                energies["deviatoric"] += dev_work
                energies["xz_deviatoric"] += q["w"] * mat["mu"] * strain[5] ** 2 / D(2)
                if family == "full":
                    trace = sum(strain[:3])
                    energies["volumetric"] += q["w"] * mat["bulk"] * trace * trace / D(2)
                grad = pair.zeros(3, 3)
                for i in range(12):
                    derivatives = (q["B"][0, 3 * i], q["B"][1, 3 * i + 1], q["B"][2, 3 * i + 2])
                    for component in range(3):
                        for axis in range(3):
                            grad[component, axis] += u[3 * i + component] * derivatives[axis]
                linear = (grad + grad.T) / D(2)
                rotation = (grad - grad.T) / D(2)
                quadratic = (grad.T @ grad) / D(2)
                max_gradient = max(max_gradient, pair.norm(grad))
                max_rotation = max(max_rotation, pair.norm(rotation) / D(2).sqrt())
                max_linear = max(max_linear, pair.norm(linear))
                max_quadratic = max(max_quadratic, pair.norm(quadratic))
                field.append([str(dev_work), str(q["w"]), str(pair.norm(linear)), str(pair.norm(quadratic))])
        if family == "l1":
            force_closure = max(force_closure, pair.norm(pair_force - internal["K"] @ u))
    return {
        "energy_J": {k: str(v) for k, v in energies.items()},
        "max_gradient_frobenius": str(max_gradient),
        "max_rotation_vector": str(max_rotation),
        "max_linear_strain_frobenius": str(max_linear),
        "max_quadratic_green_frobenius": str(max_quadratic),
        "ratio_max_quadratic_to_max_linear": str(max_quadratic / max_linear if max_linear else D(0)),
        "l1_recovered_force_closure_N": str(force_closure),
        "l1_stationarity_N": str(local_stationarity),
        "gauss_fields": field,
    }
