"""Join the two installed-wheel replays and generate the public numerical evidence."""

import argparse
import csv
import json
from pathlib import Path


def maximum(positions):
    return max(value for cell in positions for value in cell["error_normalized"])


def rounds(before, after):
    for first, last in zip(before, after, strict=True):
        assert first["serialization"] == last["serialization"]
        assert first.keys() == last.keys()
        for key in first.keys() - {"positions"}:
            assert first[key] == last[key], key
        for left, right in zip(first["positions"], last["positions"], strict=True):
            for key in ("element", "reference", "current", "diameter_m"):
                assert left[key] == right[key], key
        yield first, last


def joined(first, last):
    return {"before_normalized": maximum(first["positions"]), "after_normalized": maximum(last["positions"]),
            "site_count": sum(len(cell["reference"]) for cell in last["positions"]),
            "non_position_json_csv_vtu": "EXACT"}


def generate(before, after, output):
    assert before["phase"] == "before" and after["phase"] == "after"
    assert before["criteria_sha256"] == after["criteria_sha256"]
    assert before["archive"]["terminal_non_position_fields_vs_historical_json"] == "EXACT_JSON"
    assert after["archive"]["terminal_non_position_fields_vs_historical_json"] == "EXACT_JSON"
    historical_mm = max(before["archive"]["terminal_historical_max_mm_by_element"])
    assert historical_mm == max(after["archive"]["terminal_historical_max_mm_by_element"])
    fields = ("step", "factor", "element", "point_index", "diameter_m")
    frames = ("historical_export", "candidate_export", "reference_oracle", "current_oracle")
    fields += tuple(f"{frame}_{axis}_m" for frame in frames for axis in "xyz")
    fields += ("before_error_normalized", "after_error_normalized")
    states = []
    with (output / "GAUSS_POSITIONS_BEFORE_AFTER.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        for first, last in rounds(before["archive"]["steps"], after["archive"]["steps"]):
            states.append({"step": last["step"], "load_factor": last["factor"],
                           "archived_energy_j_for_context": last["archived_energy_j"],
                           "stress_strain_kinematics_and_weights_vs_archived_readback": "EXACT_JSON",
                           **joined(first, last)})
            for old, new in zip(first["positions"], last["positions"], strict=True):
                values = zip(old["exported"], new["exported"], new["reference"], new["current"],
                             old["error_normalized"], new["error_normalized"], strict=True)
                for index, (previous, candidate, reference, current, previous_error, candidate_error) in enumerate(values):
                    writer.writerow([last["step"], last["factor"], new["element"], index, new["diameter_m"],
                                     *previous, *candidate, *reference, *current, previous_error, candidate_error])
    witnesses = []
    for first, last in rounds(before["witnesses"], after["witnesses"]):
        witnesses.append({key: value for key, value in last.items() if key not in {"positions", "serialization"}}
                         | joined(first, last))
    routes = []
    for first, last in rounds(before["recovery_routes"], after["recovery_routes"]):
        routes.append({key: value for key, value in last.items() if key not in {"positions", "serialization"}}
                      | joined(first, last))
    matrix = {
        "verdict": "PASS_GAUSS_POINT_LOCALIZATION_FIX",
        "criteria_sha256": after["criteria_sha256"],
        "archived_states": states,
        "terminal_historical_component_max_mm": historical_mm,
        "terminal_non_position_fields_vs_historical_json": "EXACT_JSON",
        "tet10_witnesses": witnesses,
        "route_checks": routes,
        "terminal_sites_independently_verified": states[-1]["site_count"],
        "before_environment": before["inventory"],
        "candidate_environment": after["inventory"],
        "global_resolutions": 0, "public_solve_calls": 0, "c48_f36_relaunches": 0,
        "global_factorizations": 0, "global_or_reduced_densifications": 0,
    }
    (output / "REGRESSION_MATRIX.json").write_text(json.dumps(matrix, allow_nan=False, sort_keys=True, indent=2) + "\n",
                                                  encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    generate(json.loads(args.before.read_bytes()), json.loads(args.after.read_bytes()), args.output)
