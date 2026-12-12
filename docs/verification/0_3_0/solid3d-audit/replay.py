"""Read and compare archived 3D-solid evidence, without importing the solver."""

import argparse
from hashlib import file_digest, sha256
import json
from math import isclose
from pathlib import Path


HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(measured, archived):
    return isclose(measured, archived, rel_tol=1e-12, abs_tol=0.0)


def verify_files(root, entries):
    root = root.resolve()
    for relative, expected in entries.items():
        path = (root / relative).resolve()
        require(path.is_relative_to(root), f"Path outside archive: {relative}")
        with path.open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        require(actual == expected, f"SHA-256 mismatch: {path}")


def compare_vv3d(case):
    reference = case["reference_energy_J"]
    relative = abs(case["archived_energy_J"] - reference) / reference
    require(close(relative, case["recalculated_relative_error"]), "VV3D energy extract mismatch")
    require(relative > case["historical_limit"], "VV3D TET4-L3 failure changed")
    print(f"VV3D TET4-L3 archived scalar energy: FAIL ({relative:.12g} > {case['historical_limit']})")


def compare_r4(c1, r4):
    import numpy as np

    fixed = set(r4["fixed_dofs"])
    rows = c1["dofs"]
    require([row[0] for row in rows] == list(range(60)), "C1 DOF IDs or order changed")
    require({i for i, support, _, _ in rows if support == "fixed"} == fixed, "C1/R4 supports differ")
    failed = [i for i, _, u, target in rows if abs(u - target) > c1["atol_m"] + c1["rtol"] * abs(target)]
    require(failed == c1["expected_failed_dofs"] and len(failed) == 32, "C1 DOF failure set changed")
    require(not fixed.intersection(failed), "C1 failure on a constrained DOF")
    require(all(abs(u - row[3]) <= c1["atol_m"] + c1["rtol"] * abs(row[3])
                for u, row in zip(r4["u_m"], rows, strict=True)), "R4 archived affine displacement changed")

    coordinates = np.asarray(r4["coordinates_m"], dtype=np.float64)
    loads = np.asarray(r4["load_N"], dtype=np.float64).reshape(20, 3)
    reactions = np.zeros(60, dtype=np.float64)
    require({index for index, _ in r4["reactions"]} == fixed, "R4 reaction support changed")
    for index, value in r4["reactions"]:
        reactions[index] = value
    reactions = reactions.reshape(20, 3)

    def balance_ratio(left, right):
        return np.linalg.norm(left + right) / max(np.linalg.norm(left), np.linalg.norm(right), 1.0)

    force_ratio = balance_ratio(loads.sum(axis=0), reactions.sum(axis=0))
    moment_ratio = balance_ratio(np.cross(coordinates, loads).sum(axis=0),
                                 np.cross(coordinates, reactions).sum(axis=0))
    require(close(force_ratio, r4["archived_force_ratio"]), "R4 archive force ratio changed")
    require(close(moment_ratio, r4["archived_moment_ratio"]), "R4 archive moment ratio changed")
    require(force_ratio <= r4["force_limit"] and moment_ratio > r4["moment_limit"],
            "R4 archive equilibrium verdict changed")
    print("C1 archived affine displacement: FAIL on 32 free DOFs", *failed)
    print(f"R4 archived equilibrium: force PASS ({force_ratio:.12g}), moment FAIL ({moment_ratio:.12g})")


def compare_c48_summary(case):
    require(case["original_campaign_status"] == "INITIAL_WRITER_FAIL_PRESERVED_NO_RETRY",
            "C48 capture incident changed")
    require(case["terminal_free_residual_N"] < case["terminal_free_residual_limit_N"],
            "C48 terminal residual limit exceeded")
    energy = case["terminal_energy"]
    require(abs(energy["offline_v8"] - energy["archive_journal"]) <= energy["original_limit_J"],
            "C48 terminal energy limit exceeded")
    cauchy = case["terminal_cauchy"]
    require((cauchy["outside_components"], cauchy["outside_points"]) == (768, 424), "C48 archived counts changed")
    print("C48 terminal archived reduction: 768/580608 Cauchy components outside limit at 424 sites")


