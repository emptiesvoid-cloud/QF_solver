"""Offline contract tests for the terminal checks."""

from copy import deepcopy
from pathlib import Path
import unittest

from verify import (
    IncompleteResults,
    VerificationError,
    all_pages,
    commit_identity,
    read_json,
    verify_check_runs,
    verify_current_pull,
    verify_dependencies,
    verify_jobs,
    verify_metadata,
)


REPO = "emptiesvoid-cloud/QF_solver"
REPO_API = f"https://api.github.com/repos/{REPO}"
CONTEXT = "qf-030-l01-complete"
HEAD = "1" * 40
BASE = "2" * 40
MERGE = "3" * 40
TREE = "4" * 40
RUN = 17
ATTEMPT = 2
SUITE = 91
CATALOG = read_json(Path(__file__).with_name("checks-0.3.0.json"))
WORKFLOW = next(check for check in CATALOG["checks"] if check["context"] == CONTEXT)


def job(name, check_id):
    return {
        "name": name, "id": check_id, "status": "completed", "conclusion": "success",
        "run_id": RUN, "run_attempt": ATTEMPT, "head_sha": HEAD,
        "check_run_url": f"{REPO_API}/check-runs/{check_id}",
    }


class JobTests(unittest.TestCase):
    def setUp(self):
        names = WORKFLOW["expected_job_names"] + [CONTEXT]
        self.jobs = [job(name, index) for index, name in enumerate(names, 1)]
        self.jobs[-1].update(status="in_progress", conclusion=None)
        self.checks = [
            {**entry, "check_suite": {"id": SUITE}, "app": CATALOG["github_app"].copy()}
            for entry in self.jobs
        ]

    def verify_jobs(self):
        return verify_jobs(self.jobs, CONTEXT, WORKFLOW["expected_job_names"], RUN, ATTEMPT, HEAD)

    def verify_checks(self):
        return verify_check_runs(
            self.jobs, self.checks, CATALOG["github_app"], SUITE, HEAD, REPO_API, CONTEXT
        )

    def test_exact_catalogues_for_all_workflows(self):
        for workflow, count in zip(CATALOG["checks"], (1, 8, 26), strict=True):
            with self.subTest(context=workflow["context"]):
                names = workflow["expected_job_names"]
                self.assertEqual(len(names), count)
                jobs = [job(name, index) for index, name in enumerate(names, 1)]
                terminal = job(workflow["context"], count + 1)
                terminal.update(status="in_progress", conclusion=None)
                verify_jobs(jobs + [terminal], workflow["context"], names, RUN, ATTEMPT, HEAD)
                with self.assertRaises(IncompleteResults):
                    verify_jobs(jobs, workflow["context"], names, RUN, ATTEMPT, HEAD)

    def test_rejects_missing_job(self):
        self.jobs.pop(0)
        with self.assertRaisesRegex(IncompleteResults, "Jobs missing"):
            self.verify_jobs()

    def test_rejects_duplicate_name_or_id(self):
        for field in ("name", "id"):
            with self.subTest(field=field):
                original = self.jobs[0][field]
                self.jobs[0][field] = self.jobs[1][field]
                with self.assertRaisesRegex(VerificationError, "Duplicate"):
                    self.verify_jobs()
                self.jobs[0][field] = original

    def test_rejects_unexpected_name(self):
        self.jobs[0]["name"] += "-extra"
        with self.assertRaisesRegex(VerificationError, "Unexpected jobs"):
            self.verify_jobs()

    def test_rejects_every_non_success_conclusion_and_pending(self):
        for status, conclusion in (
            ("completed", "skipped"), ("completed", "neutral"), ("completed", "cancelled"),
            ("completed", "failure"), ("queued", None), ("in_progress", None),
        ):
            with self.subTest(status=status, conclusion=conclusion):
                self.jobs[0].update(status=status, conclusion=conclusion)
                with self.assertRaisesRegex(VerificationError, f"{status} / {conclusion}"):
                    self.verify_jobs()

    def test_rejects_other_run_attempt_and_commit(self):
        for field, corrupt in (("run_id", RUN + 1), ("run_attempt", ATTEMPT - 1), ("head_sha", MERGE)):
            with self.subTest(field=field):
                original = self.jobs[0][field]
                self.jobs[0][field] = corrupt
                with self.assertRaisesRegex(VerificationError, "wrong run, attempt or commit"):
                    self.verify_jobs()
                self.jobs[0][field] = original

    def test_matches_check_ids_and_publisher(self):
        self.verify_checks()
        self.checks[-1]["app"]["id"] = 1
        with self.assertRaisesRegex(VerificationError, "unexpected check publisher"):
            self.verify_checks()

    def test_rejects_checks_on_other_sha_and_non_success(self):
        self.checks[0]["head_sha"] = MERGE
        with self.assertRaisesRegex(VerificationError, "wrong check identity"):
            self.verify_checks()
        self.checks[0].update(head_sha=HEAD, conclusion="neutral")
        with self.assertRaisesRegex(VerificationError, "did not conclude successfully"):
            self.verify_checks()

    def test_rejects_missing_checks_even_if_jobs_succeed(self):
        self.checks.pop()
        with self.assertRaises(IncompleteResults):
            self.verify_checks()


