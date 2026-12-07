"""Verify the sealed Owner decision and the rebuilt wheel offline."""
import argparse
from copy import deepcopy
from hashlib import sha256
from importlib.resources import files
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import numpy as np
import solveur
from solveur.api import load_model, preflight_model
from solveur.compatibility.mitc3_public_scope import model_sha256


def digest(data):
    return sha256(data).hexdigest()


def read(archive, name):
    return json.loads(archive.read(name))


def verify_evidence(record, original, bundle, reference):
    public = record["public_execution"]
    assert digest(original.read_bytes()) == public["wheel_sha256"]
    assert digest(bundle.read_bytes()) == public["bundle_sha256"]
    assert digest(reference.read_bytes()) == record["reference"]["bundle_sha256"]
    grid = record["frequencies_Hz"]
    with ZipFile(bundle) as z, ZipFile(reference) as r:
        for name, key in (
            ("execution/receipt.json", "receipt_sha256"),
            ("preflight/receipt.json", "preflight_sha256"),
            ("ledger.json", "ledger_sha256"),
            ("execution/capture/public-result.json", "native_result_sha256"),
        ):
            assert digest(z.read(name)) == public[key]
        execution = read(z, "execution/receipt.json")
        preflight = read(z, "preflight/receipt.json")
        assert execution["state"] == "EXECUTED" and execution["receipt_id"] == public["lot"]
        assert preflight["state"] == "PREFLIGHT_PASS" and preflight["physical_attempts"] == 0
        assert execution["binding"] == preflight["binding"]
        assert execution["binding"]["candidate"]["head"] == public["candidate"]
        for stage, receipt in (("execution", execution), ("preflight", preflight)):
            assert digest(z.read(f"{stage}/receipt.json")) == z.read(f"{stage}/receipt.sha256").decode().strip()
            for item in receipt["inventory"]:
                blob = z.read(f"{stage}/capture/{item['path']}")
                assert len(blob) == item["bytes"] and digest(blob) == item["sha256"]
            child = read(z, f"{stage}/capture/child.json")
            assert child["wheel_sha256"] == public["wheel_sha256"] and "site-packages" in child["origin"]
            assert child["model_sha256"] == record["input_json_sha256"]
            assert child["exact_guard"] and child["thresholds"] == [1e-7, 1e-7]
            assert child["frequencies_Hz"] == grid and child["tip"] == list(range(168, 175))
        key, attempt = execution["attempt"]
        entries = read(z, "ledger.json")["entries"][key]
        assert len(entries) == attempt == entries[0]["attempt"] == 1
        assert entries[0]["state"] == "EXECUTED" and entries[0]["series_id"] == public["lot"]
        assert entries[0]["source_fingerprint"] == public["wheel_sha256"]
        raw = z.read("execution/capture/public-model.json")
        assert digest(raw) == record["input_json_sha256"]
        native = read(z, "execution/capture/public-result.json")
        assert native["status"] == "PASS" and native["method"] == "direct_frequency"
        native_rows = native["frequency_response"]
        qf_r2 = read(r, "native/qf.json")
        aster_r2 = read(r, "native/aster.json")
        assert [row["frequency_hz"] for row in native_rows] == grid
        assert [row["frequency_Hz"] for row in qf_r2] == [row["frequency_Hz"] for row in aster_r2] == grid
        qf = []
        for i, row in enumerate(native_rows):
            tip = [item for item in row["displacements"] if 168 <= item["node"] <= 174]
            assert sorted(item["node"] for item in tip) == list(range(168, 175))
            uz = [item["dofs"]["UZ"] for item in sorted(tip, key=lambda item: item["node"])]
            qf.append(complex(np.mean([complex(value["real"], value["imag"]) for value in uz])))
            assert read(z, f"execution/capture/{i:02}-linear_guard.json")["decision"] == "ACCEPT_EXACT"
            assert read(z, f"execution/capture/{i:02}-full_guard.json")["decision"] == "ACCEPT"
        diffs = [abs(u - complex(*ref["mean_UZ_m"])) for u, ref in zip(qf, qf_r2, strict=True)]
        assert max(diffs) == record["comparison"]["max_abs_delta_vs_qf_r2_m"] == 0
        uv = [complex(*row["mean_UZ_m"]) for row in aster_r2]
        ratio = math.sqrt(math.fsum(abs(u-v)**2 for u, v in zip(qf, uv, strict=True)) / len(grid)) / max(map(abs, uv))
        assert math.isclose(ratio, record["comparison"]["normalized_complex_rms"], rel_tol=1e-15)
        assert ratio <= record["comparison"]["limit"] == 0.01
        assert native["run_verdict"] == "WARNING"
    return raw, ratio


