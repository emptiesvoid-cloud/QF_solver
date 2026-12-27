"""Read-only, tag-free transport check. No publishing token or installation."""
from __future__ import annotations

import os
from pathlib import Path
import sys

from ci_031_r6_contract import PIN
from ci_031_contract import (OWNER, REPOSITORY, ROOT, equal, git,
                             read, require, rev, save, sha)

WORKFLOW = ".github/workflows/publish-pypi-031.yml"


def context(env, expected, staging):
    ref = env["GITHUB_REF"]
    require(ref == "refs/heads/main"
            and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_ACTIONS"] == "true"
            and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER
            and env["GITHUB_REPOSITORY"] == REPOSITORY and env["GITHUB_JOB"] == "transport-031"
            and env["GITHUB_RUN_ATTEMPT"] == "1" and int(env["GITHUB_RUN_ID"]) > 0
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{WORKFLOW}@{ref}"
            and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == expected
            and env["PRIVATE_STAGING_SHA"] == staging["commit"]
            and env["CONFIRM_TRANSPORT_CHECK"] == "true"
            and env["CONFIRM_STAGE"] == env["CONFIRM_PUBLISH"] == "false"
            and not env["EXPECTED_TAG_OBJECT_SHA"] and not env["ENGINEERING_RUN_ID"], "transport-only dispatch")


def verify(root, plan):
    stage = plan["staging"]
    folder = root / "qf031-sealed"
    require(not root.is_symlink() and not folder.is_symlink() and rev(root, "HEAD") == stage["commit"]
            and rev(root, "HEAD^{tree}") == stage["tree"] and not git(root, "status", "--porcelain")
            and {p.relative_to(root).as_posix() for p in folder.iterdir()} == set(stage["files"]),
            "private checkout identity")
    for name, metadata in stage["files"].items():
        file = root / name
        require(file.is_file() and not file.is_symlink() and file.stat().st_size == metadata["bytes"]
                and sha(file) == metadata["sha256"]
                and git(root, "ls-tree", "HEAD", "--", name).decode().strip()
                == "100644 blob " + metadata["blob"] + "\t" + name
                and git(root, "hash-object", "--no-filters", name).decode().strip() == metadata["blob"],
                "private file verification failed")
    equal(read(folder / "manifest.json"), plan["sealed"], "distribution manifest")
    return stage


def main(mode):
    from ci_031_candidate_packages import SOURCE, STAGING, SEALED, verify_source
    p = dict(source=SOURCE, staging=STAGING, sealed=SEALED)
    env = os.environ
    verify_source(env["EXPECTED_WORKFLOW_SHA"])
    context(env, env["EXPECTED_WORKFLOW_SHA"], p["staging"])
    require(rev(ROOT, "HEAD") == env["EXPECTED_WORKFLOW_SHA"] and not git(ROOT, "diff", "HEAD", "--name-only"),
            "governance checkout")
    if mode == "precheck":
        return
    require(mode == "verify", "invalid transport mode")
    stage = verify(ROOT / "private-staging", p)
    from ci_031_candidate_packages import packages
    import tempfile
    import shutil
    with tempfile.TemporaryDirectory(dir=env["RUNNER_TEMP"]) as folder:
        for name in SEALED["assets"]:
            shutil.copyfile(ROOT / "private-staging" / "qf031-sealed" / name, Path(folder) / name)
        packages(Path(folder))
    save(Path(env["RUNNER_TEMP"]) / "transport-031.json",
         dict(status="PASS_TRANSPORT_ONLY", publish=False, run=int(env["GITHUB_RUN_ID"]), attempt=1,
              workflow_sha=env["GITHUB_WORKFLOW_SHA"], workflow_sha256=sha(ROOT / WORKFLOW), plan_sha256=PIN,
              event=env["GITHUB_EVENT_NAME"], ref=env["GITHUB_REF"], source=p["source"], staging=stage))


if __name__ == "__main__":
    main(*sys.argv[1:])
