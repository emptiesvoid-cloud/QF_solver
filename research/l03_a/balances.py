"""Descriptive J13 and native whole-body balance on the 100 common samples."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from common import I, C, check, load, rows, table, np, peak, norm

check()
base = load(I / "j13_tet10_8x4x4_qf_result.json")["case_results"][0]["equilibrium"]
lookup = {}
for r in base["checkpoint_wrenches"]:
    i = round(r["time_s"] / 0.0001)
    if i in lookup:
        assert lookup[i] == r
    lookup[i] = r
assert len(lookup) == 100 and len(base["checkpoint_wrenches"]) == 101
common = rows(C / "J23_REACTION_WRENCHES.csv")
steps = rows(C / "J23_ENERGY_AND_BALANCE.csv")
summary = []
for i in range(8, 801, 8):
    old = lookup[i]
    new = steps[i - 1]
    wrench = common[i // 8 - 1]
    assert abs(old["time_s"] - float(new["time_s"])) <= 1e-12
    for v, u, k in [("force", "n", "f"), ("moment", "nm", "m")]:

        def current(prefix):
            return np.array([float(new[prefix + "_" + k + y + "_" + u]) for y in "xyz"])

        oldF, oldA, oldB, oldR, oldD = [
            np.array(old[field])
            for field in [
                f"external_{v}_{u}",
                f"inertial_{v}_{u}",
                f"internal_stiffness_{v}_wrench_{u}",
                f"support_reaction_{v}_{u}",
                f"dynamic_balance_residual_{v}_{u}",
            ]
        ]
        assert peak(oldF + oldR - oldA - oldB - oldD) < 1e-12
        assert peak(oldR - [float(wrench[f"qf_{k}{y}_{u}"]) for y in "xyz"]) < 1e-12
        for kind, native, ref in [
            ("external", current("applied"), oldF),
            ("reaction", current("reaction"), oldR),
            ("inertia", current("inertial"), oldA),
            ("internal", current("internal"), oldB),
            ("external_plus_reaction_minus_inertia", current("balance"), oldF + oldR - oldA),
            ("with_internal_subtracted", current("free"), oldD),
        ]:
            row = dict(
                step=i,
                time_s=float(new["time_s"]),
                kind=kind,
                wrench=v,
                unit=u,
                current_norm=norm(native),
                historical_norm=norm(ref),
                delta_norm=norm(native - ref),
            )
            for j, y in enumerate("xyz"):
                row["current_" + y] = native[j]
                row["qf_historical_" + y] = ref[j]
                row["signed_delta_" + y] = native[j] - ref[j]
            summary.append(row)
table(C / "J23_BALANCE_CONTEXT.csv", summary)
for v in ["force", "moment"]:
    for k in ["external_plus_reaction_minus_inertia", "with_internal_subtracted"]:
        d = [r for r in summary if r["wrench"] == v and r["kind"] == k]
        print(v, k, [max(r[w] for r in d) for w in ["current_norm", "historical_norm", "delta_norm"]])