def verify_transfer(original, rebuilt):
    site = Path(solveur.__file__).resolve().parents[1]
    assert site.is_relative_to(Path(sys.prefix).resolve())
    with ZipFile(original) as before, ZipFile(rebuilt) as after:
        def sources(archive):
            return {n: digest(archive.read(n)) for n in archive.namelist()
                    if n.startswith(("solveur/", "qf_solver/")) and n.endswith(".py")}
        old, new = sources(before), sources(after)
        assert all(digest((site/name).read_bytes()) == value for name, value in new.items())
        changes = {name for name in old.keys() | new.keys() if old.get(name) != new.get(name)}
        assert changes == {
            "solveur/api/__init__.py", "solveur/cli/main.py", "solveur/cli/standard.py",
            "solveur/compatibility/preflight.py", "solveur/compatibility/mitc3_public_scope.py",
        }
        registry = "solveur/compatibility/mitc3_frf_030_owner_promotion.json"
        assert (site / registry).read_bytes() == after.read(registry)
    return dict(identical_python_files=len(new)-len(changes), changed_python_files=sorted(changes))


def verify_scope(raw, record):
    base = json.loads(raw)
    variants = {"frozen": base}
    edits = {
        "moved_node": lambda m: m["nodes"][10].__setitem__(1, m["nodes"][10][1] + 0.0001),
        "load": lambda m: m["loads"][0].__setitem__("value", -0.5),
        "material": lambda m: next(iter(m["materials"].values())).__setitem__("E", 69e9),
        "guard_off": lambda m: m["analysis"]["parameters"].__setitem__("experimental_exact_mitc3_guard", False),
        "guard_missing": lambda m: m["analysis"]["parameters"].pop("experimental_exact_mitc3_guard"),
        "extra_frequency": lambda m: m["analysis"]["parameters"]["frequencies_hz"].append(7.0),
        "damped": lambda m: m["analysis"]["parameters"].__setitem__("rayleigh_beta", 0.01),
        "threshold": lambda m: m["analysis"]["parameters"].__setitem__("residual_failure_tolerance", 1e-6),
    }
    for name, edit in edits.items():
        variants[name] = deepcopy(base)
        edit(variants[name])
    verdicts = {}
    cli = Path(sys.executable).with_name("qf-solver.exe")
    with tempfile.TemporaryDirectory() as work:
        for name, data in variants.items():
            path = Path(work) / f"{name}.json"
            path.write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf-8")
            model = load_model(path)
            report = preflight_model(model)
            expected = record["scope_id"] if name == "frozen" else None
            if expected:
                assert model_sha256(model) == record["loaded_model_sha256"]
            assert report.qualified_scope == expected
            assert report.status == ("SUPPORTED_ROUTE" if expected else "EXPERIMENTAL_ROUTE")
            call = subprocess.run([cli, "qualification-scope", "--input", path], capture_output=True, text=True)
            assert call.returncode == (0 if expected else 1), (name, call.returncode, call.stderr)
            result = json.loads(call.stdout)
            assert result["qualified_scope"] == expected and result["route_status"] == report.status
            assert result["verdict"] == ("QUALIFIED_BOUNDED" if expected else "NOT_QUALIFIED_BY_SCOPE")
            verdicts[name] = result["verdict"]
    return verdicts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "rebuilt", "bundle", "reference"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    resource = files("solveur.compatibility").joinpath("mitc3_frf_030_owner_promotion.json")
    record = json.loads(resource.read_bytes())
    assert record["owner_decision"] == "ACCEPT_INSTALLED_PUBLIC_WITNESS" and record["status"] == "QUALIFIED_BOUNDED"
    raw, ratio = verify_evidence(record, args.original, args.bundle, args.reference)
    print(json.dumps(dict(owner_decision="PASS", coverage=4, max_abs_delta_qf_r2_m=0, frf_percent=ratio*100,
                          wheel_sha256=digest(args.rebuilt.read_bytes()), routes=verify_scope(raw, record),
                          transfer=verify_transfer(args.original, args.rebuilt)), indent=2))