def compare_c48_primaries(capture, reference, case):
    import numpy as np

    for step in (1, 12):
        with np.load(capture / f"imposed-state-{step:04d}.npz", allow_pickle=False) as fields:
            residual = fields["f_internal_N"] - fields["f_external_N"]
            require(np.array_equal(residual, fields["residual_N"]), f"C48 p{step} residual vector changed")
            mask = fields["free_dof_mask"].reshape(-1)
            require(np.count_nonzero(mask) == 23328, f"C48 p{step} free DOF count changed")
            norm = np.linalg.norm(residual.reshape(-1)[mask])
        previous = case["observations_at_imposed_displacement"][str(step)]
        require(close(norm, previous["free_residual_l2_N_from_saved_vector"]), f"C48 p{step} norm changed")
        require(norm <= previous["historical_tol_N"], f"C48 p{step} residual limit exceeded")
        print(f"C48 step {step}, imposed-state free residual: {norm:.12g} N")

    with np.load(capture / "site-observables-step-0471.npz", allow_pickle=False) as fields, \
            np.load(reference / "state-0471.npz", allow_pickle=False) as archived:
        sites = fields["q_coordinates_m"]
        cell_ids = archived["cell_qf_id"]
        order = np.argsort(cell_ids)
        require(np.array_equal(cell_ids[order], np.arange(4608)), "C48 cell IDs differ from wheel order")
        coordinates = archived["q_coordinates"][order]
        require(sites.shape == coordinates.shape == (4608, 14, 3), "C48 Gauss site shape changed")
        # Shared sites can have identical coordinates in different cells.
        distances = np.max(np.abs(sites[:, :, None, :] - coordinates[:, None, :, :]), axis=-1)
        qindices = np.argmin(distances, axis=-1)
        require(np.all(np.sort(qindices, axis=1) == np.arange(14)), "C48 within-cell matching is not one to one")
        require(np.max(np.min(distances, axis=-1)) <= 2e-12, "C48 coordinate tolerance exceeded")
        stress = fields["cauchy_stress_Pa"].reshape(-1, 3, 3)
        reference_stress = archived["sigma"][order[:, None], qindices].reshape(-1, 3, 3)
        outside = np.abs(stress - reference_stress) > 1e-4 + 1e-10 * np.abs(reference_stress)
        np.testing.assert_equal(np.count_nonzero(outside), case["terminal_cauchy"]["outside_components"])
        np.testing.assert_equal(np.count_nonzero(np.any(outside, axis=(1, 2))), case["terminal_cauchy"]["outside_points"])
        energy = 0.5 * np.einsum("eqij,eqij,eq->", fields["green_lagrange_strain"],
                                 fields["second_piola_stress_Pa"], fields["physical_weight_m3"])
        require(close(energy, case["terminal_energy"]["offline_v8"]), "C48 terminal energy from primary changed")
    print("C48 terminal Cauchy count and energy verified from the sealed NPZ arrays")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("audit", "r4", "c1", "vv3d", "c48", "dolfinx"):
        parser.add_argument(f"--{label}", type=Path, help=f"verify the named external archive at this root ({label})")
    args = parser.parse_args()

    sums = dict(line.split("  ", 1)[::-1] for line in (HERE / "SHA256SUMS.txt").read_text().splitlines())
    # Git may convert CRLF on Windows. The publication manifest binds canonical LF text;
    # external captures, installed wheels and historical JSON are checked byte for byte.
    for name in ("evidence.json", "portees.md"):
        data = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
        require(sha256(data).hexdigest() == sums[name], f"Publication SHA-256 mismatch: {name}")
    evidence = json.loads((HERE / "evidence.json").read_bytes())
    require(evidence["schema"] == "qf-solid3d-audit-public-extract-v1", "Unknown audit extract schema")
    for label, entries in evidence["external_sha256"].items():
        root = getattr(args, label)
        if root is not None:
            verify_files(root, entries)
            print(f"External archive {label}: {len(entries)} hashes verified")
    compare_vv3d(evidence["vv3d_tet4_l3"])
    compare_r4(evidence["r4_c1"], evidence["r4"])
    compare_c48_summary(evidence["c48"])
    if args.c48 is not None and args.dolfinx is not None:
        compare_c48_primaries(args.c48, args.dolfinx, evidence["c48"])


if __name__ == "__main__":
    main()
