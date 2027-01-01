"""Producer C v1: offline, pinned observation batches. Never launches a solver.

Trust boundary: an independent controller must authenticate the plan and the
terminal inventory, supply their hashes, and own the durable ledger. A hash
supplied by the evidence author alone is not authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sqlite3
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


class Invalid(ValueError):
    """Missing, contradictory or inadmissible evidence."""


def require(condition, label):
    if not condition:
        raise Invalid(label)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def binary64(text):
    value = float(text)
    require(math.isfinite(value) and Decimal(text) == Decimal(str(value)), "ambiguous binary64 serialization")
    return value


def decode(raw):
    value = json.loads(raw.decode("utf8"), object_pairs_hook=unique, parse_float=binary64)
    encode(value)  # Reject NaN, infinity and overflow even in unused metadata.
    return value


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), "schema " + names)
    return obj


def token(value):
    require(type(value) is str and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", value), "identifier")
    return value


def integer(value, minimum=1):
    require(type(value) is int and value >= minimum, "integer")
    return value


def number(value):
    require(type(value) in (float, int) and math.isfinite(value), "finite real")
    return Fraction(value)


def pin(value, length=64):
    require(type(value) is str and len(value) == length and re.fullmatch("[0-9a-f]+", value), "digest")
    return value


def blob(store, key):
    path = store / pin(key)
    require(not path.is_symlink() and path.is_file(), "missing artifact")
    data = path.read_bytes()
    require(data and digest(data) == key, "changed artifact")
    return data


def metric(rule, observation, ref):
    fields(rule, "unit op abs rel")
    fields(observation, "unit available value")
    fields(ref, "unit value")
    unit = rule["unit"]
    require(type(unit) is str and unit.strip() and observation["unit"] == unit == ref["unit"], "unit")
    require(observation["available"] is True, "missing observation")
    a, r = number(rule["abs"]), number(rule["rel"])
    require(a >= 0 and r >= 0, "negative tolerance")
    value, target = observation["value"], ref["value"]
    op = rule["op"]
    if op == "equals":
        require(a == r == 0 and type(target) in (str, bool, int) and type(value) is type(target), "exact type")
        return value == target
    x, y = number(value), number(target)
    if op == "close":
        return abs(x - y) <= a + r * abs(y)
    require(a == 0 and r == 0 and op in ("lt", "le", "gt", "ge"), "comparison")
    return {"lt": x < y, "le": x <= y, "gt": x > y, "ge": x >= y}[op]


def validate_case(store, plan, cid, spec):
    fields(spec, "model mesh generator oracle criteria expected seconds")
    integer(spec["seconds"])
    for key in ("model", "mesh", "generator", "oracle"):
        blob(store, spec[key])
    expected = spec["expected"]
    if expected != "completed":
        fields(expected, "code stage exception")
        token(expected["code"])
        token(expected["stage"])
        token(expected["exception"])
    rules = spec["criteria"]
    require(type(rules) is dict and rules, "empty criteria")
    oracle = fields(decode(blob(store, spec["oracle"])), "id model mesh units_system observations")
    require(oracle["id"] == cid and oracle["units_system"] == plan["units_system"], "oracle identity")
    require(all(spec[k] == oracle[k] for k in ("model", "mesh")), "oracle support")
    require(type(oracle["observations"]) is dict and rules.keys() == oracle["observations"].keys(), "oracle list")
    for key, rule in rules.items():
        token(key)
        ref = fields(oracle["observations"][key], "unit value")
        metric(rule, dict(ref, available=True), ref)
    return oracle


def read_plan(store, key):
    p = fields(decode(blob(store, key)), "schema batch kind source tree dependencies producer units_system budget clock begin_ns deadline_ns order cases")
    require(p["schema"] == "qf-ph/1" and p["kind"] in ("synthetic", "archive", "native"), "plan")
    token(p["batch"])
    token(p["units_system"])
    pin(p["source"], 40)
    pin(p["tree"], 40)
    require(p["producer"] == digest(Path(__file__).read_bytes()), "producer identity")
    blob(store, p["dependencies"])
    require(type(p["cases"]) is dict and p["cases"], "empty plan")
    token(p["clock"])
    require(integer(p["deadline_ns"]) > integer(p["begin_ns"], 0), "window")
    require(type(p["order"]) is list and sorted(p["order"]) == sorted(p["cases"]), "case order")
    oracles = {token(k): validate_case(store, p, k, v) for k, v in p["cases"].items()}
    require(sum(s["seconds"] for s in p["cases"].values()) <= integer(p["budget"]), "insufficient budget")
    return p, oracles


def evaluate(store, key, cid, spec, oracle, proof, plan, rank, earliest):
    fields(proof, "receipt result")
    receipt = fields(decode(blob(store, proof["receipt"])),
                     "plan id execution event kind attempt start_ns end_ns charged_s active timeout result clock rank source tree dependencies trace")
    require(receipt["plan"] == key and receipt["id"] == cid and receipt["kind"] == plan["kind"], "receipt identity")
    require(integer(receipt["attempt"]) == 1 and integer(receipt["active"], 0) == 0, "attempt or live tree")
    require(receipt["timeout"] is False and receipt["result"] == proof["result"], "interrupted or substituted")
    require(all(receipt[k] == plan[k] for k in ("source", "tree", "dependencies", "clock")), "provenance")
    require(integer(receipt["rank"]) == rank and receipt["start_ns"] >= earliest and
            receipt["end_ns"] <= plan["deadline_ns"], "execution window")
    elapsed = integer(receipt["end_ns"]) - integer(receipt["start_ns"], 0)
    cost = integer(receipt["charged_s"])
    require(0 < elapsed and (elapsed + 999999999) // 1000000000 == cost <= spec["seconds"], "receipt cost")
    result = fields(decode(blob(store, proof["result"])),
                    "execution id plan case_sha256 model mesh generator status refusal observations")
    require(result["id"] == cid and result["plan"] == key and
            result["execution"] == token(receipt["execution"]), "result identity")
    require(result["case_sha256"] == digest(encode(spec)), "case binding")
    require(all(result[k] == spec[k] for k in ("model", "mesh", "generator")), "support")
    expected = spec["expected"]
    refused = expected != "completed"
    require(result["status"] == ("refused" if refused else "completed"), "unexpected outcome")
    require(result["refusal"] == (expected if refused else None), "unproven rejection")
    trace = fields(decode(blob(store, receipt["trace"])), "plan execution id result guard solve_started")
    require(trace["plan"] == key and trace["execution"] == receipt["execution"] and trace["id"] == cid
            and trace["result"] == proof["result"], "trace binding")
    require(trace["guard"] == result["refusal"] and trace["solve_started"] is (not refused), "guard trace")
    values = result["observations"]
    require(type(values) is dict and spec["criteria"].keys() == values.keys(), "observation inventory")
    checks = {k: metric(rule, values[k], oracle["observations"][k]) for k, rule in spec["criteria"].items()}
    decision = ("EXPECTED_REFUSAL" if refused else "CONFORMING") if all(checks.values()) else "OUT_OF_LIMIT"
    return dict(id=cid, end_ns=receipt["end_ns"], trace=receipt["trace"], execution=result["execution"], event=token(receipt["event"]), charged_s=cost,
                receipt=proof["receipt"], result=proof["result"], checks=checks, decision=decision)


def produce(store, plan_hash, inventory_hash):
    plan, oracles = read_plan(store, plan_hash)
    index = fields(decode(blob(store, inventory_hash)), "plan records")
    records = index["records"]
    require(index["plan"] == plan_hash and type(records) is dict and records.keys() == plan["cases"].keys(),
            "incomplete collection")
    rows = []
    earliest = plan["begin_ns"]
    for rank, cid in enumerate(plan["order"], 1):
        spec = plan["cases"][cid]
        row = evaluate(store, plan_hash, cid, spec, oracles[cid], records[cid], plan, rank, earliest)
        earliest = row["end_ns"]
        rows.append(row)
    for k in ("execution", "event", "receipt", "result", "trace"):
        require(len({x[k] for x in rows}) == len(rows), "reuse " + k)
    require(plan["kind"] != "native", "native adapter not admitted")
    return dict(schema="qf-ph-report/1", kind=plan["kind"], batch=plan["batch"], plan=plan_hash,
                inventory=inventory_hash, rows=rows, seconds=sum(x["charged_s"] for x in rows),
                decision="FAIL" if any(x["decision"] == "OUT_OF_LIMIT" for x in rows) else "EVIDENCE_CONSISTENT")


def record(report, ledger):
    # Unique before publication. The official billing authority remains the supervisor.
    db = sqlite3.connect(ledger, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS reports(batch TEXT PRIMARY KEY, sha TEXT UNIQUE, body BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS used(event TEXT PRIMARY KEY, execution TEXT UNIQUE, "
                   "receipt TEXT UNIQUE, result TEXT UNIQUE, seconds INTEGER, batch TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS reserved(event TEXT PRIMARY KEY, execution TEXT UNIQUE, batch TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS admissions(batch TEXT PRIMARY KEY, sha TEXT UNIQUE, body BLOB)")
        require(not db.execute("SELECT 1 FROM admissions WHERE batch=?", (report["batch"],)).fetchone(),
                "batch already admitted")
        for row in report["rows"]:
            require(not db.execute("SELECT 1 FROM reserved WHERE event=? OR execution=?",
                                   (row["event"], row["execution"])).fetchone(), "already reserved")
        data = encode(report)
        db.execute("INSERT INTO reports VALUES (?,?,?)", (report["batch"], digest(data), data))
        db.executemany("INSERT INTO used VALUES (?,?,?,?,?,?)",
                       [(x["event"], x["execution"], x["receipt"], x["result"], x["charged_s"], report["batch"])
                        for x in report["rows"]])
        db.commit()
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path)
    parser.add_argument("plan")
    parser.add_argument("inventory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ledger", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        report = produce(args.store, args.plan, args.inventory)
        if args.verify:
            require(encode(decode(args.verify.read_bytes())) == encode(report), "contradictory report")
        else:
            record(report, args.ledger)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError, sqlite3.Error) as exc:
        print(encode(dict(decision="HOLD", error=str(exc))).decode())
        return 2
    print(encode(report).decode())
    return int(report["decision"] == "FAIL")


if __name__ == "__main__":
    raise SystemExit(main())
