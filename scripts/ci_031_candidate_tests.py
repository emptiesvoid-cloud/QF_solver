"""Offline negative checks for candidate package and transport gates."""
from pathlib import Path
import tempfile
import unittest
import ci_031_candidate_packages as packages
import ci_031_transport as transport


class CandidateChecks(unittest.TestCase):
    def test_bad_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                packages.packages(Path(d))

    def test_wrong_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for name in packages.SEALED["assets"]:
                (folder/name).write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                packages.packages(folder)

    def test_transport_ref_and_modes(self):
        env = dict(GITHUB_REF="refs/heads/main", GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_ACTIONS="true", GITHUB_ACTOR=transport.OWNER,
                   GITHUB_TRIGGERING_ACTOR=transport.OWNER, GITHUB_REPOSITORY=transport.REPOSITORY,
                   GITHUB_JOB="transport-031", GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID="123",
                   GITHUB_WORKFLOW_REF=f"{transport.REPOSITORY}/{transport.WORKFLOW}@refs/heads/main",
                   GITHUB_SHA="a"*40, GITHUB_WORKFLOW_SHA="a"*40,
                   PRIVATE_STAGING_SHA=packages.STAGING["commit"], CONFIRM_TRANSPORT_CHECK="true",
                   CONFIRM_STAGE="false", CONFIRM_PUBLISH="false",
                   EXPECTED_TAG_OBJECT_SHA="", ENGINEERING_RUN_ID="")
        transport.context(env, "a"*40, packages.STAGING)
        for key, value in (("GITHUB_REF", "refs/heads/other"), ("CONFIRM_PUBLISH", "true"),
                           ("CONFIRM_STAGE", "true"), ("GITHUB_RUN_ATTEMPT", "2"),
                           ("EXPECTED_TAG_OBJECT_SHA", "a"*40), ("GITHUB_WORKFLOW_SHA", "b"*40)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                transport.context(env | {key: value}, "a"*40, packages.STAGING)


if __name__ == "__main__":
    unittest.main()
