"""Non-producing admission and evidence doubles. No solver imports or network calls."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import hmac
from pathlib import Path
import secrets
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from ci_031_r6_contract import OWNER, REPOSITORY, canonical  # noqa: E402
from qf_cicd_release import complement as c  # noqa: E402
from qf_cicd_release import complement_event as ev  # noqa: E402
from qf_cicd_release import complement_results as results  # noqa: E402
from qf_cicd_release import complement_worker as worker  # noqa: E402


def sources():
    groups = {k: [f"tests/test_{k}.py::test_required"] for k in c.TEST_GROUPS}
    groups["benchmark"].append("tests/test_benchmark.py::test_two")
    groups.update(cli=list(c.CLI_ROUTES), mitc4=["observable"])
    caps = dict.fromkeys(groups, 10)
    return c.batches(groups, caps)


def fixtures(batches):
    files = {}
    for batch in batches:
        prefix = f"{batch['group']}-{batch['ordinal']}/"
        sup = dict(exit_code=0, timed_out=False, violation=None, remaining_processes=0, pids_current=0,
                   memory_limit_bytes=c.LIMITS["memory_bytes"], memory_swap_limit_bytes=0,
                   pids_limit=c.LIMITS["pids"], cgroup_cleanup="removed", cpu_max="200000 100000",
                   scratch_limit_bytes=c.LIMITS["scratch_bytes"], scratch_exhausted=False,
                   artifact_budget_exceeded=False, omitted_artifacts=[], elapsed_seconds=1.0)
        files[prefix+"supervisor.json"] = canonical(sup)
        files[prefix+"pytest.log"] = b"synthetic"
        if batch["unit"] == "pytest":
            node, = batch["selected"]
            row = dict(nodeid=node, outcome="PASS", seconds=0.1)
            files[prefix+"node-results.jsonl"] = canonical(row)
            module, test = node.split("::")
            case = f'<testcase classname="{module[:-3].replace("/", ".")}" name="{test}"/>'
            files[prefix+"junit.xml"] = f"<testsuite>{case}</testsuite>".encode()
        else:
            files[prefix+"coverage.json"] = canonical([dict(argv=a, code=0) for a in batch["selected"]])
            if batch["group"] == "mitc4":
                files[prefix+"pytest.log"] = (
                    f"{'observable':38} 1.0 2.0 PASS synthetic\nGLOBAL STATUS: PASS\n".encode()
                )
    return files


def observation():
    user = dict(login=OWNER, id=ev.OWNER_ID, type="User")
    repo = dict(full_name=REPOSITORY, id=ev.REPOSITORY_ID)
    now = datetime(2030, 1, 1, 1, tzinfo=timezone.utc)
    window = dict(after="2030-01-01T00:00:00Z", until="2030-01-01T03:00:00Z")
    identity = dict(pr=1, run_id=2, base="a"*40, head="b"*40, sha="c"*40, version="1.2.3", window=window)
    replies = {
        "pulls/1": dict(number=1, state="open", draft=False, user=dict(login=ev.CONTRIBUTOR, type="Bot"),
                        base=dict(repo=repo, ref="working_1.2.3", sha=identity["base"]),
                        head=dict(repo=repo, ref="release/complement-1.2.3", sha=identity["head"]),
                        merge_commit_sha=identity["sha"]),
        "pulls/1/reviews?per_page=100": [dict(id=3, user=user, state="APPROVED", commit_id=identity["head"],
                                               submitted_at="2030-01-01T00:01:00Z")],
        "issues/1/events?per_page=100": [dict(id=4, event="ready_for_review", actor=user,
                                              created_at="2030-01-01T00:02:00Z")],
        "actions/runs/2": dict(id=2, run_attempt=1, head_sha=identity["head"], path=c.WORKFLOW,
                               repository=repo, head_repository=repo, pull_requests=[{"number": 1}],
                               head_branch="release/complement-1.2.3",
                               event="pull_request", status="in_progress", actor=user, triggering_actor=user,
                               created_at="2030-01-01T00:02:03Z"),
    }
    return replies, identity, now


class ComplementTests(unittest.TestCase):
    def test_pinned_history_already_available(self):
        with patch.object(ev.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                patch.object(ev, "rev", side_effect=[ev.WP04F_COMMIT, ev.WP04F_TREE]):
            ev.ensure_history(Path("."), ev.WP04F_COMMIT, ev.WP04F_TREE)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-2:], ["-e", ev.WP04F_COMMIT+"^{commit}"])

    def test_pinned_history_missing_and_wrong_tree(self):
        absent = subprocess.CompletedProcess([], 128)
        with patch.object(ev.subprocess, "run", side_effect=[absent, subprocess.CompletedProcess([], 0)]) as run, \
                patch.object(ev, "rev", side_effect=[ev.WP04F_COMMIT, ev.WP04F_TREE]):
            ev.ensure_history(Path("."), ev.WP04F_COMMIT, ev.WP04F_TREE)
        self.assertEqual(run.call_count, 2)
        fetch = run.call_args.args[0]
        self.assertEqual(fetch[-2:], ["https://github.com/"+REPOSITORY+".git", ev.WP04F_COMMIT])
        self.assertTrue({"--no-write-fetch-head", "--no-tags", "--no-recurse-submodules"} <= set(fetch))
        self.assertTrue(run.call_args.kwargs["check"])
        self.assertIn("credential.helper=", fetch)
        self.assertIn("http.extraHeader=", fetch)
        with patch.object(ev.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)), \
                patch.object(ev, "rev", side_effect=[ev.WP04F_COMMIT, "0"*40]), self.assertRaises(ValueError):
            ev.ensure_history(Path("."), ev.WP04F_COMMIT, ev.WP04F_TREE)

    def test_history_refuses_untrusted_inputs_and_failed_fetch(self):
        with patch.object(ev.subprocess, "run") as run:
            for revision in ("main", "0"*40, "--upload-pack=x"):
                with self.assertRaises(ValueError):
                    ev.ensure_history(Path("."), revision, ev.WP04F_TREE)
            with patch.object(Path, "read_bytes", return_value=b"{}"), self.assertRaises(ValueError):
                ev.check_wp04f(Path("."))
            run.assert_not_called()
        with patch.object(ev.subprocess, "run", side_effect=[
                subprocess.CompletedProcess([], 128), subprocess.CalledProcessError(128, ["git"])]), \
                self.assertRaises(subprocess.CalledProcessError):
            ev.ensure_history(Path("."), ev.WP04F_COMMIT, ev.WP04F_TREE)

    def test_historical_blob_and_inventory_must_match(self):
        blob = "1"*40
        audit = dict(audit_sha=ev.WP04F_COMMIT,
                     provenance={"original_failure_preservation": {"summary_git_blob_at_audit_sha": blob}},
                     source_audit={"source_files": [{"path": "src/example.py", "git_blob_sha": blob}],
                                   "evidence_record_digests": {"record": "2"*64,
                                                               "qualification/0_2_9/wp04d/h3_raw.npz": "3"*64}})
        data = canonical(audit)
        with patch.object(Path, "read_bytes", return_value=data), \
                patch.object(ev, "WP04F_SHA256", hashlib.sha256(data).hexdigest()), \
                patch.object(ev, "ensure_history"), patch.object(ev, "git") as git, patch.object(ev, "rev") as rev:
            rev.return_value = "0"*40
            with self.assertRaisesRegex(ValueError, "historical blob"):
                ev.check_wp04f(Path("."))
            rev.return_value = blob
            git.return_value = b""
            with self.assertRaisesRegex(ValueError, "historical evidence"):
                ev.check_wp04f(Path("."))
            git.return_value = b"record\0"
            ev.check_wp04f(Path("."))

    def test_exact_observation_and_signed_bytes(self):
        replies, identity, now = observation()
        identity.update(ev.live(replies.__getitem__, identity, now))
        self.assertEqual((identity["review"], identity["ready"]), (3, 4))
        identity["probe_sha256"] = "e"*64
        raw, key = canonical(identity), secrets.token_hex(32)
        tag = hmac.new(key.encode(), raw, hashlib.sha256).hexdigest()
        self.assertEqual(ev.authenticated((raw, key, tag), identity), hashlib.sha256(raw).hexdigest())
        for change in (dict(run_id=3), dict(head="c"*40), dict(ready=5), dict(probe_sha256="b"*64)):
            with self.assertRaises(ValueError):
                ev.authenticated((raw, key, tag), {**identity, **change})
        with self.assertRaises(ValueError):
            ev.authenticated((raw, secrets.token_hex(32), tag), identity)
        for modify in (
            lambda z: z["pulls/1"]["head"].update(sha="c"*40),
            lambda z: z["pulls/1"]["base"].update(ref="main"),
            lambda z: z["actions/runs/2"].update(run_attempt=2),
            lambda z: z["actions/runs/2"].update(pull_requests=[{"number": 2}]),
            lambda z: z["actions/runs/2"].update(head_branch="other"),
            lambda z: z["actions/runs/2"]["head_repository"].update(id=0),
            lambda z: z["actions/runs/2"].update(created_at="2030-01-01T00:09:00Z"),
            lambda z: z["issues/1/events?per_page=100"].append(dict(event="convert_to_draft")),
            lambda z: z["pulls/1/reviews?per_page=100"].clear(),
            lambda z: z["pulls/1/reviews?per_page=100"][0].update(state="DISMISSED"),
            lambda z: z["pulls/1/reviews?per_page=100"][0].update(submitted_at="2030-01-01T00:03:00Z"),
        ):
            changed = copy.deepcopy(replies)
            modify(changed)
            with self.assertRaises(ValueError):
                ev.live(changed.__getitem__, identity, now)
        with self.assertRaises(ValueError):
            ev.live(replies.__getitem__, identity, now.replace(day=2))

    def test_manifest_git_read_is_exact_and_root_bound(self):
        import shutil

        root = Path.cwd().resolve()
        git = shutil.which("git")
        self.assertIsNotNone(git)
        allowed = worker._permitted_process
        command = [git, "status", "--porcelain"]
        self.assertTrue(allowed(git, command, root, root))
        self.assertFalse(allowed(git, command, root.parent, root))
        for args in (["status"], ["status", "--porcelain", "--ignored"], ["status", "-s"],
                     ["-C", str(root), "status", "--porcelain"], ["restore", "."]):
            self.assertFalse(allowed(git, [git, *args], root, root))

    def test_cli_child_uses_checked_directory(self):
        args = list(worker.CLI[0])
        with patch.object(worker.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                patch.object(worker, "save"):
            self.assertEqual(worker._run_cli([args], Path("scratch")), 0)
        run.assert_called_once_with([sys.executable, "-B", *args], cwd=Path.cwd(), check=False)

    def test_reviewed_child_commands(self):
        root = Path.cwd().resolve()
        py = sys.executable
        allowed = worker._permitted_process
        for args in worker.CLI:
            self.assertTrue(allowed(py, [py, "-B", *args], None, root))
            self.assertFalse(allowed(py, [py, "-B", *args], root.parent, root))
            self.assertFalse(allowed(py, [py, "-B", *args], None, root / "other"))
        self.assertFalse(allowed(py, [py, "-c", "pass"], root, root))
        scratch = root / "scratch"
        model = root / "examples/rbe2_rigid_arm.json"
        with patch.dict("os.environ", {"QF_RELEASE_EVIDENCE": str(scratch)}):
            argv = [py, "qf_solver.py", "solve", "--input", model,
                    "--output", scratch / "rbe2_result.json", "--overwrite"]
            self.assertTrue(allowed(py, argv, root, root))
            for i, bad in [(4, root / "other.json"), (6, root / "rbe2_result.json"), (7, "--other")]:
                changed = argv.copy()
                changed[i] = bad
                self.assertFalse(allowed(py, changed, root, root))

    @unittest.skipUnless(hasattr(sys, "monitoring"), "requires the Linux producer Python version")
    def test_refusal_survives_caught_exception(self):
        with self.assertRaisesRegex(RuntimeError, "Excluded campaign"):
            with worker.scope_guard():
                with self.assertRaises(RuntimeError):
                    subprocess.run([sys.executable, "-c", "pass"], check=False)
        self.assertIsNone(worker._audit_state)

    def test_budget_and_dependency_identity(self):
        reserve = c.JOB_SECONDS + c.PROBE_SECONDS
        budget = dict(limit_s=2*reserve, ci_limit_s=reserve, remaining_s=reserve,
                      ci_remaining_s=reserve, max_work_s=c.WORK_SECONDS)
        c.check_budget(budget)
        for key in ("remaining_s", "ci_remaining_s"):
            with self.assertRaises(ValueError):
                c.check_budget({**budget, key: reserve - 1})
        with self.assertRaises(ValueError):
            c.check_budget({**budget, "max_work_s": c.WORK_SECONDS+1})
        node = "tests/test_a.py::test_one"
        data = {"files": {"tests/test_a.py": "a"*64, "tests/helper.py": "b"*64},
                "nodes": {node: [["mechanics"], [0]]}}
        self.assertEqual(c.unpack_dependencies(data, {node})[node]["dependencies"], {"tests/helper.py": "b"*64})
        for indices in ([], [-1], [True], [0, 0], [2]):
            with self.assertRaises(ValueError):
                c.unpack_dependencies({**data, "nodes": {node: [["mechanics"], indices]}}, {node})
        for version in ("1.2.3", "2.0.0"):
            self.assertEqual(c.request_path(version), f".github/release-data/{version}/complement.json")

    def test_mandatory_results_and_aggregate_limits(self):
        batches = sources()
        files = fixtures(batches)
        observed = results.validate_all(batches, files, c.LIMITS)
        self.assertEqual(observed["cases"], 5)
        self.assertFalse(observed["promotion"])
        for path in files:
            with self.assertRaises(ValueError):
                results.validate_all(batches, {k: v for k, v in files.items() if k != path}, c.LIMITS)
        for path, old, new in (
            ("engineering-1/node-results.jsonl", b"PASS", b"FAIL"),
            ("documentation-1/node-results.jsonl", b"PASS", b"SKIPPED"),
            ("wp14-1/junit.xml", b"/>", b"><failure/></testcase>"),
            ("cli-1/coverage.json", b'"code":0', b'"code":1'),
            ("cli-1/coverage.json", b"verify", b"verify-all"),
            ("mitc4-1/pytest.log", b"PASS synthetic", b"FAIL synthetic"),
            ("benchmark-1/supervisor.json", b'"timed_out":false', b'"timed_out":true'),
        ):
            self.assertIn(old, files[path])
            with self.assertRaises(ValueError):
                results.validate_all(batches, {**files, path: files[path].replace(old, new)}, c.LIMITS)
        adjusted = {k: v.replace(b'"elapsed_seconds":1.0', b'"elapsed_seconds":6.0')
                    if k.startswith("benchmark-") else v for k, v in files.items()}
        with self.assertRaises(ValueError):
            results.validate_all(batches, adjusted, c.LIMITS)


if __name__ == "__main__":
    unittest.main()
