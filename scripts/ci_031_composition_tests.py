"""Non-mechanical end-to-end proofs with synthetic job payloads."""
from __future__ import annotations

import copy
from unittest import TestCase, main
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import ci_031_composition as c
from ci_031_contract import canonical, git, ROOT, TESTS
from ci_031_doubles import supervision


def synthetic():
    p = c.plan()
    ledger = {"stages": []}
    for key, info in p["transfer"]["stages"].items():
        skips = p["transfer"]["omissions"] if key == "remaining-software" else {}
        ledger["stages"].append(dict(stage=key, result="PASS", attempt=1, skipped=skips, failed=[],
            passed=info["count"]-len(skips), evidence={"node-results.jsonl": info["node_results"]}))
    signed = dict(sha="a"*40, run_id=888, governance_delta={"tree": "b"*40})
    files = {"admission.json": canonical(signed), "runtime.json": b'{"test":true}'}
    for key in c.KEYS:
        files[key+"-supervisor.json"] = canonical(supervision(c.limits(key)))
        files[key+"-pytest.log"] = b"synthetic"
        if key in p["select"]:
            nodes = p["select"][key]
            files[key+"-node-results.jsonl"] = b"\n".join(
                canonical(dict(nodeid=n, seconds=0.1, outcome="PASS")) for n in nodes)
            files[key+"-junit.xml"] = b"<testsuite>"+b"<testcase/>"*len(nodes)+b"</testsuite>"
        else:
            args = c.CLI if key == "cli" else [["qf_solver.py", "verify"]]
            files[key+"-coverage.json"] = canonical([dict(argv=a, code=0) for a in args])
    files["mitc4-pytest.log"] = ("".join(f"{n:38s} 0.0 1.0 PASS  synthetic\n" for n in p["mitc4"])
                                  + "GLOBAL STATUS: PASS\n").encode()
    return p, ledger, signed, files


class Composition(TestCase):
    def test_remaining_is_not_a_release_receipt(self):
        p, ledger, m, files = synthetic()
        m.update(disposition="ENGINEERING_FAILED_NO_PROMOTION", prior_failure=c.FAILED_RUN, tail_failure=c.TAIL_RUN,
                 caps={k: p["caps"][k] for k in c.REMAINING})
        tail = {}
        for k in c.REMAINING:
            c.check_remaining(m, k)
            tail.update({n: b for n, b in files.items() if n.startswith(k+"-")})
            c.validate_group(tail, k, p)
        for k in ("wp14", "mitc4", "engineering", "reference", "cli", "benchmark"):
            with self.assertRaises(ValueError):
                c.check_remaining(m, k)
        for change in (dict(prior_failure=1), dict(tail_failure=1), dict(disposition="PASS"), dict(caps=p["caps"])):
            with self.assertRaises(ValueError):
                c.check_remaining(m | change, "documentation")
        with self.assertRaises(ValueError):
            c.assemble(tail, m, ledger, "mock")

    def test_inventory(self):
        p, ledger, _, _ = synthetic()
        receipt = c.reuse(p, ledger)
        self.assertEqual(receipt["transferred_pass"], 5311)
        self.assertEqual(len(receipt["omissions"]), 9)
        for k, expected in p["transfer"]["requirements"].items():
            self.assertEqual(c.digest(git(ROOT, "show", TESTS+":"+k)), expected)
        for change in (dict(attempt=2), dict(tests="e"*40), dict(m2j=1), dict(extra={}), dict(caps={})):
            with self.assertRaises((KeyError, ValueError)):
                c.reuse(p | change, ledger)
        bad = copy.deepcopy(p)
        bad["select"]["engineering"][0] = next(iter(receipt["omissions"]))
        with self.assertRaises(ValueError):
            c.reuse(bad, ledger)
        for field in ("passed", "skipped", "failed", "attempt", "result"):
            bad = copy.deepcopy(ledger)
            next(s for s in bad["stages"] if s["stage"] == "remaining-software")[field] = {} if field == "skipped" else 999
            with self.assertRaises(ValueError):
                c.reuse(p, bad)

    def test_signing(self):
        key = Ed25519PrivateKey.generate()
        p = dict(public_key=key.public_key().public_bytes_raw().hex())
        m = dict(run_id=123, sha="a"*40, event="workflow_dispatch", attempt=1, plan=c.LOCK)
        envelope = dict(manifest=m, signature=key.sign(canonical(m)).hex())
        self.assertEqual(c.verify_signed(envelope, p), m)
        for k in m:
            with self.assertRaises(InvalidSignature):
                c.verify_signed(envelope | dict(manifest=m | {k: "altered"}), p)

    def test_receipt(self):
        p, ledger, m, files = synthetic()
        files["controls.json"] = canonical(c.assemble(files, m, ledger, "mock"))
        c.validate_bundle(files, m, ledger, "mock")
        for key in files:
            with self.assertRaises((ValueError, KeyError)):
                c.validate_bundle({k: v for k, v in files.items() if k != key}, m, ledger, "mock")
        for key in ("run_id", "sha"):
            with self.assertRaises(ValueError):
                c.validate_bundle(files, m | {key: 999}, ledger, "mock")
        for key in ("engineering", "wp14", "documentation", "benchmark"):
            name = key+"-node-results.jsonl"
            for value in (b"FAIL", b"SKIPPED", b"NOT_RUN"):
                with self.assertRaises(ValueError):
                    c.validate_bundle(files | {name: files[name].replace(b'"PASS"', b'"'+value+b'"', 1)}, m, ledger, "mock")
        for field in ("timed_out", "artifact_budget_exceeded", "pids_current", "scratch_exhausted"):
            name = "wp14-supervisor.json"
            with self.assertRaises(ValueError):
                c.validate_bundle(files | {name: canonical(c.decode(files[name]) | {field: True})}, m, ledger, "mock")
        with self.assertRaises(ValueError):
            c.validate_bundle(files | {"cli-pytest.log": b"altered"}, m, ledger, "mock")

    def test_reader(self):
        p, ledger, m, files = synthetic()
        m["fast"] = {}
        m["reference"] = p["reference"]
        files["controls.json"] = canonical(c.assemble(files, m, ledger, "mock"))
        spec = dict(event="workflow_dispatch", workflow=c.PRODUCER, name="qf031-controls-888-1",
                    run_id=888, composition=c.LOCK, head=m["sha"])
        manifest = m | dict(extended=dict.fromkeys(c.STEPS, spec))
        with (patch.object(c, "transfer", return_value=m["governance_delta"]), patch.object(c, "git", side_effect=lambda root, *a: b"" if a[0] == "merge-base" else git(root, *a)),
              patch.object(c, "artifact", return_value=files), patch.object(c, "dispatch", return_value=m),
              patch.object(c, "verify_signed", return_value=m), patch.object(c, "check_reference", return_value=ledger),
              patch.object(c, "verify_fast", return_value="mock")):
            for group in c.STEPS:
                c.verify(manifest, group)
            for k in ("event", "workflow", "name", "composition", "run_id"):
                bad = dict.fromkeys(c.STEPS, spec | {k: "other"})
                with self.assertRaises(ValueError):
                    c.verify(manifest | dict(extended=bad), c.ENGINEERING)


if __name__ == "__main__":
    main(verbosity=2)