class IdentityTests(unittest.TestCase):
    def setUp(self):
        repo = {"full_name": REPO}
        self.event = {"pull_request": {
            "number": 123, "base": {"ref": "0.3.0", "repo": repo},
            "head": {"sha": HEAD, "repo": repo},
        }}
        self.record = {
            "id": RUN, "run_attempt": ATTEMPT, "event": "pull_request",
            "workflow_id": WORKFLOW["workflow_id"], "path": WORKFLOW["workflow_path"],
            "head_sha": HEAD, "check_suite_id": SUITE, "repository": repo, "head_repository": repo,
        }

    def test_workflow_attempt_identity(self):
        def verify(record):
            verify_metadata(record, run_id=RUN, attempt=ATTEMPT, workflow=WORKFLOW,
                            repository=REPO, event="pull_request", head=HEAD)

        verify(self.record)
        for key, wrong in (
            ("workflow_id", 1), ("head_sha", MERGE), ("path", ".github/workflows/other.yml"),
            ("run_attempt", ATTEMPT - 1), ("event", "workflow_dispatch"), ("id", RUN + 1),
        ):
            with self.subTest(key=key):
                with self.assertRaisesRegex(VerificationError, key):
                    verify({**self.record, key: wrong})

    def test_execution_commit_and_internal_pr(self):
        identity = commit_identity(
            "pull_request", self.event, REPO, "0.3.0", MERGE, [MERGE, TREE, BASE, HEAD]
        )
        self.assertEqual(identity, (HEAD, TREE, BASE, 123))
        with self.assertRaisesRegex(VerificationError, "synthetic merge parents"):
            commit_identity("pull_request", self.event, REPO, "0.3.0", MERGE, [MERGE, TREE, HEAD])
        fork = deepcopy(self.event)
        fork["pull_request"]["head"]["repo"]["full_name"] = "elsewhere/QF_solver"
        with self.assertRaisesRegex(VerificationError, "internal pull request"):
            commit_identity("pull_request", fork, REPO, "0.3.0", MERGE, [MERGE, TREE, BASE, HEAD])

    def test_push_commit_matches_after(self):
        payload = {"ref": "refs/heads/0.3.0", "after": HEAD}
        identity = commit_identity("push", payload, REPO, "0.3.0", HEAD, [HEAD, TREE, BASE])
        self.assertEqual(identity, (HEAD, TREE, None, None))
        with self.assertRaisesRegex(VerificationError, "Push identity"):
            commit_identity("push", payload, REPO, "0.3.0", MERGE, [MERGE, TREE, BASE])

    def test_advanced_base_and_changed_head_rejected(self):
        def get(path, base=BASE, head=HEAD):
            if path == "/pulls/123":
                return {"state": "open", "head": {"sha": head}, "base": {"ref": "0.3.0"}}, ""
            self.assertEqual(path, "/git/ref/heads/0.3.0")
            return {"object": {"sha": base}}, ""

        verify_current_pull(get, 123, "0.3.0", BASE, HEAD)
        with self.assertRaisesRegex(VerificationError, "Target branch moved"):
            verify_current_pull(lambda path: get(path, base=MERGE), 123, "0.3.0", BASE, HEAD)
        with self.assertRaisesRegex(VerificationError, "Pull request changed"):
            verify_current_pull(lambda path: get(path, head=MERGE), 123, "0.3.0", BASE, HEAD)

    def test_rejects_skipped_cancelled_or_missing_dependency(self):
        expected = ["build", "proposal"]
        verify_dependencies({name: {"result": "success"} for name in expected}, expected)
        for state in ("skipped", "cancelled", "failure"):
            with self.subTest(state=state):
                with self.assertRaisesRegex(VerificationError, state):
                    verify_dependencies({"build": {"result": state}, "proposal": {"result": "success"}}, expected)
        with self.assertRaisesRegex(VerificationError, "Wrong dependency set"):
            verify_dependencies({"build": {"result": "success"}}, expected)


class PaginationTests(unittest.TestCase):
    def test_reads_all_pages(self):
        requests = []

        def get(path):
            requests.append(path)
            if path.endswith("page=1"):
                return {"total_count": 51, "jobs": list(range(50))}, '<next>; rel="next"'
            return {"total_count": 51, "jobs": [50]}, ""

        self.assertEqual(all_pages(get, "/jobs", "jobs"), list(range(51)))
        self.assertEqual(requests, ["/jobs?per_page=50&page=1", "/jobs?per_page=50&page=2"])

    def test_refuses_partial_results(self):
        with self.assertRaises(IncompleteResults):
            all_pages(lambda _: ({"total_count": 2, "jobs": [1]}, ""), "/jobs", "jobs")


if __name__ == "__main__":
    unittest.main()
