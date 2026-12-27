"""Small deterministic checks shared by the engineering producer and consumer."""
from ci_031_contract import ROOT, git, require, rev


# Exact producer delta. A change to this inventory requires explicit review.
PRODUCER_PATHS = frozenset({
    ".github/release-data/0.3.1/candidate-proof.json",
    ".github/release-data/0.3.1/scope-review.json",
    ".github/release-data/0.3.1/sealed-inputs.json",
    ".github/workflows/publish-pypi-031.yml",
    ".github/workflows/release-engineering-030.yml",
    "docs/whats-new/0.3.1.md",
    "scripts/ci_031_closure.py",
    "scripts/ci_031_composition.py",
    "scripts/ci_031_final.py",
    "scripts/ci_031_final_tests.py",
    "scripts/ci_031_r6_evidence.py",
})


def verify_delta(paths):
    require(set(paths) == PRODUCER_PATHS and len(paths) == len(PRODUCER_PATHS),
            "unexpected producer inventory")


def parents(commit):
    return git(ROOT, "show", "-s", "--format=%P", commit).decode().split()


def verify_consumer(head, main, working, producer_head):
    current = rev(ROOT, "HEAD")
    require(parents(head) == [working, producer_head], "working merge parents")
    if current != head:
        require(parents(current) == [main, head], "main merge parents")
    require(rev(ROOT, current+"^{tree}") == rev(ROOT, head+"^{tree}") == rev(ROOT, producer_head+"^{tree}"),
            "consumer tree differs from the verified producer")


def regular_files(commit, paths):
    for path in paths:
        require(git(ROOT, "ls-tree", commit, "--", path).startswith(b"100644 blob "),
                "non-regular producer file: "+path)
