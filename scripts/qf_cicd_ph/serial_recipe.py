"""Software-only exchange with an inert controller. Reads the synthetic recipe."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from . import producer as c
from . import serial


def exercise(home):
    store = home / "objects"

    def put(data):
        raw = c.encode(data)
        key = c.digest(raw)
        (store / key).write_bytes(raw)
        return key

    def get(key):
        return c.decode(c.blob(store, key))

    base = c.decode((home / "report.json").read_bytes())
    original = get(base["plan"])
    original_inventory = get(base["inventory"])
    signer, observer = put("controller"), put("observer")

    class Channel:
        def identity(self):
            return signer, observer

        def open(self, authority, plan_sha, manifest):
            self.delivered = 0
            self.seconds = 0
            self.time = 0
            self.admission = authority
            self.plan = plan_sha
            return self

        def now(self, clock):
            self.reads = getattr(self, "reads", 0) + 1
            return self.time - int(scenario == "rollback" and self.reads == 3)

        def reserve(self, intent_bytes):
            cid = c.decode(intent_bytes)["id"]
            return dict(execution=cid, event="sample" if scenario == "duplicate" else cid)

        def observe(self, intent_bytes):
            intent = c.decode(intent_bytes)
            cid = intent["id"]
            self.delivered += 1
            if scenario == "interrupted":
                raise InterruptedError
            proof = original_inventory["records"][cid]
            result = get(proof["result"])
            result["plan"] = self.plan
            if scenario == "threshold":
                result["observations"]["force"]["value"] = 20
            key = put(result)
            receipt = get(proof["receipt"])
            trace = get(receipt["trace"])
            trace.update(plan=self.plan, result=key)
            receipt.update(plan=self.plan, result=key, trace=put(trace))
            if scenario == "duration" and self.delivered == 2:
                receipt["end_ns"] += 1_000_000_000
                receipt["charged_s"] = 2
            self.seconds += receipt["charged_s"]
            self.time = receipt["end_ns"] + 1
            proof = dict(receipt=put(receipt), result=key)
            run = receipt["execution"]
            captured = dict(force=dict(unit="N", available=True, value=20 if scenario == "threshold" else 10))
            if scenario == "raw_mismatch":
                captured["force"]["value"] = 9
            components = [dict(key="force", **captured["force"])]
            if scenario == "foreign_value":
                components[0]["value"] = 2
            if scenario == "no_points":
                components.clear()
            evidence = put(dict(id=cid, execution=run, plan=self.plan, model=result["model"],
                                mesh=result["mesh"], components=components))
            packet = put(dict(capture=evidence, id=cid, execution=run, model=result["model"],
                              mesh=result["mesh"], observations=captured))
            roles = dict(capture=evidence, measurements=packet)
            if scenario == "roles":
                del roles["capture"]
            raw = put(dict(id=cid, execution=run, artifacts=roles))
            record = dict(admission=self.admission, id=cid, execution=run, trace=receipt["trace"],
                          observer=observer, raw=raw, measurements=result["observations"], **proof)
            for k in ("source", "tree", "dependencies"):
                record[k] = receipt[k]
            for k in ("oracle", "generator", "model", "mesh"):
                record[k] = original["cases"][cid][k]
            for layer in ("inner", "outer"):
                record[layer] = put(dict(layer=layer, active=int(scenario == "live"), clock=receipt["clock"],
                                         execution=run, begin_ns=receipt["start_ns"], end_ns=receipt["end_ns"],
                                         state="completed-in-window"))
            if scenario in ("source", "mesh", "generator", "observer", "oracle", "tree", "dependencies"):
                record[scenario] = "0"*64
            if scenario == "substitution":
                record["outer"] = record["inner"]
            if scenario == "missing":
                record["raw"] = "0"*64
            if scenario == "contradiction":
                record["measurements"] = {}
            return dict(proof=proof, attestation=put(record))

        def close(self, report):
            if scenario == "closure_abort":
                raise InterruptedError
            return put(dict(report=report, count=self.delivered, seconds=self.seconds + int(scenario == "aggregate"),
                            state="closed"))

    log = []
    for scenario in ("valid threshold interrupted live source tree dependencies mesh generator observer oracle "
                     "substitution missing contradiction aggregate short rollback duplicate raw_mismatch roles duration no_points foreign_value closure_abort").split():
        ledger = home / (scenario + ".sqlite")
        plan = dict(original, deadline_ns=1) if scenario == "short" else original
        authority = put(dict(schema="qf-serial/1", protocol=c.digest(Path(serial.__file__).read_bytes()),
                             controller=signer, observer=observer, plan=put(plan), receipts="independent-observer-v1",
                             **{k: plan[k] for k in ["source", "tree", "dependencies", "kind"]}))
        channel = Channel()
        try:
            output = serial.run(store, authority, put(plan), channel, ledger)
            actual = output["decision"]
        except (c.Invalid, InterruptedError, sqlite3.IntegrityError) as exc:
            actual = "HOLD"
            output = {"reason": str(exc)}
        expected = {"valid": "EVIDENCE_CONSISTENT", "duration": "EVIDENCE_CONSISTENT", "threshold": "FAIL"}.get(scenario, "HOLD")
        c.require(expected == actual, scenario)
        c.require(channel.delivered == (2 if scenario in ("valid", "aggregate", "duration", "closure_abort") else 0 if scenario == "short" else 1),
                  "unexpected dispatch")
        if scenario == "duration":
            c.require(output["seconds"] == 3 and get(output["closure"])["seconds"] == 3, "cost")
        if scenario == "closure_abort":
            with sqlite3.connect(ledger) as db:
                c.require(db.execute("SELECT COUNT(*) FROM closing WHERE receipt IS NULL").fetchone()[0] == 1,
                          "missing close intent")
        if scenario == "interrupted":
            other = dict(original, batch="different")
            seal = put(dict(get(authority), plan=put(other)))
            probe = Channel()
            try:
                serial.run(store, seal, put(other), probe, ledger)
            except sqlite3.IntegrityError:
                c.require(probe.delivered == 0, "reused interrupted attempt")
            else:
                raise AssertionError("foreign batch replay")
        before = channel.delivered
        try:
            serial.run(store, authority, put(plan), channel, ledger)
        except (c.Invalid, sqlite3.IntegrityError):
            c.require(channel.delivered == before, "reopened admission")
        else:
            raise AssertionError("replay")
        log.append(dict(case=scenario, observed=actual, requests=before, replay="blocked", output=output))
    (home / "serial.json").write_text(json.dumps(log, allow_nan=False, indent=2), encoding="utf-8")
    return len(log)
