"""Recalculate five L01 witness metrics from primary JSON without solver/comparator imports."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys


def review(case, model, data):
    e, nu, rho = 210e9, 0.3, 7800.0
    lame = e * nu / ((1 + nu) * (1 - 2 * nu))
    mu = e / (2 * (1 + nu))
    modulus, force = lame + 2 * mu, 1000.0
    stiffness, mass = modulus / 6, rho / 60
    omega = math.sqrt(stiffness / mass)
    result = {"status": data["status"], "run_verdict": data.get("run_verdict")}
    if case == "tet10_vertex":
        q = 10 * force / modulus
        rows = {r["node"]: r["dofs"] for r in data["displacements"]}
        points = data["element_results"][0]["integration_points"]
        if len(points) != 4:
            raise ValueError("four TET10 points required")
        stress_error, energy = 0.0, 0.0
        for point in points:
            factor = (4 * float(point["coordinates"][0]) - 1) * q
            expected = [modulus * factor, lame * factor, lame * factor, 0, 0, 0]
            stress, strain = point["stress"], point["strain"]
            if len(stress) != 6 or len(strain) != 6:
                raise ValueError("six field components required")
            stress_error = max(stress_error, *(abs(float(stress[i]) - expected[i]) / (modulus * q) for i in range(6)))
            energy += float(point["weight"]) * math.fsum(float(stress[i]) * float(strain[i]) for i in range(6)) / 2
        result.update(displacement_error=abs(float(rows[1]["UX"]) - q) / q, stress_error=stress_error,
                      reconstructed_energy_error=abs(energy - force * q / 2) / (force * q / 2))
        reactions = data["audit"]["equilibrium"]["reactions"]
        expected = {(r["node"], dof) for r in model["fixed_dofs"] for dof in r["dofs"]}
        keys = [(r["node"], r["dof"]) for r in reactions]
        if len(keys) != len(set(keys)) or set(keys) != expected:
            raise ValueError("unexpected TET10 reactions")
        forces = [[0.0, 0.0, 0.0] for _ in model["nodes"]]
        forces[1][0] = force
        for r in reactions:
            forces[r["node"]][("UX", "UY", "UZ").index(r["dof"])] += float(r["value"])
        total = [math.fsum(f[i] for f in forces) for i in range(3)]
        moments = [[x[1]*f[2]-x[2]*f[1], x[2]*f[0]-x[0]*f[2], x[0]*f[1]-x[1]*f[0]]
                   for x, f in zip(model["nodes"], forces)]
        result.update(force_error=math.hypot(*total)/force,
                      moment_error=math.hypot(*(math.fsum(row[i] for row in moments) for i in range(3)))/force,
                      free_residual_error=float(data["audit"]["equilibrium"]["free_residual_norm"])/force)
    elif case == "mitc4_membrane":
        rows = {r["node"]: r["dofs"] for r in data["displacements"]}
        targets = {(1, "UX"): 0.02, (2, "UX"): 0.02, (2, "UY"): -0.005, (3, "UY"): -0.005}
        result["displacement_error"] = max(abs(float(rows[n][d]) - v) / abs(v) for (n, d), v in targets.items())
        forces = [[0.0] * 3 for _ in model["nodes"]]
        couples = [[0.0] * 3 for _ in model["nodes"]]
        forces[1][0] = forces[2][0] = 1.0
        seen = set()
        for row in data["audit"]["equilibrium"]["reactions"]:
            key = row["node"], row["dof"]
            if key in seen:
                raise ValueError("duplicate reaction")
            seen.add(key)
            pos = ("UX", "UY", "UZ", "RX", "RY", "RZ").index(key[1]) % 3
            (forces if key[1].startswith("U") else couples)[key[0]][pos] += float(row["value"])
        if seen != {(r["node"], d) for r in model["fixed_dofs"] for d in r["dofs"]}:
            raise ValueError("missing reaction")
        net = [math.fsum(f[i] for f in forces) for i in range(3)]
        moments = [[x[1]*f[2]-x[2]*f[1]+c[0], x[2]*f[0]-x[0]*f[2]+c[1], x[0]*f[1]-x[1]*f[0]+c[2]]
                   for x, f, c in zip(model["nodes"], forces, couples)]
        result.update(force_error=math.hypot(*net)/2,
                      moment_error=math.hypot(*(math.fsum(row[i] for row in moments) for i in range(3)))/2,
                      free_residual_error=float(data["audit"]["equilibrium"]["free_residual_norm"])/2)
    elif case == "tet4_modal":
        mode = data["modes"][0]
        rows = {r["node"]: r["dofs"] for r in mode["shape"]}
        q, eig, freq = float(rows[1]["UX"]), float(mode["eigenvalue"]), float(mode["frequency_hz"])
        result.update(frequency_error=abs(freq - omega/(2*math.pi))/(omega/(2*math.pi)),
                      eigenvalue_error=abs(eig-omega**2)/omega**2,
                      mass_normalization_error=abs(mass*q*q-1),
                      residual_error=abs((stiffness-eig*mass)*q)/(stiffness*abs(q)))
    elif case == "tet4_modal_three":
        stiffnesses = [stiffness, mu/6, mu/6]
        expected = [stiffnesses[1]/mass, stiffnesses[2]/mass, stiffnesses[0]/mass]
        vectors, values, frequencies = [], [], []
        for mode in data["modes"]:
            rows = {r["node"]: r["dofs"] for r in mode["shape"]}
            vectors.append([float(rows[1][d]) for d in ("UX", "UY", "UZ")])
            values.append(float(mode["eigenvalue"]))
            frequencies.append(float(mode["frequency_hz"]))
        if len(vectors) != 3:
            raise ValueError("three modes required")
        result["frequency_and_eigenvalue_error"] = max(max(abs(values[i]-expected[i])/expected[i],
            abs(frequencies[i]-math.sqrt(expected[i])/(2*math.pi))/(math.sqrt(expected[i])/(2*math.pi))) for i in range(3))
        result["modal_residual_error"] = max(math.hypot(*((stiffnesses[j]-values[i]*mass)*vectors[i][j] for j in range(3))) /
            math.hypot(*(stiffnesses[j]*vectors[i][j] for j in range(3))) for i in range(3))
        result["mass_gram_error"] = max(abs(mass*sum(vectors[i][k]*vectors[j][k] for k in range(3))-float(i == j))
                                         for i in range(3) for j in range(3))
        result["doublet_projector_error"] = max(abs(mass*sum(vectors[k][i]*vectors[k][j] for k in (0, 1)) -
                                                     float(i == j and i != 0)) for i in range(3) for j in range(3))
    elif case == "tet4_newmark":
        history = data["solver"]["time_history"]
        if len(history) != 40:
            raise ValueError("forty Newmark steps required")
        dt, q0 = 2e-5, 1e-4
        if any(r["step"] != i or abs(float(r["time"]) - i*dt) > 1e-14 for i, r in enumerate(history, 1)):
            raise ValueError("unexpected Newmark step or time")
        theta, initial_energy = 2*math.atan(omega*dt/2), stiffness*q0*q0/2
        result["signed_displacement_error"] = max(abs(float(r["probes"]["vertex_ux"]["displacement"])-q0*math.cos(i*theta))/q0
                                                   for i, r in enumerate(history, 1))
        result["signed_velocity_error"] = max(abs(float(r["probes"]["vertex_ux"]["velocity"])+q0*omega*math.sin(i*theta))/(q0*omega)
                                               for i, r in enumerate(history, 1))
        result["total_energy_error"] = max(abs(float(r["total_energy"])-initial_energy)/initial_energy for r in history)
    else:
        raise ValueError("unknown case")
    return result


if __name__ == "__main__":
    name, model_path, result_path = sys.argv[1:]
    print(json.dumps(review(name, json.loads(Path(model_path).read_text(encoding="utf-8")),
                            json.loads(Path(result_path).read_text(encoding="utf-8"))), indent=2, allow_nan=False))
