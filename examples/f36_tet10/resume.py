"""Restore the two archived HL05 states and optionally run one F36 increment."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

from qf_solver import load_model, save_result, solve_model
from solveur.core.nonlinear.checkpoint import NonlinearCheckpointSession
from solveur.core.nonlinear.compensated_transition import EXTENSION_OPTION, restore_transition, validate_request
from solveur.core.nonlinear.secant import secant_trial
from solveur.core.nonlinear.state import NonlinearState
from solveur.experimental.tet10_update import LOW
from solveur.io.nonlinear_checkpoint import NpzNonlinearCheckpointStore

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "resume"
START, TARGET = 1507, 1630


def prepare(output):
    sources = output / "inputs"
    sources.mkdir(parents=True)
    with ZipFile(INPUTS / "accepted-inputs.zip") as archive:
        for name in ("source-1472.json", "source-1507.json", "step-1472.npz", "step-1507.npz"):
            (sources / name).write_bytes(archive.read(name))

    model = load_model(INPUTS / "model.json")
    params = model.analysis.parameters
    params["restart_from"] = str(sources / params["restart_from"])
    params["checkpoint_path"] = str(output / "accepted.npz")
    request = params[EXTENSION_OPTION]
    request["predecessor_checkpoint_path"] = str(sources / request["predecessor_checkpoint_path"])
    for key in ("source_model", "predecessor_model"):
        request[key]["path"] = str(sources / request[key]["path"])

    denominator = params["load_increments"]
    if validate_request(params, request, denominator) != [TARGET]:
        raise ValueError("Unexpected transition target")
    session = NonlinearCheckpointSession.create(model, TARGET, NpzNonlinearCheckpointStore())
    dofs = model.dof_manager()
    fixed = np.unique([dofs.index(item.node, name) for item in model.fixed_dofs for name in item.dofs])
    accepted, prior = restore_transition(model, session, NonlinearState(np.zeros(dofs.ndof)), denominator, fixed)
    if np.count_nonzero(accepted.continuation_state[LOW]) != 10584:
        raise ValueError("Unexpected high/low checkpoint")
    trial, ratio = secant_trial(prior, accepted, TARGET / denominator, fixed)
    if not np.isclose(ratio, 123 / 35, rtol=0, atol=1e-13) or not np.any(trial.continuation_state[LOW]):
        raise ValueError("Unexpected compensated secant predictor")
    print(f"Verified F36 checkpoints 1472 and {START}; prepared step {TARGET}, secant ratio {ratio:.12g}")
    return model


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    model = prepare(output)
    result = solve_model(model)
    save_result(result, output / "result.json")
    diagnostics = result.solver
    with (HERE / "data/common-loads.csv").open(newline="", encoding="utf-8") as file:
        reference = next(row for row in csv.DictReader(file) if int(row["step"]) == TARGET)
    tip = float(np.mean(result.displacements[2::3][model.nodes[:, 0] == 1.0]))
    energy = float(diagnostics["strain_energy"])
    aster_energy = float(reference["energy_aster_hammer4_J"])
    checks = {
        "segment": diagnostics["segment_start_step"] == START and diagnostics["segment_end_step"] == TARGET,
        "continuation": diagnostics["continuation_status"] == "CONVERGED",
        "checkpoint": (output / f"accepted.step{TARGET:08d}.npz").is_file(),
        "residual": float(diagnostics["final_relative_residual"]) <= 1e-9,
        "positive_det_f": float(diagnostics["minimum_det_f"]) > 0,
        "low_word": np.count_nonzero(diagnostics[LOW]) == 10584,
        "aster_tip": abs(tip - float(reference["aster_tip_mean_m"])) <= 2e-6,
        "aster_energy": abs(energy - aster_energy) / aster_energy <= 3e-5,
    }
    print(json.dumps({"tip_uz_m": tip, "energy_J": energy, "checks": checks}, indent=2))
    return 0 if all(checks.values()) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, metavar="NEW_OUTPUT_DIR", help="Execute one physical FEM increment")
    args = parser.parse_args()
    if args.run is not None:
        return run(args.run.resolve())
    with TemporaryDirectory(prefix="qf-f36-resume-") as directory:
        prepare(Path(directory))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
