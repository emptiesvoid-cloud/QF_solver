"""Synthetic-only tests of the 0.3.1 production controls. No dispatch or FEM."""
from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ci_031_producer as producer
from ci_031_checks import VERIFY_ALL
from ci_031_contract import OWNER, PIN, REPOSITORY, ROOT, SCIENCE, TESTS, canonical, contract, digest, rev, sha
from ci_031_convergence import PRODUCER, PUBLISH, profile, scope
from ci_031_doubles import supervision
from ci_031_publish import available, cells, target
from ci_verify_pr_identity import authenticate_manifest


def synthetic():
    p = profile()
    p.update(overlap=0, nested=[], counts={}, catalogues={})
    files = {}
    for i, key in enumerate(producer.KEYS):
        files[key+"-supervisor.json"] = canonical(supervision(producer.stage(i)))
        files[key+"-pytest.log"] = b"synthetic only"
        if key in ("build", "bundle"):
            continue
        nodes = p["wp14"] if not i else ["mock"]
        if i:
            p["catalogues"][key] = digest(canonical(nodes))
            p["counts"][key] = 1
        files[key+".json"] = canonical(dict.fromkeys(nodes, "PASS"))
    files["mitc4-pytest.log"] = (f"{'mock':38s} 0.0 1.0 PASS  synthetic\nGLOBAL STATUS: PASS\n").encode()
    files["docs_manifest.json"] = canonical(dict(profile="engineering", source_sha=TESTS,
                                               qualification_campaign=dict(status="PASS")))
    files["review_readiness.json"] = b'{"synthetic":true}'
    files["verify-all.json"] = canonical(dict(profile="engineering", scope="tet4-linear-static", status="PASS",
        command_count=5, passed_command_count=5, commands=[dict(command=["python", *c], return_code=0) for c in VERIFY_ALL]))
    spec = dict(head="a"*40, run_id=451, separate_budget_sha256=p["budget_sha256"], catalogues=p["catalogues"])
    return p, files, spec


class Gates(unittest.TestCase):
    def test_scope_and_order(self):
        p = profile()
        self.assertEqual(sum(producer.stage(i)["limits"]["seconds"] for i in range(7)), 13200)
        for override in ({}, {"overlap": 0}, {"nested": [], "overlap": 0}, {"minutes": [221]}, {"m2j": 1}):
            with self.assertRaises(ValueError):
                scope(p | override)
        scope(synthetic()[0])

    def test_signed_dispatch(self):
        p = profile()
        m = dict(event="workflow_dispatch", repository=REPOSITORY, run_attempt=1, ref="refs/heads/main",
                 sha=rev(ROOT, "HEAD"), science=SCIENCE, tests=TESTS, plan_sha256=PIN, m2j=0,
                 producer_sha256=sha(ROOT/PRODUCER), minutes=p["minutes"], budget_sha256=p["budget_sha256"],
                 catalogues=p["catalogues"], privacy_base_sha=p["reference"]["head"])
        e = dict(GITHUB_ACTOR=OWNER, GITHUB_TRIGGERING_ACTOR=OWNER, GITHUB_WORKFLOW_SHA=m["sha"],
                 GITHUB_WORKFLOW_REF=REPOSITORY+"/"+PRODUCER+"@"+m["ref"])
        ev = dict(inputs=dict(release_031_sha=m["sha"], privacy_base_sha=m["privacy_base_sha"], execute_engineering="false"))
        data = canonical(m)
        key = "test"*10
        sig = hmac.new(key.encode(), data, hashlib.sha256).hexdigest()
        producer.identity(authenticate_manifest(data, key, sig), e, ev)
        with self.assertRaises(ValueError):
            authenticate_manifest(data+b" ", key, sig)
        for field in m:
            with self.subTest(field=field), self.assertRaises(ValueError):
                producer.identity(m | {field: "other"}, e, ev)

    def test_receipts(self):
        p, files, spec = synthetic()
        with patch.object(producer, "profile", return_value=p):
            files["controls.json"] = canonical(producer.assemble(files, spec))
            producer.validate_bundle(files, spec)
            for name in files:
                with self.subTest(name=name), self.assertRaises((ValueError, KeyError)):
                    producer.validate_bundle({k: v for k, v in files.items() if k != name}, spec)
            for field, value in (("head", "b"*40), ("run_id", 9), ("separate_budget_sha256", "0"*64), ("catalogues", {})):
                with self.assertRaises((ValueError, KeyError)):
                    producer.validate_bundle(files, spec | {field: value})
            for name, value in (("benchmark.json", b'{"mock":"SKIPPED"}'), ("documentation.json", b'{"x":"PASS"}'),
                                ("mitc4-pytest.log", b"GLOBAL STATUS: PASS"), ("engineering-pytest.log", b"changed"),
                                ("review_readiness.json", b"{}"), ("verify-all.json", b"{}")):
                with self.assertRaises((ValueError, KeyError)):
                    producer.validate_bundle(files | {name: value}, spec)

    def test_interrupted(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            log = folder/"pytest.log"
            log.write_bytes(b"partial")
            for changes in (dict(timed_out=True), dict(remaining_processes=1), dict(exit_code=1),
                            dict(violation="oom"), dict(elapsed_seconds=901), dict(artifact_budget_exceeded=True)):
                (folder/"supervisor.json").write_bytes(canonical(supervision(producer.stage(0)) | changes))
                with self.assertRaises(ValueError):
                    producer.record(0, folder, folder)
                self.assertEqual(log.read_bytes(), b"partial")
                self.assertFalse((folder/"controls.json").exists())

    def test_release(self):
        p = profile()
        assets = contract()["sealed"]["assets"]
        cells(p, assets)
        for field in p["cells"][1]:
            q = profile()
            q["cells"][1][field] = "changed"
            with self.assertRaises(ValueError):
                cells(q, assets)
        head = rev(ROOT, "HEAD")
        env = dict(GITHUB_SHA=head, GITHUB_REPOSITORY=REPOSITORY, GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_REF="refs/heads/main", GITHUB_RUN_ATTEMPT="1", GITHUB_ACTOR=OWNER,
                   GITHUB_TRIGGERING_ACTOR=OWNER, GITHUB_WORKFLOW_REF=REPOSITORY+"/"+PUBLISH+"@refs/heads/main",
                   GITHUB_WORKFLOW_SHA=head, EXPECTED_HEAD=head, EXPECTED_TAG="a"*40)
        fetch = {"git/ref/heads/main": dict(object=dict(sha=head)),
                 "git/ref/tags/v0.3.1": dict(object=dict(sha="a"*40, type="tag")),
                 "git/tags/"+"a"*40: dict(tag="v0.3.1", sha="a"*40, object=dict(type="commit", sha=head))}
        target(env, fetch.__getitem__)
        for k in env:
            with self.assertRaises(ValueError):
                target(env | {k: "bad"}, fetch.__getitem__)
        with patch("urllib.request.urlopen"):
            with self.assertRaises(ValueError):
                available()


if __name__ == "__main__":
    unittest.main(verbosity=2)
