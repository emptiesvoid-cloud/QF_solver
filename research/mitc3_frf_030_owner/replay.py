"""Replay the signed tip response from the sealed R2 records without importing QF."""
import argparse
import cmath
import hashlib
import json
import math
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ZIP = HERE / "MITC3-FRF-030-EXACT-R2-native.zip"
BANK = "0c894169ed036e8f9e4653d2c72b258768e9fbc6"
MODEL = "9e068369f5f744562ffcdf89ce72089f2e7c197ca7fd35cdb6192fc6d0a665a7"
GRID = [0.8225, 2.0563, 4.1126, 6.1689]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def scope(model, scientific_head, exact_guard):
    require(digest(model) == MODEL, "Outside the frozen model")
    require(scientific_head == BANK and exact_guard, "Outside the executed solver route")


def replay():
    receipt_bytes = (HERE / "receipt.json").read_bytes()
    ledger_bytes = (HERE / "ledger.json").read_bytes()
    require(digest(receipt_bytes) == "2406f4d4453ced4452482c0740cfafc6bc635f777d257dcec79d5c14162a2d51", "Receipt digest")
    require(digest(ledger_bytes) == "d2c3a0e14410538ea419dc9fd24d6071099e340f2db25adb79649fe3e1b4b19b", "Ledger digest")
    require(digest(ZIP.read_bytes()) == "01123f06c0e4d22b76a7af02d9da99a30b74edb519834ce643929c91c2422656", "ZIP digest")
    receipt = json.loads(receipt_bytes)
    key, attempt = receipt["attempt"]
    entries = json.loads(ledger_bytes)["entries"][key]
    require(len(entries) == attempt == entries[0]["attempt"] == 1 and
            entries[0]["series_id"] == receipt["receipt_id"] == "9b3a9e34e1c9" and
            entries[0]["state"] == receipt["state"] == "EXECUTED", "Ledger binding")
    with ZipFile(ZIP) as archive:
        inventory = receipt["inventory"]
        require(sorted(archive.namelist()) == sorted(i["path"] for i in inventory), "ZIP inventory")
        for item in inventory:
            data = archive.read(item["path"])
            require(len(data) == item["bytes"] and digest(data) == item["sha256"], item["path"])
        def native(name):
            return json.loads(archive.read("native/" + name + ".json"))
        manifest = native("manifest")
        require(digest(archive.read("native/manifest.json")) == receipt["binding"]["manifest_sha256"], "Manifest binding")
        require(manifest["frequency_Hz"] == native("request")["frequency_Hz"] == GRID, "Frequency contract")
        scope(archive.read("native/model.json"), receipt["binding"]["source"]["head"], True)
        qf, aster = native("qf"), native("aster")
        for sweep in (qf, aster):
            require([v["frequency_Hz"] for v in sweep] == GRID, "Incomplete or reordered sweep")
        rows = []
        for i, hz in enumerate(GRID):
            event = native(f"qf-{i:02}-response")
            guard = native(f"qf-{i:02}-linear_guard")
            full = native(f"qf-{i:02}-full_guard")
            ref = native(f"aster-{i:02}")
            require(all(v["frequency_Hz"] == hz for v in (event, guard, full, ref)), "Point identity")
            require(event["mean_UZ_m"] == qf[i]["mean_UZ_m"] and ref == aster[i], "Journal disagreement")
            limit = guard["limit"]
            require(limit == full["limit"] == manifest["internal_residual_limit"] == 1e-7, "Internal limit")
            require(0 <= guard["relative"] <= limit < guard["upper_bound"], "Exact fallback condition")
            require(0 <= Decimal(guard["precise_relative"]) <= Decimal.from_float(limit)
                    and guard["decision"] == "ACCEPT_EXACT", "Exact guard receipt")
            require(0 <= full["relative"] <= limit and full["decision"] == "ACCEPT", "Full guard receipt")
            u, v = complex(*event["mean_UZ_m"]), complex(*ref["mean_UZ_m"])
            require(all(cmath.isfinite(z) and z != 0 for z in (u, v)), "Phase undefined")
            rows.append(dict(Hz=hz, QF_m=[u.real, u.imag], Aster_m=[v.real, v.imag],
                             abs_delta_m=abs(u-v), phase_deg=math.degrees(cmath.phase(u/v)),
                             reduced_guard=guard, full_guard=full))
        scale = max(abs(complex(*r["Aster_m"])) for r in rows)
        rms = math.sqrt(math.fsum(r["abs_delta_m"]**2 for r in rows) / len(rows))
        ratio = rms / scale
        saved = native("comparison")
        require(math.isclose(ratio, saved["normalized_complex_rms"], rel_tol=1e-15)
                and ratio <= saved["limit"] == 0.01 and saved["mechanics"] == "PASS", "Comparison")
        return dict(points=rows, denominator_m=scale, rms_m=rms, ratio=ratio, verdict="PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, help="Check eligibility of these exact model bytes")
    parser.add_argument("--scientific-head", default=BANK)
    parser.add_argument("--guard", choices=["experimental-exact", "default"], default="experimental-exact")
    args = parser.parse_args()
    with ZipFile(ZIP) as archive:
        model = args.model.read_bytes() if args.model else archive.read("native/model.json")
    scope(model, args.scientific_head, args.guard == "experimental-exact")
    print(json.dumps(replay(), indent=2, allow_nan=False))
