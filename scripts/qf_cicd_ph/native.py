"""One-shot native preparation evidence. No solver, authorization or debit.

The independent supervisor supplies both digests out of band. The signed-off
catalogue must supply an adapter for each requested scientific contract.
"""
import sqlite3
from pathlib import Path
from fractions import Fraction
from xml.etree import ElementTree

import numpy as np

from .producer import decode, digest, encode, require


def read(path):
    return decode(path.read_bytes())


def sha(path):
    return digest(path.read_bytes())


def compare_shear(folder, cfg, result, ref):
    """SI TET4 with one free DOF. No normalization by the support load."""
    def array(key):
        return np.array([[float(Fraction(x)) for x in row] for row in ref[key]])

    errors = {}

    def compare(key, value, target, atol, unit):
        a, b = np.asarray(value), np.asarray(target)
        require(a.shape == b.shape and a.dtype.kind in "fiu" and np.isfinite(a).all(), key)
        error = float(np.max(np.abs(a - b)))
        require(error <= atol, key)
        errors[key] = dict(max_abs=error, limit=atol, unit=unit)

    require(cfg["units"] == {"system": "SI"} and len(cfg["elements"]) == 1, "model")
    s = result["solver"]
    require(result["status"] == "PASS" and s["converged"] is True and
            result["ndof"] == 12 and len(s["trace"]) == 1, "solution")
    require(s["units"] == dict(stress="Pa", strain="1", force="N", displacement="m",
                              energy="J", weight="m^3", first_piola_stress="Pa",
                              second_piola_stress="Pa"), "units")
    with np.load(folder / "raw.npz", allow_pickle=False) as raw:
        require(sorted(raw.files) == read(folder / "observations.json")["arrays"]
                and all(np.isfinite(raw[k]).all() for k in raw.files), "raw")
        compare("mesh", raw["x"], array("x_m"), 0, "m")
        compare("topology", raw["cells"], ref["cells_zero_based"], 0, "index")
        compare("F", raw["F"], array("F"), 1e-10, "1")
        compare("u", raw["u"], array("u_m"), 1.25e-11, "m")
        rows = result["displacements"]
        require([v["node"] for v in rows] == list(range(4)), "nodes")
        compare("export", [[v["dofs"][d] for d in ("UX","UY","UZ")] for v in rows],
                raw["u"], 0, "m")
        compare("force", raw["force"], array("internal_forces_N"), .0625, "N")
        compare("balance", raw["force"][2, 0], 625e6, .00625, "N")
        compare("serialized force", s["internal_force"], raw["force"], 0, "N")
        compare("K", raw["tangent"], array("tangent_N_per_m"), 1, "N/m")
        compare("symmetry", raw["tangent"], raw["tangent"].T, 1, "N/m")
        reaction = array("internal_forces_N")
        reaction[2, 0] = 0
        actual = raw["reactions"].copy()
        compare("serialized reactions", s["reactions"], actual, 0, "N")
        compare("support", actual[0, 0], reaction[0, 0] - 1e20, 1e10, "N")
        actual[0, 0] = reaction[0, 0] = 0
        compare("other reactions", actual, reaction, .4, "N")
        for key in ("strain_energy", "external_work_trapezoidal"):
            compare(key, s[key], float(Fraction(ref["energy_J"])), .00390625, "J")
        compare("work path", raw["work_path"], [[s["strain_energy"],
                s["external_work_trapezoidal"]]], 0, "J")
    return errors


ADAPTERS = {"tet4-shear-free-ux/1": compare_shear}


