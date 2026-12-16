"""Tabulate decisions. The solved populations are selected from receipts only."""

import csv
import json
from pathlib import Path
import shutil
import sys
import numpy as np

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent.resolve()


def read(path):
    return json.loads(path.read_bytes())


def write(name, obj):
    (here / name).write_text(
        json.dumps(obj, indent=2, sort_keys=True, allow_nan=False, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def table(name, rows):
    with (here / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


models = read(home / "prepare/models.json")
prior = read(home / "package-supplement/previous_jobs.json")
hist = read(home / "B4a/data/history.json")
cells = ["NR" + str(i) for i in range(1, 7)] + ["FY", "FZ"]
figures = home / "package-figures-resume"
for f in figures.glob("*.png"):
    (here / "figures").mkdir(exist_ok=True)
    shutil.copyfile(f, here / "figures" / f.name)
for f, to in (
    (home / "historical/witnesses.json", "witnesses.json"),
    (home / "elementary-fixture/ELEMENTARY_TESTS.csv", "ELEMENTARY_TESTS.csv"),
    (home / "counter/gateA.json", "gateA.json"),
    (home / "package-supplement/roundoff.json", "roundoff.json"),
    (home / "B4a/roundoff.json", "roundoff-B4a.json"),
    (home / "elementary-fixture/invariance.json", "invariance.json"),
    (home / "build-data/inventory.json", "inventory.json"),
):
    assert f.read_bytes() == (here / to).read_bytes()
for f in (home / "package-analysis").iterdir():
    shutil.copyfile(f, here / f.name)
new = read(here / "readback.json")
reg, events, energy, detail = [], [], [], {}
A = read(home / "elementary-fixture/operators.json")
element = []
for name, op in A.items():
    for part in op["changes"]:
        for tag in ("N", "C"):
            d = op[tag][part]
            s = d["spectral"]
            p = d["probes"]
            element.append(
                dict(
                    case=name,
                    part=part,
                    operator=tag,
                    rank=s["rank"],
                    nullity=s["zero"],
                    negative=s["negative"],
                    condition=s["condition_positive"],
                    symmetry=s["symmetry"],
                    physical_action=d["rigid"]["physical_max"],
                    projected_action=d["rigid"]["projected_max"],
                    target_distance=d["rigid"]["null_distance"],
                    work=p["work_gap"],
                    dual=p["dual_gap"],
                    force_P=p["force_P"],
                    physical_moment_PL=p["physical_moment_PL"],
                    transport_gap=op["reference"][part],
                    relative_change=op["changes"][part],
                    equal_bytes=op["binary"][part],
                    passed_on_target=d["passed"],
                )
            )
    for tag in ("N", "C"):
        for i in range(4):
            energy.append(
                dict(
                    population="LOCAL",
                    cell=name,
                    operator=tag,
                    probe=i + 1,
                    **{k + "_J": op[tag][k]["probes"]["energy_J"][i] for k in op["changes"]},
                )
            )
table("BLOCKS.csv", element)
for key in cells:
    row = models[key]
    folder = home / "states" / key
    base = home / "prepare" / key
    source = read(base / "api.json")
    nr = key.startswith("NR")
    oldpolicy = read(base / "product.json")["qualification"]["run_verdict"]
    summary = dict(
        cell=key,
        model=row["historical"],
        ndof=row["ndof"],
        free=row["free"],
        historical_api=source["state"],
        historical_policy=oldpolicy,
        historical_api_s=source["elapsed_s"],
        historical_peak_bytes=prior[key]["peak_job_commit_bytes"],
    )
    event = dict(cell=key)
    if not nr:
        b = hist[row["historical"]]
        p = dict(np.load(base / "primary.npz"))
        v = p["u"][p["dofs"][242, 1 if key == "FY" else 2]] * 1e6
        event.update(
            B4_refused_moment_PL=b["native_ratio"],
            B4_refused_diagnostic_um=v,
            lower_um=row["band_m"][0] * 1e6,
            upper_um=row["band_m"][1] * 1e6,
        )
    if not folder.exists():
        reason = "NATIVE_DENSE_CONFLICT" if nr else "GATE_B_INCOMPLETE"
        summary.update(api="NOT_EXECUTED", verdict="NOT_EXECUTED", reason=reason)
        event.update(api="NOT_EXECUTED", accuracy="NOT_EXECUTED", reason=reason)
        detail[key] = dict(input=row, decision=summary)
    else:
        d = read(home / ("verify-" + key) / "result.json")
        check = read(home / ("review-" + key) / "result.json")
        rec = read(home / "jobs" / key / "receipt.json")
        summary.update(
            api=d["api"],
            policy=d["policy"]["verdict"],
            verdict="PASS" if d["passed"] and check["passed"] else "FAIL",
            api_s=d["api_s"],
            peak_bytes=rec["peak_job_commit_bytes"],
            job_s=rec["charged_s"],
            independent_decision=check["agrees"],
            max_accuracy_delta=check["accuracy_delta"],
            defined=check["counts"].get("defined", 0),
            undefined=check["counts"].get("non_coplanar", 0),
        )
        if key in new:
            extra = new[key]
            moment = next(
                item for item in extra["native_equilibrium"] if item["name"] == "equilibrium:global_moment_balance"
            )
            event.update(
                native_moment_status=moment["status"],
                native_moment_value=moment["value"],
                dense_calls=len(extra["dense"]["calls"]),
            )
            if not nr:
                event.update(
                    delta_from_refusal_um=extra["delta_um"], direction_error_percent=100 * extra["relative_error"]
                )
        for k, r in d["comparisons"].items():
            summary[k + "_abs"] = r["absolute"]
            summary[k + "_relative"] = r["relative"]
            summary[k + "_binary"] = r["binary"]
        event.update(
            api=d["api"],
            policy=d["policy"]["verdict"],
            accuracy="PASS" if d["precise"] else "FAIL",
            mechanics="PASS" if d["mechanics"] and check["mechanics"] else "FAIL",
            moment_gate="PASS" if max(d["balance"]["moment"], check["ratios"]["moment"]) <= 1e-8 else "FAIL",
            recovery_checked=d["recovered"] and check["recovery"],
            drill_share=d["drill_share"],
            **d["balance"],
            work_J=d["work_J"],
            partition_gap=d["partition_gap"],
            **{"error_" + k: v for k, v in d["accuracy"].items()},
        )
        if d["observations"] is not None:
            event.update(
                observations=json.dumps(d["observations"]), unit="mm" if key == "NR6" else ("um" if not nr else "m")
            )
        for code, field in (("T", "energies_J"), ("A_on_new_u", "same_u_axes_only_J")):
            energy.append(
                dict(
                    population="GLOBAL",
                    cell=key,
                    operator=code,
                    probe="",
                    total_J=sum(d[field].values()),
                    **{k + "_J": v for k, v in d[field].items()},
                )
            )
        detail[key] = dict(input=row, decision=summary, primary=d, independent=check)
        if key in new:
            detail[key]["resumption"] = new[key]
    reg.append(summary)
    events.append(event)
table("REGRESSION_MATRIX.csv", reg)
table("GLOBAL_RESULTS.csv", events)
table("ENERGY_BREAKDOWN.csv", energy)
write("REGRESSION_MATRIX.json", detail)
gate = read(here / "gateB.json")
assert gate["decisions"] == {k["cell"]: k["verdict"] for k in reg[:6]}
assert gate["public_calls"] == 6 and len(reg) == 8
first = read(here / "blocked/REGRESSION_MATRIX.json")
assert all(detail[k] == first[k] for k in ("NR3", "NR4", "NR5", "NR6"))
print("cells", [(r["cell"], r["verdict"]) for r in reg], flush=True)
