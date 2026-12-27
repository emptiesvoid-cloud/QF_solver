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

    def test_consumer_rejects_changed_tree(self):
        with patch.object(closure, "rev", side_effect=["current", "tree-a", "tree-b"]), \
             patch.object(closure, "git", return_value=b"main head"):
            with self.assertRaises(ValueError):
                closure.verify_consumer("head", "main", "working", "producer")

    def test_consumer_checks_both_merges(self):
        def parents(root, *args):
            return {"current": b"main head", "head": b"working producer"}[args[-1]]
        with patch.object(closure, "rev", side_effect=["current", "tree", "tree", "tree", "tree"]), \
             patch.object(closure, "git", side_effect=parents):
            closure.verify_consumer("head", "main", "working", "producer")

    def test_selection_replays_only_untransferred(self):
        history = {"transfer": {"groups": {"engineering": {
            "a": {"disposition": "HISTORICAL_ONLY"}, "b": {"disposition": "TRANSFERRED"}
        }}}}
        with patch.object(final.c, "plan", return_value={"select": {"documentation": ["doc"]}}):
            self.assertEqual(final.selection(history), {"engineering": ["a"], "documentation": ["doc"]})


    def test_reference_digest_cannot_promote_an_incomplete_result(self):
        ref = dict(status="PASS", run_id=7, head="head", science=final.SOURCE,
                   tests=final.r.TESTS, tests_tree=final.r.contract()["tests"]["tree"],
                   plan_sha256=final.r.PIN, reference_pass=5311,
                   reference_skipped={str(i): "omitted" for i in range(9)})
        spec = dict(reference=dict(manifest=dict(run_id=7, head="head")), transfers={})
        for altered in (dict(status="FAIL"), dict(reference_pass=5310), dict(reference_skipped={}),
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


if __name__ == "__main__":
    unittest.main()