def observe(root, manifest_pin, receipt_pin, ledger):
    """Consume only a completed, supervised, single-rank controller receipt."""
    f = root / "P1"
    require(sha(root / "manifest.json") == manifest_pin and
            sha(f / "verified.json") == receipt_pin and not (f / "hold.json").exists(), "seal")
    m = read(root / "manifest.json")
    [row] = m["cases"]
    contract = m["native"]
    require(sha(Path(__file__)) == contract["reader"] and
            sha(Path(__file__).with_name("producer.py")) == contract["codec"], "implementation")
    require(all(sha(Path(p)) == v for p, v in m["pins"].items()), "inputs")
    require(all(sha(root.parent / "scripts" / p) == v for p, v in m["scripts"].items()), "observer")
    verified = read(f / "verified.json")
    files = {str(p.relative_to(f)): sha(p) for p in f.rglob("*")
             if p.is_file() and p != f / "verified.json"}
    require(files == verified["hashes"] and verified["stop_after_case"] is True, "inventory")
    intent = read(f / "intent.json")
    reserve = read(root / "reservation.json")
    require(intent["manifest"] == reserve["manifest"] == manifest_pin and
            intent["reservation"] == sha(root / "reservation.json") and intent["entry"] == row
            and reserve["limits"] == m["limits"] and reserve["recipes"] == [intent["argv"]]
            and reserve["attempts_before"] == reserve["charged_before"] == 0, "reservation")
    ident = dict(case=1, node=row["node"], head=row["head"], manifest=manifest_pin,
                 attempt=sha(f / "intent.json"), test_sha256=m["test_hash"], worktree=row["worktree"])
    obs = read(f / "observations.json")
    unit = read(f / "unit.json")
    require(verified["identity"] == obs["identity"] == unit["identity"] == ident and
            unit["accepted"] is True and unit["matrix_map"] == files["raw.npz"] and
            unit["original"] == files["observations.json"] and obs["operational"] is True, "identity")
    xml = ElementTree.parse(f / "unit.xml").getroot()
    [suite] = xml
    [test] = suite
    require(xml.tag == "testsuites" and suite.tag == "testsuite" and suite.get("tests") == "1"
            and all(suite.get(k) == "0" for k in ("errors", "failures", "skipped"))
            and test.tag == "testcase" and test.get("classname") == Path(row["node"].split("::")[0]).stem,
            "JUnit totals")
    outcomes = read(f / "outcomes.json")
    terminal = read(f / "terminal.json")
    require(terminal["accepted"] is True and terminal["reason"] is None and terminal["code"] == 0
            and all(files[k] == v for k,v in terminal["files"].items())
            and outcomes["nodes"] == [row["node"]] and outcomes["identity"] == ident
            and not outcomes["warnings"] and outcomes["code"] == 0
            and [v[:3] for v in outcomes["phases"]] ==
            [[row["node"], k, "passed"] for k in ("setup", "call", "teardown")], "termination")
    require(verified["previous"] == intent["previous"] == reserve["stop"] and
            verified["mode"] == m["mode"] and intent["approvals"]["prerequisites"] == reserve["review"]
            and sha(root.parent / "reviews" / "prerequisites.json") == reserve["review"]
            and sha(root.parent / "reviews" / "clear-P1.json") == intent["operator"], "authority")
    require(test.get("name") == row["node"].split("::")[1] and len(test) == 0, "JUnit")
    outer, inner = [read(f / (layer + ".json")) for layer in ("outer", "inner")]
    for guard in (outer, inner):
        t = guard["timing"]
        require(guard["code"] == guard["active_processes"] == 0 and guard["timed_out"] is False
                and guard["containment"] == "windows-job" and t["status"] == "completed-in-window"
                and intent["start_ns"] <= t["observed_ns"] < t["command_ns"] <= intent["wall_end"], "guard")
    require(inner["timing"]["observed_ns"] <= outer["timing"]["observed_ns"], "nesting")
    cost = read(f / "charge.json")
    require(cost["attempts"] == 1 and cost["mode"] == m["mode"] and cost["attempt"] == ident["attempt"] and cost["outer"] == files["outer.json"]
            and cost["elapsed_ns"] == outer["elapsed_ns"] > 0 and
            cost["seconds"] == verified["charge"] == cost["cumulative"] ==
            (outer["elapsed_ns"] + 999999999) // 1000000000 <= m["limits"]["outer"]
            and cost["remaining"] == m["limits"]["total"] - verified["charge"], "charge")
    require(sha(Path(row["input"])) == row["sha256"] and
            sha(Path(contract["oracle"])) == contract["oracle_sha256"], "scientific pins")
    require(obs["scalars"] == dict(case=row["case"], rank=1)
            and sorted(obs["checks"]) == contract["keys"], "criteria")
    for key, check in obs["checks"].items():
        require(check["ok"] is True, key)
        if key in contract["limits"]:
            require([check["scale"], check["relative_limit"]] == contract["limits"][key]
                    and 0 <= check["max_abs"] <= check["scale"] * check["relative_limit"], key)
        else:
            require(check == {"ok": True}, key)
    result = read(f / "result.json")
    errors = ADAPTERS[contract["adapter"]](f, read(Path(row["input"])), result, read(Path(contract["oracle"])))
    report = dict(status="NATIVE_PREPARATION_VERIFIED", official=False, identity=ident,
                  receipt=receipt_pin, charge_reference=files["charge.json"], extra_debit=0,
                  oracle=contract["oracle_sha256"], checks=obs["checks"], comparisons=errors,
                  warning=result["run_verdict"], raw=files["raw.npz"])
    with sqlite3.connect(ledger) as db:
        db.execute("CREATE TABLE IF NOT EXISTS native(attempt TEXT PRIMARY KEY, receipt TEXT UNIQUE,"
                   " charge TEXT UNIQUE, manifest TEXT UNIQUE, report BLOB NOT NULL)")
        db.execute("INSERT INTO native VALUES(?,?,?,?,?)", (ident["attempt"], receipt_pin,
                   files["charge.json"], manifest_pin, encode(report)))
    return report
