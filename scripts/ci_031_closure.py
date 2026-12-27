"""Small deterministic checks shared by the engineering producer and consumer."""
from ci_031_contract import ROOT, digest, git, require, rev


# Exact producer delta. A change to this inventory requires explicit review.
PRODUCER_PATHS = frozenset({
    ".github/workflows/release-engineering-030.yml",
    ".github/workflows/docs-tests.yml",
    ".github/workflows/publish-pypi-031.yml",
    ".github/release-data/0.3.1/candidate-proof.json",
    ".github/release-data/0.3.1/sealed-inputs.json",
    ".github/release-data/0.3.1/scope-review.json",
    "docs/demonstrations/benchmarks/dynamic_cantilever.md",
    "docs/whats-new/0.3.1-draft.md",
    "scripts/ci_031_candidate_packages.py",
    "scripts/ci_031_candidate_tests.py",
    "scripts/ci_031_checks.py",
    "scripts/ci_031_closure.py",
    "scripts/ci_031_evidence.py",
    "scripts/ci_031_final.py",
    "scripts/ci_031_final_tests.py",
    "scripts/ci_031_publish.py",
    "scripts/ci_031_r6_evidence.py",
    "scripts/ci_031_transport.py",
})


def verify_delta(paths):
    require(set(paths) == PRODUCER_PATHS and len(paths) == len(PRODUCER_PATHS),
            "unexpected producer inventory")


INTEGRATED = "4fc482bb3900c07c519fa7a28d05cc8b421f3cf2"
READER_PATCH = {
    "scripts/ci_031_closure.py": None,  # This verifier is bound by the approved merge tree.
    "scripts/ci_031_publish.py": "64bc5d298dea7a7e964649ca0ac8d9432a996344b192b7155f0276da28163089",
    "scripts/ci_031_final_tests.py": "c5db36c5c9d8c9908f4efd376c5f86848db14fdd693d0f2c909f74f37718c315",
}


def parents(commit):
    return git(ROOT, "show", "-s", "--format=%P", commit).decode().split()


def check_reader_patch(patch):
    paths = git(ROOT, "diff", "--no-renames", "--name-only", INTEGRATED, patch).decode().splitlines()
    require(sorted(paths) == sorted(READER_PATCH), "unexpected reader patch")
    regular_files(patch, paths)
    for name, pin in READER_PATCH.items():
        if pin:
            require(digest(git(ROOT, "show", patch+":"+name)) == pin, "unreviewed reader or tests")


def verify_consumer(head, main, working, producer_head):
    current = rev(ROOT, "HEAD")
    require(parents(INTEGRATED) == [working, producer_head]
            and rev(ROOT, INTEGRATED+"^{tree}") == rev(ROOT, producer_head+"^{tree}"),
            "original working merge differs")
    pair = parents(head)
    require(len(pair) == 2 and pair[0] == INTEGRATED and parents(pair[1]) == [INTEGRATED],
            "reader correction ancestry")
    patch = pair[1]
    check_reader_patch(patch)
    if current != head:
        require(parents(current) == [main, head], "main merge parents")
    require(rev(ROOT, current+"^{tree}") == rev(ROOT, head+"^{tree}") == rev(ROOT, patch+"^{tree}"),
            "consumer tree differs from the reviewed reader correction")


def regular_files(commit, paths):
    for path in paths:
        require(git(ROOT, "ls-tree", commit, "--", path).startswith(b"100644 blob "),
                "non-regular producer file: "+path)
