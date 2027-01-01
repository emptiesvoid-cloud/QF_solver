"""Software-only checks. No solver imports, simulation or qualification."""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from . import producer as c


def exercise(home):
    store = home / "objects"
    store.mkdir()

    def put(data):
        raw = data if isinstance(data, bytes) else c.encode(data)
        key = c.digest(raw)
        (store / key).write_bytes(raw)
        return key

    def fixture(change):
        def bad(name):
            return name == change

        clock = dict(source="1"*40, tree="2"*40, dependencies=put(b"runtime"), clock="host")
        order = ["sample", "refusal"]
        cases = {}
        for tag in order:
            support = dict(model=put(("model-"+tag).encode()), mesh=put(b"grid"))
            observations = dict(force=dict(unit="N", value=10))
            oracle = put(dict(id=tag, **support, units_system="SI", observations=observations))
            rule = dict(unit="N", op="close", abs=0, rel=0)
            refusal = dict(stage="input", exception="ValueError", code="INVALID")
            cases[tag] = dict(**support, generator=put(b"generator"), oracle=oracle, seconds=2,
                              expected="completed" if tag == "sample" else refusal, criteria=dict(force=rule))
        if bad("no_oracle"):
            (store / cases["sample"]["oracle"]).unlink()
        if bad("generator"):
            (store / cases["sample"]["generator"]).write_bytes(b"edited")
        if bad("empty"):
            cases["sample"]["criteria"] = {}
        kind = "native" if bad("native") else "synthetic"
        key = put(dict(schema="qf-ph/1", kind=kind, batch="test", **clock, units_system="SI",
                       begin_ns=0, deadline_ns=5000000000, order=order, cases=cases,
                       producer=c.digest(Path(c.__file__).read_bytes()), budget=3 if bad("budget") else 4))
        records = {}
        for rank, tag in enumerate(order, 1):
            spec = cases[tag]
            execution = "sample" if bad("reuse") else tag
            obs = dict(force=dict(value=11 if bad("outside") else 10, unit="kg" if bad("unit") else "N",
                                  available=not bad("unavailable")))
            result = dict(plan=key, id=tag, execution=execution, case_sha256=c.digest(c.encode(spec)),
                          model=spec["model"], mesh=spec["mesh"], generator=spec["generator"],
                          status="completed" if rank == 1 else "refused",
                          refusal=None if rank == 1 else refusal, observations={} if bad("missing") else obs)
            if bad("wrong_model"):
                result["model"] = spec["mesh"]
            if bad("unexpected") and rank == 2:
                result["status"] = "completed"
            if bad("extra"):
                obs["alien"] = obs["force"]
            rk = put(result)
            trace = put(dict(plan=key, execution=execution, id=tag, result=rk,
                             guard=None if bad("wrong_guard") else result["refusal"],
                             solve_started=rank == 1 or bad("late_rejection")))
            start = 0 if bad("overlap") else (rank-1)*1000000000
            rec = dict(plan=key, id=tag, execution=execution, event="same" if bad("event") else tag,
                       kind=kind, rank=rank, **clock, trace=trace, attempt=1, active=int(bad("active")),
                       timeout=bad("interrupt"), start_ns=start, end_ns=start+999999999,
                       charged_s=2 if bad("charge") else 1, result=rk)
            if bad("source"):
                rec["source"] = "a"*40
            if bad("wrong_rank"):
                rec["rank"] = 2
            records[tag] = dict(receipt=put(rec), result=rk)
        if bad("incomplete"):
            del records["sample"]
        if bad("missing_receipt"):
            del records["sample"]["receipt"]
        if bad("missing_result"):
            (store / records["sample"]["result"]).unlink()
        if bad("substitution"):
            records["refusal"]["result"] = records["sample"]["result"]
        return key, put(dict(plan=key, records=records))

    rows = []
    for name in ("generator no_oracle empty native budget reuse outside unit unavailable missing wrong_model "
                 "unexpected extra wrong_guard late_rejection overlap event active interrupt charge source "
                 "wrong_rank incomplete missing_receipt missing_result substitution valid").split():
        key, index = fixture(name)
        try:
            report = c.produce(store, key, index)
            actual = report["decision"]
            detail = report["rows"]
        except c.Invalid as exc:
            actual, detail = "HOLD", str(exc)
        expected = {"valid": "EVIDENCE_CONSISTENT", "outside": "FAIL"}.get(name, "HOLD")
        rows.append(dict(name=name, expected=expected, observed=actual, detail=detail))
        c.require(actual == expected, name)
    c.require(report["rows"][1]["decision"] == "EXPECTED_REFUSAL", "refusal classification")
    for raw in (b'{"x":0,"x":1}', b'1e-400', b'1.00000000000000001', b'NaN', b'Infinity'):
        try:
            c.decode(raw)
        except ValueError:
            rows.append(dict(name=raw.decode(), observed="HOLD"))
        else:
            raise AssertionError(raw)
    ledger = home / "ledger.sqlite"
    published = home / "report.json"
    published.write_bytes(c.encode(report))
    for action, args, expected in [
        ("insert", ["--ledger", ledger], 0), ("second", ["--ledger", ledger], 2),
        ("check", ["--verify", published], 0), ("contradiction", ["--verify", published], 2)
    ]:
        if action == "contradiction":
            (home / "tampered.json").write_bytes(c.encode(dict(report, seconds=0)))
            args[-1] = home / "tampered.json"
        run = subprocess.run([sys.executable, "-I", "-B", c.__file__, store, key, index, *args],
                             capture_output=True, timeout=10, check=False)
        rows.append(dict(name=action, observed=json.loads(run.stdout), code=run.returncode))
        c.require(run.returncode == expected, action)
    with sqlite3.connect(ledger) as db:
        c.require(db.execute("SELECT COUNT(*), SUM(seconds) FROM used").fetchone() == (2, 2), "double count")
    (home / "cases.json").write_bytes(c.encode(rows))
    return len(rows)
