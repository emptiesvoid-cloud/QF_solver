"""Only signed, exact governance deltas may carry the original R5 evidence."""
from __future__ import annotations

from ci_031_contract import ROOT, SCIENCE, TESTS, digest, git, read, require, rev, sha

PROFILE = ".github/release-data/0.3.1/convergence.json"
FINGERPRINT = "42dc60bee14c8a34d01a0bbd91de281424a3a722694e0f04b77a2ce5e14699cf"
PRODUCER = ".github/workflows/release-engineering-030.yml"
PUBLISH = ".github/workflows/publish-pypi-031.yml"
REVISED = {
    "tests/integration/test_api_and_cli.py": "3858ba9f4939b44d41300a0de077e77af6c8f442928a578612450e216475ddac",
    "tests/unit/test_modal_two_dof_independent_oracle.py": "68d339635fa07b954ab5b268e7232b6789408ce62281f5a9c7e4691ccd4fe77e",
    "tests/verification/test_mitc4_harmonic_vnv.py": "05113900021a89663962e607f9b099889c07d7b64d48d51f3a4648520a42c4af",
    "tests/verification/test_mitc4_modal_plate_vnv.py": "3c4fceff30907d72ef6ede42492b87d860fa96d8f82de1768880d5ea1fb78b50"
}
CHANGES = {*REVISED, "scripts/ci_031_targeted.py", PROFILE, PRODUCER, PUBLISH,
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
            and set(git(ROOT, "diff", "--name-only", TESTS, commit, "--", "tests").decode().splitlines()) == set(REVISED),
            "source/test change")
    for path, value in REVISED.items():
        require(digest(git(ROOT, "show", commit+":"+path)) == value, "wrong witness revision")
    return dict(anchor=anchor, tree=rev(ROOT, commit + "^{tree}"), profile=FINGERPRINT,
                raw_sha256=digest(git(ROOT, *args, "--raw", "--no-abbrev", anchor, commit)))


def scope(p):
    require(p["minutes"] == [15, 20, 80, 30, 55, 15, 5] and p["m2j"] == 0, "unauthorized budget")
    require(p["overlap"] < 5320, "engineering embeds the entire forbidden reference")
    require(not p["nested"], "unadmitted nested documentation campaign")
    require(p["catalogues"]["engineering"] != "536d842c09b7085622f8380699cb11cbdebf3838b870429a7df577edb9fc75d0",
            "selection includes separately supervised native campaigns")
