"""Descriptive comparisons to existing time, beam and kinematic data, outside transfer thresholds."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from common import H, I, C, check, load, save, rows, table, arr, np, peak

check()
history = arr(I / "j13_tet10_8x4x4_qf_history.npz")
record = load(I / "j13_tet10_8x4x4_qf_result.json")["case_results"][0]
data = rows(C / "J23_DISPLACEMENTS.csv")
t = history["times_s"]
assert len(t) == len(data) and peak(t - np.array([float(r["time_s"]) for r in data])) <= 1e-12
stats = []
for probe in ("midspan", "tip"):
    beam = history[f"eb_{probe}_center_displacement_m"]
    oracle = history[f"oracle_{probe}_uz_m"]
    for field in ("current", "qf", "aster"):
        u = np.array([float(r[f"{field}_{probe}_uz_m"]) for r in data])
        for kind, ref in [("semidiscrete", oracle), ("euler_bernoulli", beam)]:
            err = u - ref
            n = int(np.argmax(abs(err)))
            rms = float(np.sqrt(np.mean(err**2)))
            if field == "qf":
                src = record["newmark_to_" + kind + "_" + probe]
                assert (
                    abs(peak(err) - src["peak_absolute_error_m"]) < 1e-17
                    and abs(rms - src["rms_absolute_error_m"]) < 1e-17
                )
            stats.append(
                dict(
                    probe=probe,
                    test=field,
                    reference=kind,
                    step=n + 1,
                    t_s=t[n],
                    max_abs_m=peak(err),
                    signed_m=err[n],
                    rms_m=rms,
                    peak_reference_m=peak(ref),
                    ratio_to_own_peak=peak(err) / peak(ref),
                    ratio_J13_EB_normalization=peak(err) / peak(beam),
                    status="DESCRIPTIVE",
                )
            )
table(C / "J23_REFERENCE_CONTEXT.csv", stats)
kin = []
for key, dimension in [("velocity", "m_s"), ("acceleration", "m_s2")]:
    for q in ["tip", "midspan"]:
        a = np.array([float(row[f"current_{q}_{key}_{dimension}"]) for row in data])
        b = np.array([float(row[f"qf_{q}_{key}_{dimension}"]) for row in data])
        err = a - b
        n = int(np.argmax(abs(err)))
        kin.append(
            dict(
                field=key,
                unit=dimension,
                probe=q,
                test="current",
                reference="qf",
                peak_difference=peak(err),
                t_s=t[n],
                signed=err[n],
                rms=np.sqrt(np.mean(err**2)),
                peak_reference=peak(b),
                status="DESCRIPTIVE",
            )
        )
table(C / "J23_KINEMATIC_CONTEXT.csv", kin)
print(
    "Context", [(r["probe"], r["reference"], r["ratio_J13_EB_normalization"]) for r in stats if r["test"] == "current"]
)
