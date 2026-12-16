"""Compare signed native trajectories to one exact-discrete and two continuous readings."""
import math
import sys
from decimal import Decimal as D, localcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, csv_rows, read, save


def rms(values):
    return math.sqrt(math.fsum(x*x for x in values)/len(values))


def unwrap(value, previous):
    return previous + math.remainder(value-previous, 2*math.pi)


def relative(a, b):
    return abs(a-b)/abs(b)


def run(study, output):
    output.mkdir(parents=True, exist_ok=True)
    evidence = study / "evidence"
    truth = read(study / "ANALYTICAL_TRAJECTORIES.json")
    dual = read(study / "INDEPENDENT_TRAJECTORIES.json")
    cfg = read(study / "CRITERIA.json")
    cases = read(study / "CASES.json")
    provenance = read(study / "PROVENANCE.json")
    mass, stiffness, omega, u0, e0 = (float(truth[key]) for key in ("m_kg", "k_N_per_m", "omega_rad_s", "u0_m", "energy_J"))
    scale = (u0, u0*omega, u0*omega**2)
    force_scale = stiffness*u0
    f0 = float(truth["frequency_Hz"])
    histories, energies, residuals, summary, errors = [], [], [], [], []
    max_oracle_difference = 0.0
    for case in cases:
        tag, factor, n = case["case"], case["factor"], case["steps"]
        step_size = float(case["time_step"])
        is_archived = case["source"] == "archived"
        primary = evidence / ("L01_COARSE_RESULT.json" if is_archived else tag+"_RESULT.json")
        data = read(primary)
        audit, solver = data["audit"], data["solver"]
        assert data["status"] == "PASS" and data["analysis"] == "transient_dynamic" and data["method"] == "newmark"
        assert solver["step_count"] == n and solver["time_step"] == step_size
        assert solver["newmark_beta"] == 0.25 and solver["newmark_gamma"] == 0.5
        assert solver["rayleigh_alpha"] == solver["rayleigh_beta"] == 0.0 and solver["load_component_count"] == 0
        assert not solver["restart_used"] and not solver["history_is_partial"]
        assert audit["boundary"]["free_indices"] == [3] and audit["boundary"]["fixed_dof_count"] == 11
        mats = {row["name"]: row for row in audit["matrices"]}
        expected_eff = stiffness + (4/step_size**2)*mass
        assert mats["mass"]["shape"] == [12, 12] and mats["mass"]["diagonal_min"] == 130.0
        assert mats["damping"]["nnz"] == 0 and relative(mats["effective_stiffness"]["diagonal_min"], expected_eff) <= 1e-14
        assert len(solver["time_history"]) == len(solver["residual_history"]) == n
        archive_native_k = next(row["value"] for row in audit["element_audits"][0]["assembly_entries"]
                                if row["global_row"] == row["global_col"] == 3)
        native_k = archive_native_k
        native_m = mats["mass"]["diagonal_min"]
        if not is_archived:
            trace = read(evidence / (tag+"_TRACE.json"))
            assert trace["error"] is None and trace["solves"] == 1 and trace["prepared"]["free"] == [3]
            assert trace["prepared"]["M_ff_kg"] == native_m and trace["prepared"]["K_ff_N_m"] == native_k
            assert relative(trace["initial_acceleration"][0], -scale[2]) <= cfg["native_vs_discrete_scaled"]
            assert all(row["shape"] in ([1, 1], [12, 12]) for row in trace["conversions"])
        assert relative(native_k, stiffness) <= 1e-14 and relative(native_m, mass) <= 1e-14
        trajectory = truth["trajectories"][tag]
        ref, other = trajectory["rows"], dual["trajectories"][tag]
        fdisc = float(trajectory["frequency_disc_Hz"])
        assert len(ref) == len(other) == n + 1
        previous = 0.0
        rows, case_energy, case_residual = [], [], []
        native_name = "ARCHIVED_L01" if is_archived else "NEW_NATIVE"
        for k, (record, oracle, check, native_residual) in enumerate(zip(
                solver["time_history"], ref[1:], other[1:], solver["residual_history"], strict=True), 1):
            t = float(oracle["t"])
            assert k == record["step"] == oracle["step"] == check["step"]
            assert abs(record["time"] - t) <= cfg["time_absolute_s"]
            probe = record["probes"]["vertex_ux"]
            uv = [probe[key] for key in ("displacement", "velocity", "acceleration")]
            a_cont = [float(oracle["continuous"][key]) for key in ("u", "v", "a")]
            a_disc = [float(oracle["discrete"][key]) for key in ("u", "v", "a")]
            for j, key in enumerate(("u", "v", "a")):
                max_oracle_difference = max(max_oracle_difference, abs(check[key]-a_disc[j])/scale[j],
                                            abs(check["continuous_"+key]-a_cont[j])/scale[j])
            phase = unwrap(math.atan2(-uv[1]/scale[1], uv[0]/scale[0]), previous)
            previous = phase
            continuous_phase = float(oracle["continuous"]["phase"])
            discrete_phase = float(oracle["discrete"]["phase"])
            assert abs(phase-discrete_phase) <= cfg["native_vs_discrete_scaled"]
            scaled_cont = [(value-ref_value)/amplitude for value, ref_value, amplitude in zip(uv, a_cont, scale)]
            scaled_disc = [(value-ref_value)/amplitude for value, ref_value, amplitude in zip(uv, a_disc, scale)]
            Ec = 0.5*mass*uv[1]**2
            Ep = 0.5*stiffness*uv[0]**2
            energy_drift = (Ec+Ep-e0)/e0
            component_error = max(abs(Ec - record["kinetic_energy"]), abs(Ep-record["strain_energy"]))/e0
            assert relative(record["kinetic_energy"] + record["strain_energy"], record["total_energy"]) <= 1e-14
            assert abs(energy_drift - record["relative_energy_drift"]) <= 1e-14
            assert abs(native_residual-record["dynamic_residual_norm"]) == 0
            assert record["damping_power"] == 0.0
            with localcontext() as context:
                context.prec = 70
                exact_m, exact_k = D(truth["m_kg"]), D(truth["k_N_per_m"])
                inert, elast = exact_m * D(uv[2]), exact_k * D(uv[0])
                exact_r = inert + elast
                relative_forces = abs(exact_r) / (abs(inert)+abs(elast)) if inert or elast else D(0)
            r_replay = abs(native_m*uv[2]+native_k*uv[0])
            assert abs(r_replay-native_residual)/force_scale <= 1e-14
            assert native_residual / max(abs(native_m*uv[2]), abs(native_k*uv[0]), 1e-300) <= cfg["native_step_relative_guard"]
            common = k % factor == 0
            amplitude = math.hypot(uv[0]/scale[0],uv[1]/scale[1])
            rows.append(dict(grid=tag, source=native_name, step=k, common_grid=int(common), time_s=t,
                time_native_s=record["time"], u_native_m=uv[0], v_native_m_s=uv[1], a_native_m_s2=uv[2],
                u_continuous_m=a_cont[0], v_continuous_m_s=a_cont[1], a_continuous_m_s2=a_cont[2],
                u_discrete_m=a_disc[0], v_discrete_m_s=a_disc[1], a_discrete_m_s2=a_disc[2],
                u_scaled_cont=scaled_cont[0],v_scaled_cont=scaled_cont[1],a_scaled_cont=scaled_cont[2],
                u_scaled_disc=scaled_disc[0],v_scaled_disc=scaled_disc[1],a_scaled_disc=scaled_disc[2],
                absolute_displacement_m=abs(uv[0]), amplitude_state_relative=amplitude,
                phase_native_rad=phase, phase_continuous_rad=continuous_phase, phase_discrete_rad=discrete_phase,
                phase_continuous_error_rad=phase-continuous_phase, phase_discrete_error_rad=phase-discrete_phase))
            case_energy.append(dict(grid=tag, step=k, time_s=t, kinetic_native_J=record["kinetic_energy"],
                potential_native_J=record["strain_energy"], total_native_J=record["total_energy"], kinetic_replayed_J=Ec,
                potential_replayed_J=Ep, total_replayed_J=Ec+Ep, kinetic_continuous_J=float(oracle["continuous"]["kinetic"]),
                potential_continuous_J=float(oracle["continuous"]["potential"]), kinetic_discrete_J=float(oracle["discrete"]["kinetic"]),
                potential_discrete_J=float(oracle["discrete"]["potential"]), drift_native=record["relative_energy_drift"],
                drift_replayed=energy_drift, component_error_scaled=component_error))
            case_residual.append(dict(grid=tag, step=k, time_s=t, residual_native_N=native_residual,
                residual_native_algebra_replay_N=r_replay, residual_signed_independent_N=str(exact_r),
                residual_independent_N=float(abs(exact_r)), native_force_scale=native_residual/force_scale,
                native_guard_relative_replayed=native_residual / max(abs(native_m*uv[2]), abs(native_k*uv[0]), 1e-300),
                independent_force_scale=float(abs(exact_r))/force_scale, independent_backward=float(relative_forces)))
        assert all(abs(state) <= 1e-16 for component in ("displacements", "velocities", "accelerations")
                   for row in data[component] if row["node"] != 1
                   for state in row["dofs"].values())
        common_rows = [row for row in rows if row["common_grid"]]
        assert [row["step"]//factor for row in common_rows] == list(range(1, 41))
        frequency = math.fsum(row["time_s"]*row["phase_native_rad"] for row in common_rows) / (
            2*math.pi*math.fsum(row["time_s"]**2 for row in common_rows))
        metrics = {f"rms_{key}": rms([row[key+"_scaled_cont"] for row in common_rows]) for key in "uva"}
        metrics["rms_phase"] = rms([row["phase_continuous_error_rad"] for row in common_rows])
        metrics["relative_frequency_error"] = relative(frequency, f0)
        error_discrete = max(abs(row[key+"_scaled_disc"]) for row in rows for key in "uva")
        phase_discrete_error = max(abs(row["phase_discrete_error_rad"]) for row in rows)
        energy_error = max(abs(row["drift_replayed"]) for row in case_energy)
        energy_components = max(abs(row["component_error_scaled"]) for row in case_energy)
        indres = max(row["independent_force_scale"] for row in case_residual)
        native_guard = max(row["native_guard_relative_replayed"] for row in case_residual)
        assert error_discrete <= cfg["native_vs_discrete_scaled"]
        assert relative(frequency, fdisc) <= cfg["numeric_frequency_relative_to_discrete"]
        assert max(energy_error, energy_components) <= cfg["energy_scale_relative"]
        assert indres <= cfg["residual_force_scale"]
        terminal = audit["equilibrium"]["free_residual_norm"]
        assert terminal == case_residual[-1]["residual_native_N"]
        summary.append(dict(case=tag, time_step_s=step_size, steps=n, source=native_name, status=data["status"],
            run_verdict=data["run_verdict"], qualification=data["qualification_summary"], common_samples=len(common_rows),
            coarse_source_sha=provenance["archive_commit"] if is_archived else provenance["baseline"], frequency_native_Hz=frequency,
            frequency_continuous_Hz=f0, frequency_discrete_Hz=fdisc, frequency_relative_to_discrete=relative(frequency, fdisc),
            phase_terminal_continuous_error_rad=rows[-1]["phase_continuous_error_rad"], max_discrete_scaled=error_discrete,
            max_discrete_phase_error_rad=phase_discrete_error, max_amplitude_defect=
            max(abs(row["amplitude_state_relative"]-1) for row in rows), max_energy_drift=energy_error,
            max_energy_components_error=energy_components, max_independent_residual_force_scale=indres,
            max_native_step_guard_relative=native_guard, terminal_audit_residual_N=terminal,
            terminal_audit_comparison="ABOVE_1E-8" if terminal > cfg["native_terminal_audit_pass"] else "AT_OR_BELOW_1E-8",
            native_linear_max_relative_residual=solver["linear_execution"]["max_relative_residual_norm"],
            native_effective_factorization_count=solver["effective_factorization_count"],
            native_effective_factorization_solve_count=solver["effective_factorization_solve_count"], **metrics))
        histories.extend(rows)
        energies.extend(case_energy)
        residuals.extend(case_residual)
        errors.append(metrics)
    assert max_oracle_difference <= cfg["oracle_agreement_scaled"]
    orders = []
    for i, (low, high) in enumerate(zip(errors[:-1], errors[1:], strict=True)):
        for field in cfg["observed_order_required"]:
            p = math.log2(low[field]/high[field])
            assert cfg["order_min"] <= p <= cfg["order_max"], (field, p)
            orders.append(dict(coarse=cases[i]["case"], refined=cases[i+1]["case"], metric=field,
                               coarse_error=low[field], fine_error=high[field], observed_order=p))
    csv_rows(output / "TIME_HISTORIES.csv", histories)
    csv_rows(output / "ENERGY_BALANCE.csv", energies)
    csv_rows(output / "DYNAMIC_RESIDUALS.csv", residuals)
    csv_rows(output / "CONVERGENCE_ORDERS.csv", orders)
    csv_rows(output / "COMMON_TIMES.csv", [row for row in histories if row["common_grid"]])
    save(output / "RESULTS.json", dict(
        verdict="PASS_BOUNDED_TEMPORAL_CONVERGENCE", baseline=provenance["baseline"], archived_calls=1, new_calls=3,
        independent_oracle_max_scaled_error=max_oracle_difference, cases=summary, orders=orders,
        authenticated_restart_warning_context=provenance["restart_warnings_preserved"],
        scope="One unforced TET4 with one free DOF, four steps, common 0.8 ms horizon; Newmark average acceleration.",
    ))
    print("PASS_BOUNDED_TEMPORAL_CONVERGENCE")


if __name__ == "__main__":
    run(HERE, Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
