"""Replay the J23 archived histories and generate the public CSVs and probe figure."""

import argparse
import csv
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from research.j23.code_aster.validate import validate
from research.j23.transient_flexure_reference import compare_external_history as j23

REACTIONS = j23.FORCE_COLUMNS + j23.MOMENT_COLUMNS


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_metrics(actual, expected, label):
    """Allow only rounding differences in numerical reductions across runtimes."""
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), f"{label}: different keys")
        for key in expected:
            verify_metrics(actual[key], expected[key], f"{label}.{key}")
    elif isinstance(expected, list):
        require(len(actual) == len(expected), f"{label}: different lengths")
        for index, (left, right) in enumerate(zip(actual, expected, strict=True)):
            verify_metrics(left, right, f"{label}[{index}]")
    elif isinstance(expected, float):
        require(math.isclose(actual, expected, rel_tol=1e-10, abs_tol=0), f"{label}: {actual} != {expected}")
    else:
        require(actual == expected, f"{label}: {actual} != {expected}")


def unpack_evidence(destination):
    data = HERE / "data"
    provenance = read_json(data / "provenance.json")
    archive = data / "tentative-002.zip"
    require(sha256(archive.read_bytes()) == provenance["archive_sha256"], "Evidence archive SHA-256 mismatch")
    with ZipFile(archive) as bundle:
        members = provenance["archive_members_sha256"]
        require(sorted(bundle.namelist()) == sorted(members), "Unexpected or missing evidence archive member")
        for name, expected in members.items():
            relative = PurePosixPath(name)
            require(not relative.is_absolute() and ".." not in relative.parts and "\\" not in name
                    and ":" not in name, f"Unsafe archive path: {name}")
            content = bundle.read(name)
            require(sha256(content) == expected, f"{name}: SHA-256 mismatch")
            path = destination.joinpath(*relative.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)

    case = destination / "case"
    attempt = destination / "attempt-002"
    ledger = read_json(attempt / "attempt.json")
    execution = read_json(attempt / "execution-manifest.json")
    origin = read_json(attempt / "native/native-origin.json")
    require(ledger["scope"] == provenance["scope"] and ledger["status"] == "CONSUMED"
            and not ledger["retry_allowed"] and ledger["exit_code"] == 0, "Invalid attempt receipt")
    require(ledger["manifest_sha256"] == sha256((attempt / "execution-manifest.json").read_bytes()),
            "Attempt manifest SHA-256 mismatch")
    require(execution["image"] == provenance["image"] and execution["candidate_sha"] == provenance["launcher_revision"],
            "Unexpected solver or launcher identity")
    require(execution["case_manifest_sha256"] == origin["input_manifest_sha256"]
            == sha256((case / "manifest.json").read_bytes()) and origin["sample_origin"] == "DYNA_VIBRA",
            "Native origin or frozen model mismatch")
    return case, attempt


def qf_wrench(path):
    rows = j23.read_rows(path)
    times = j23._read_times(rows, "QF reaction checkpoints")
    require(len(times) == 101 and times[-2] == times[-1] == j23.REACTION_TIMES_S[-1]
            and all(values[-2] == values[-1] for values in rows.values()),
            "The historical QF archive requires one identical final repeat")
    j23._check_grid(times[:-1], j23.REACTION_TIMES_S, j23.QF_TIME_ATOL_S, "QF reaction checkpoints")
    return times[:-1], np.column_stack([rows[f"qf_{name}"][:-1] for name in REACTIONS])


def reaction_maxima(times, qf, aster, issued):
    for i, (name, unit) in enumerate(zip(("Fx", "Fy", "Fz", "Mx", "My", "Mz"),
                                        ("N", "N", "N", "N*m", "N*m", "N*m"), strict=True)):
        delta = aster[:, i] - qf[:, i]
        scale = float(np.max(np.abs(qf[:, i])))
        rms = float(np.sqrt(np.mean(delta**2)))
        max_abs = float(np.max(np.abs(delta)))
        indices = np.flatnonzero(np.abs(delta) == max_abs)
        summary = {
            "qf_peak_abs": scale, "rms": rms, "max_abs": max_abs,
            "rms_relative": rms / scale if scale else "NON_CALCULABLE",
            "max_relative": max_abs / scale if scale else "NON_CALCULABLE",
            "maxima": [
                dict(time_s=float(times[j]), qf=float(qf[j, i]), code_aster=float(aster[j, i]), delta=float(delta[j]))
                for j in indices
            ],
        }
        archived = {key: value for key, value in issued[name].items() if key != "unit"}
        verify_metrics(summary, archived, f"attempt 002 {name}")
        for maximum in summary["maxima"]:
            yield [name, unit, scale, rms, max_abs, summary["rms_relative"], summary["max_relative"],
                   f"{maximum['time_s']:.4f}", maximum["qf"], maximum["code_aster"], maximum["delta"]]


