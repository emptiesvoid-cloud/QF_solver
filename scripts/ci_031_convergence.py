"""Only signed, exact governance deltas may carry the original R5 evidence."""
from __future__ import annotations

from ci_031_contract import ROOT, SCIENCE, TESTS, digest, git, read, require, rev, sha

PROFILE = ".github/release-data/0.3.1/convergence.json"
FINGERPRINT = "42dc60bee14c8a34d01a0bbd91de281424a3a722694e0f04b77a2ce5e14699cf"
PRODUCER = ".github/workflows/release-engineering-030.yml"
PUBLISH = ".github/workflows/publish-pypi-031.yml"
CHANGES = {"scripts/ci_031_targeted.py", PROFILE, PRODUCER, PUBLISH,
           ".github/release-data/0.3.1/composition.json", ".github/workflows/quality.yml",
           "scripts/ci_031_composition.py", "scripts/ci_031_composition_tests.py", *("scripts/ci_031_" + key + ".py" for key in
           ("checks", "convergence", "producer", "publish", "convergence_doubles"))}


def profile():
    require(sha(ROOT / PROFILE) == FINGERPRINT, "unreviewed convergence profile")
    return read(ROOT / PROFILE)


def transfer(commit):
    anchor = profile()["reference"]["head"]
    git(ROOT, "merge-base", "--is-ancestor", anchor, commit)
    args = ("diff-tree", "-r", "--no-commit-id", "--no-renames", "-z")
    names = git(ROOT, *args, "--name-only", anchor, commit).decode().split("\0")
    require(names[-1] == "" and set(names[:-1]) == CHANGES and len(names) == len(CHANGES)+1,
            "unexpected release delta")
    for path in CHANGES:
        require(git(ROOT, "ls-tree", commit, "--", path).startswith(b"100644 blob "), "wrong mode")
    require(rev(ROOT, commit + ":src") == rev(ROOT, SCIENCE + ":src")
            and rev(ROOT, commit + ":tests") == rev(ROOT, TESTS + ":tests"), "source/test change")
    return dict(anchor=anchor, tree=rev(ROOT, commit + "^{tree}"), profile=FINGERPRINT,
                raw_sha256=digest(git(ROOT, *args, "--raw", "--no-abbrev", anchor, commit)))


def scope(p):
    require(p["minutes"] == [15, 20, 80, 30, 55, 15, 5] and p["m2j"] == 0, "unauthorized budget")
    require(p["overlap"] < 5320, "engineering embeds the entire forbidden reference")
    require(not p["nested"], "unadmitted nested documentation campaign")
    require(p["catalogues"]["engineering"] != "536d842c09b7085622f8380699cb11cbdebf3838b870429a7df577edb9fc75d0",
            "selection includes separately supervised native campaigns")
