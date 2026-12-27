"""Offline contract tests. These doubles never invoke scientific workloads."""
import unittest
from unittest.mock import patch

import ci_031_closure as closure
import ci_031_final as final
import ci_031_publish as publish


class ClosureTests(unittest.TestCase):
    def test_exact_inventory(self):
        closure.verify_delta(list(closure.PRODUCER_PATHS))
        for paths in (list(closure.PRODUCER_PATHS)[:-1], list(closure.PRODUCER_PATHS)+["src/x"],
                      list(closure.PRODUCER_PATHS)+[next(iter(closure.PRODUCER_PATHS))]):
            with self.assertRaises(ValueError):
                closure.verify_delta(paths)

    def test_consumer_rejects_wrong_parent(self):
        with patch.object(closure, "rev", return_value="current"), \
             patch.object(closure, "git", return_value=b"other wrong"):
            with self.assertRaises(ValueError):
                closure.verify_consumer("head", "main", "working", "producer")

    def test_consumer_checks_both_merges(self):
        merges = {"main": ["base", "head"], "head": ["old", "producer"]}
        trees = {k: "new" for k in ("main", "head", "producer")}

        def revision(root, ref):
            return "main" if ref == "HEAD" else trees[ref.split("^")[0]]

        with patch.object(closure, "rev", side_effect=revision), patch.object(
                closure, "parents", side_effect=lambda ref: merges[ref]):
            closure.verify_consumer("head", "base", "old", "producer")
            for ref in trees:
                with patch.dict(trees, {ref: "wrong"}), self.assertRaises(ValueError):
                    closure.verify_consumer("head", "base", "old", "producer")
            for ref in merges:
                with patch.dict(merges, {ref: ["wrong"]}), self.assertRaises(ValueError):
                    closure.verify_consumer("head", "base", "old", "producer")

    def test_rejects_non_regular_producer(self):
        with patch.object(closure, "git", return_value=b"120000 blob ..."), self.assertRaises(ValueError):
            closure.regular_files("producer", ["link"])

    def test_selection_replays_only_untransferred(self):
        history = {"transfer": {"groups": {"engineering": {
            "a": {"disposition": "HISTORICAL_ONLY"}, "b": {"disposition": "TRANSFERRED"}
        }}}}
        with patch.object(final.c, "plan", return_value={"select": {"documentation": ["doc"]}}):
            selection = final.selection(history)
            self.assertEqual(selection.pop("engineering"), ["a"])
            self.assertEqual(selection.pop("documentation"), ["doc"])
            self.assertEqual(selection, {k: [v] for k, v in final.MESHES.items()})
            self.assertEqual(len(selection), 12)
            self.assertEqual(sum(final.CAPS.values()), 5760)


    def test_mesh_evidence_rejects_relabelled_cases_excess_time_and_failed_outcomes(self):
        key = "mesh01"
        nodes = [final.MESHES[key]]
        limits = final.limits(key)["limits"]
        record = dict(exit_code=0, elapsed_seconds=1.5, timed_out=False, violation=None,
                      remaining_processes=0, pids_current=0, memory_limit_bytes=2**32, memory_swap_limit_bytes=0,
                      pids_limit=64, cgroup_cleanup="removed", cpu_max="200000 100000",
                      scratch_limit_bytes=2**31, scratch_exhausted=False, artifact_budget_exceeded=False,
                      omitted_artifacts=[])
        row = dict(nodeid=nodes[0], seconds=1, outcome="PASS")
        files = {key+"-supervisor.json": final.c.canonical(record), key+"-pytest.log": b"test",
                 key+"-node-results.jsonl": final.c.canonical(row),
                 key+"-junit.xml": b"<testsuite><testcase/></testsuite>"}
        self.assertEqual(limits["seconds"], 180)
        self.assertEqual(final.group(files, key, {key: nodes})["results"], {nodes[0]: "PASS"})
        for name, value in (("supervisor.json", dict(record, elapsed_seconds=180.001)),
                            ("supervisor.json", dict(record, scratch_exhausted=True)),
                            ("node-results.jsonl", dict(row, outcome="FAIL")),
                            ("node-results.jsonl", dict(row, nodeid=final.MESHES["mesh02"]))):
            with self.assertRaises(ValueError):
                final.group(files | {key+"-"+name: final.c.canonical(value)}, key, {key: nodes})

    def test_reference_digest_cannot_promote_an_incomplete_result(self):
        ref = dict(status="PASS", run_id=7, head="head", science=final.SOURCE,
                   tests=final.r.TESTS, tests_tree=final.r.contract()["tests"]["tree"],
                   plan_sha256=final.r.PIN, reference_pass=5317,
                   reference_skipped={str(i): "omitted" for i in range(9)})
        spec = dict(reference=dict(manifest=dict(run_id=7, head="head")), transfers={})
        for altered in (dict(status="FAIL"), dict(reference_pass=5316), dict(reference_skipped={}),
                        dict(science="old"), dict(head="old"), dict(run_id=6)):
            bad = dict(ref, **altered)
            spec["reference_sha256"] = final.c.hashed(bad)
            with self.assertRaises(ValueError):
                final.verified_inputs(spec, bad)
        spec["reference_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            final.verified_inputs(spec, ref)

    def test_reconciliation_preserves_all_dispositions(self):
        history = final.inputs()["transfers"]
        evidence = {k: {"results": dict.fromkeys(nodes, "PASS")}
                    for k, nodes in final.selection(history).items()}
        fast = {"run_id": 2, "merge_sha": "synthetic"}
        mapping = final.reconcile(history, evidence, 3, fast)
        self.assertEqual(len(mapping["identifiers"]), 616)
        self.assertEqual(mapping["counts"], dict(EXECUTED=24, TRANSFERRED=36, FAST=36,
                                                 SEPARATE_QUALIFICATION=345, RESERVED=175))
        self.assertEqual(len(mapping["meshes"]), 12)
        self.assertTrue(all(x == dict(disposition="EXECUTED", run=3, source=final.SOURCE)
                            for x in mapping["meshes"].values()))
        for key in final.MESHES:
            good = evidence.pop(key)
            with self.assertRaises(ValueError):
                final.reconcile(history, evidence, 3, fast)
            evidence[key] = {"results": {final.MESHES[key]: "SKIP"}}
            with self.assertRaises(ValueError):
                final.reconcile(history, evidence, 3, fast)
            evidence[key] = good
        del evidence["engineering"]["results"][next(iter(evidence["engineering"]["results"]))]
        with self.assertRaises(ValueError):
            final.reconcile(history, evidence, 3, fast)

    def test_reader_approvals_bind_pr_and_push_separately(self):
        m = dict(pr=1, parents=["base", "branch"], sha="main", pr_merge="a"*40, tree="tree", final={},
                 readers={"pull_request": {"quality": 11}, "push": {"quality": 12}})
        pr = publish.reader_manifest(m, "pull_request", "quality")
        push = publish.reader_manifest(m, "push", "quality")
        self.assertEqual((pr["base"], pr["head"], pr["sha"]), ("base", "branch", "a"*40))
        self.assertEqual((push["before"], push["head"], push["sha"]), ("base", "branch", "main"))
        self.assertNotEqual(final.c.hashed(pr), final.c.hashed(push))
        with self.assertRaises(ValueError):
            publish.reader_manifest(dict(m, pr_merge="invalid"), "pull_request", "quality")

    def test_one_environment_per_deployment(self):
        doc = {"run_id": 1234}
        env = {"id": 26653248607, "name": "qf-fem-ci-approval"}
        receipt = {"comment": "Owner-authorized 0.3.1 identity " + final.c.hashed(doc),
                   "state": "approved", "user": {"login": publish.OWNER}, "environments": [env]}
        publish.verify_approvals([dict(receipt, environments=[env]*n) for n in (4, 2, 1)], doc)
        publish.verify_approvals([receipt], doc)
        for change in (dict(environments=[]), dict(environments=[env, dict(env, id=1)]),
                       dict(environments=[dict(env, name="wrong")]), dict(user={"login": "other"}),
                       dict(state="rejected"), dict(comment="different")):
            with self.assertRaises(ValueError):
                publish.verify_approvals([receipt, dict(receipt, **change)], doc)
        with self.assertRaises(ValueError):
            publish.verify_approvals([], doc)
        with self.assertRaises(ValueError):
            publish.verify_approvals([receipt], {"run_id": 1235})


if __name__ == "__main__":
    unittest.main()