def write_csv(path, columns, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def plot_probes(path, times, qf, aster):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(10, 5.8), sharex=True, constrained_layout=True)
    time_ms = times * 1000
    for i, title in enumerate(("Mi-portée · N113", "Extrémité · N117")):
        response, difference = axes[:, i]
        response.plot(time_ms, qf[:, i] * 1e6, color="#143e68", lw=1.5, label="QF")
        response.plot(time_ms, aster[:, i] * 1e6, "--", color="#a94b19", lw=1, label="Code_Aster")
        response.set(title=title, ylabel="UZ (µm)")
        response.legend(loc="lower left")
        difference.plot(time_ms, (aster[:, i] - qf[:, i]) * 1e12, color="#306b4b", lw=1)
        difference.axhline(0, color="0.5", lw=0.6)
        difference.set(xlabel="Temps physique (ms)", ylabel="Écart Aster − QF (pm)")
        for ax in (response, difference):
            ax.grid(alpha=0.2)
            ax.set_xlim(0, 80)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def replay(output):
    with tempfile.TemporaryDirectory() as working:
        work = Path(working)
        case, attempt = unpack_evidence(work)
        metrics = validate(case, attempt / "native", work / "comparison.json")
        verify_metrics(metrics, read_json(attempt / "comparison.json"), "attempt 002")
        support = metrics["support_reactions"]
        require(metrics["sample_count"] == 800 and support["sample_count"] == 100
                and metrics["status"] == "DESCRIPTIVE_EXTERNAL_COMPARISON" and metrics["abaqus_j23"] == "NOT_RUN",
                "Unexpected coverage or comparison status")
        require(support["history"]["columns"] == ["time_s", *REACTIONS], "Invalid wrench columns")
        history = np.asarray(support["history"]["samples"])
        require(history.shape == (100, 7) and np.isfinite(history).all(), "Incomplete Code_Aster wrench")
        j23._check_grid(history[:, 0], j23.REACTION_TIMES_S, j23.QF_TIME_ATOL_S, "Code_Aster reaction checkpoints")
        site = case / "qf/site_assets"
        recorded_times, qf = qf_wrench(site / "qf_support_reaction_checkpoints.csv")
        aster = history[:, 1:]
        issued = read_json(attempt / "reaction-postprocessing.json")
        verify_metrics(support["components"], issued["vector_metrics"], "vector metrics")
        maxima = list(reaction_maxima(j23.REACTION_TIMES_S, qf, aster, issued["components"]))

        qf_uz = j23.read_rows(site / "qf_euler_bernoulli_probe_histories.csv")
        aster_uz = j23.read_rows(attempt / "native/native-uz.csv")
        positive = aster_uz["time_s"] > 0
        qf_u = np.column_stack([qf_uz[f"qf_{probe}_uz_m"][1:] for probe in j23.PROBES])
        aster_u = np.column_stack([aster_uz[f"{probe}_uz_m"][positive] for probe in j23.PROBES])
        output.mkdir(parents=True, exist_ok=False)
        write_csv(output / "sondes-uz.csv",
                  ["time_s", "qf_time_s", "aster_time_s", "qf_midspan_uz_m", "qf_tip_uz_m",
                   "aster_midspan_uz_m", "aster_tip_uz_m", "delta_midspan_uz_m", "delta_tip_uz_m"],
                  ([f"{t:.4f}", qt, at, *q, *a, *(a - q)] for t, qt, at, q, a in
                   zip(j23.DISPLACEMENT_TIMES_S, qf_uz["time_s"][1:], aster_uz["time_s"][positive],
                       qf_u, aster_u, strict=True)))
        write_csv(output / "torseurs.csv", ["time_s", "qf_time_s", "aster_time_s",
                  *(f"{prefix}_{name}" for prefix in ("qf", "aster", "delta") for name in REACTIONS)],
                  ([f"{t:.4f}", qt, at, *q, *a, *(a - q)] for t, qt, at, q, a in
                   zip(j23.REACTION_TIMES_S, recorded_times, history[:, 0], qf, aster, strict=True)))
        write_csv(output / "maxima.csv", ["component", "unit", "qf_peak_abs", "rms_delta", "max_abs_delta",
                  "rms_relative", "max_relative", "time_s", "qf", "code_aster", "delta"], maxima)
        plot_probes(output / "sondes-uz.png", j23.DISPLACEMENT_TIMES_S, qf_u, aster_u)
        print(f"800 temps UZ, 100 torseurs, {len(maxima)} maxima. Métriques de la tentative 002 reproduites.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="directory to create for the replay")
    replay(parser.parse_args().output)
