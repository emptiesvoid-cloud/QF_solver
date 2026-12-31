"""Controller-facing serial producer. No local solver or provider calls.

The authenticated controller owns the job, clock, ledger and immutable store.
The observer is independent of the worker and receives the original input pins.
A return value describes evidence only. It is not a certificate.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from . import producer as c


def _check_envelope(store, authority, plan_sha, plan):
    seal = c.fields(c.decode(c.blob(store, authority)),
                    "schema plan controller observer protocol dependencies source tree kind receipts")
    c.require(seal["schema"] == "qf-serial/1" and seal["plan"] == plan_sha, "wrong admission")
    c.require(seal["protocol"] == c.digest(Path(__file__).read_bytes()), "controller protocol changed")
    for key in ("dependencies", "source", "tree", "kind"):
        c.require(seal[key] == plan[key], "unbound plan " + key)
    c.require(seal["receipts"] == "independent-observer-v1", "receipt schema")
    c.require(seal["controller"] != seal["observer"], "observer separation")
    for key in ("controller", "observer"):
        c.blob(store, seal[key])
    return seal


def _observation(store, attested, authority, plan, cid, proof, run, spec, seal):
    record = c.fields(c.decode(c.blob(store, attested)),
                      "admission id execution receipt trace result source tree dependencies generator "
                      "oracle model mesh observer raw outer inner measurements")
    c.require(record["admission"] == authority and record["id"] == cid, "observer scope")
    for k in ("receipt", "result"):
        c.require(record[k] == proof[k], "substitution " + k)
    for k in ("trace", "execution"):
        c.require(record[k] == run[k], "execution differs")
    for k in ("source", "tree", "dependencies", "observer"):
        c.require(record[k] == seal[k], "runtime " + k)
    for k in ("model", "mesh", "generator", "oracle"):
        c.require(record[k] == spec[k], "actual " + k)
    for layer in ("inner", "outer"):
        guard = c.fields(c.decode(c.blob(store, record[layer])),
                         "execution layer active state clock begin_ns end_ns")
        c.require(guard["execution"] == run["execution"] and guard["layer"] == layer, "guard identity")
        c.require(guard["clock"] == plan["clock"] and guard["state"] == "completed-in-window"
                  and c.integer(guard["active"], 0) == 0, "guard state")
        start, end = c.integer(guard["begin_ns"], 0), c.integer(guard["end_ns"])
        c.require(run["start_ns"] <= start < end <= run["end_ns"], "guard window")
        if layer == "outer":
            c.require(start == run["start_ns"] and end == run["end_ns"], "outer mismatch")
    raw = c.fields(c.decode(c.blob(store, record["raw"])), "id execution artifacts")
    c.require(raw["execution"] == run["execution"] and raw["id"] == cid, "foreign raw evidence")
    c.require(type(raw["artifacts"]) is dict and raw["artifacts"], "missing raw capture")
    c.require("measurements" in raw["artifacts"] and "capture" in raw["artifacts"], "capture roles")
    capture = c.fields(c.decode(c.blob(store, raw["artifacts"]["capture"])),
                       "execution id plan model mesh components")
    c.require(capture["execution"] == run["execution"] and capture["id"] == cid
              and capture["plan"] == run["intent_plan"] and capture["model"] == spec["model"]
              and capture["mesh"] == spec["mesh"], "capture scope")
    components = capture["components"]
    c.require(type(components) is list and len(components) == len(spec["criteria"]), "sample cardinality")
    reduced = {}
    for component in components:
        c.fields(component, "key unit value available")
        key = c.token(component["key"])
        c.require(key not in reduced, "duplicate sample")
        reduced[key] = {k: component[k] for k in ("unit", "value", "available")}
    c.require(c.encode(reduced) == c.encode(record["measurements"]), "inconsistent raw samples")
    packet = c.fields(c.decode(c.blob(store, raw["artifacts"]["measurements"])),
                      "capture execution id model mesh observations")
    c.require(packet["id"] == cid and packet["execution"] == run["execution"]
              and packet["capture"] == raw["artifacts"]["capture"]
              and packet["model"] == spec["model"] and packet["mesh"] == spec["mesh"], "raw support")
    c.require(c.encode(packet["observations"]) == c.encode(record["measurements"]), "raw disagreement")
    for role, pin in raw["artifacts"].items():
        c.token(role)
        c.blob(store, pin)
    result = c.decode(c.blob(store, proof["result"]))
    c.require(c.encode(record["measurements"]) == c.encode(result["observations"]), "observer mismatch")
    return record


def _persist(db, table, obj):
    c.require(table in ("admissions", "reports"), "table")
    data = c.encode(obj)
    db.execute("INSERT INTO " + table + " VALUES (?,?,?)", (obj["batch"], c.digest(data), data))


def run(store, authority, plan_sha, controller, ledger):
    """Call only from the independently authenticated, single-writer controller.

    open() must verify authorization, expected controller/observer, clock and live
    source checks before returning the source of attestations. No auto-resume.
    """
    plan, oracles = c.read_plan(store, plan_sha)
    seal = _check_envelope(store, authority, plan_sha, plan)
    batch = plan["batch"]
    db = sqlite3.connect(ledger, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS reports(batch TEXT PRIMARY KEY, sha TEXT UNIQUE, body BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS used(event TEXT PRIMARY KEY, execution TEXT UNIQUE, "
                   "receipt TEXT UNIQUE, result TEXT UNIQUE, seconds INTEGER, batch TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS admissions(batch TEXT PRIMARY KEY, sha TEXT UNIQUE, body BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS reserved(event TEXT PRIMARY KEY, execution TEXT UNIQUE, batch TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS stages(batch TEXT, rank INTEGER, evidence BLOB, "
                   "PRIMARY KEY(batch, rank))")
        c.require(not db.execute("SELECT 1 FROM reports WHERE batch=?", (batch,)).fetchone(), "batch used")
        _persist(db, "admissions", dict(batch=batch, authority=authority, plan=plan_sha))
        db.commit()
        c.require(controller.identity() == (seal["controller"], seal["observer"]), "untrusted channel")
        channel = controller.open(authority, plan_sha, c.encode(seal))
        rows = []
        earliest = plan["begin_ns"]
        seconds = 0
        for rank, cid in enumerate(plan["order"], 1):
            spec = plan["cases"][cid]
            now = c.integer(channel.now(plan["clock"]), 0)
            stop = now + spec["seconds"] * 10**9
            c.require(earliest <= now and stop <= plan["deadline_ns"], "insufficient window")
            c.require(seconds + spec["seconds"] <= plan["budget"], "no remaining budget")
            intent = dict(admission=authority, rank=rank, id=cid, begin=now, deadline=stop,
                          previous=c.digest(c.encode(rows[-1])) if rows else authority)
            lease = c.fields(channel.reserve(c.encode(intent)), "event execution")
            intent.update(event=c.token(lease["event"]), execution=c.token(lease["execution"]))
            db.execute("BEGIN IMMEDIATE")
            c.require(not db.execute("SELECT 1 FROM used WHERE event=? OR execution=?",
                                     (intent["event"], intent["execution"])).fetchone(), "prior usage")
            db.execute("INSERT INTO reserved VALUES (?,?,?)", (intent["event"], intent["execution"], batch))
            db.execute("INSERT INTO stages VALUES (?,?,?)", (batch, rank, c.encode(intent)))
            db.commit()
            response = c.fields(channel.observe(c.encode(intent)), "proof attestation")
            proof = response["proof"]
            row = c.evaluate(store, plan_sha, cid, spec, oracles[cid], proof, plan, rank, now)
            c.require(all(row[k] == intent[k] for k in ("execution", "event")), "unreserved execution")
            observed = c.integer(channel.now(plan["clock"]))
            c.require(row["end_ns"] <= stop and row["end_ns"] <= observed <= plan["deadline_ns"],
                      "late or future receipt")
            row["intent_plan"] = plan_sha
            row["start_ns"] = c.decode(c.blob(store, row["receipt"]))["start_ns"]
            _observation(store, response["attestation"], authority, plan, cid, proof, row, spec, seal)
            row["attestation"] = response["attestation"]
            row["intent"] = intent
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO used VALUES (?,?,?,?,?,?)",
                       (row["event"], row["execution"], row["receipt"], row["result"], row["charged_s"], batch))
            db.execute("UPDATE stages SET evidence=? WHERE batch=? AND rank=?", (c.encode(row), batch, rank))
            db.commit()
            rows.append(row)
            seconds += row["charged_s"]
            earliest = observed
            if row["decision"] == "OUT_OF_LIMIT":
                break
        report = dict(schema="qf-serial-report/1", kind=plan["kind"], batch=batch, admission=authority,
                      plan=plan_sha, rows=rows, seconds=seconds, pending=plan["order"][len(rows):],
                      decision="FAIL" if rows[-1]["decision"] == "OUT_OF_LIMIT" else "EVIDENCE_CONSISTENT")
        closing = c.digest(c.encode(report))
        db.execute("CREATE TABLE IF NOT EXISTS closing(batch TEXT PRIMARY KEY, proposal TEXT, receipt TEXT)")
        db.execute("INSERT INTO closing VALUES (?,?,NULL)", (batch, closing))
        receipt = channel.close(closing)
        closure = c.fields(c.decode(c.blob(store, receipt)), "report count seconds state")
        db.execute("UPDATE closing SET receipt=? WHERE batch=?", (receipt, batch))
        c.require(c.encode(closure) == c.encode(dict(report=c.digest(c.encode(report)), count=len(rows),
                                                   seconds=seconds, state="closed")), "unreconciled aggregate")
        report["closure"] = receipt
        _persist(db, "reports", report)
        return report
    finally:
        db.close()
