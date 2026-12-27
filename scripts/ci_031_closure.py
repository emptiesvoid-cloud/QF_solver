"""Small deterministic checks shared by the engineering producer and consumer."""
from ci_031_contract import ROOT, git, require, rev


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


def verify_consumer(head, main, working, producer_head):
    current = rev(ROOT, "HEAD")
    def parents(commit):
        return git(ROOT, "show", "-s", "--format=%P", commit).decode().split()
    if current == head:
        # Protected merge into working, whose second parent is the producer.
        require(parents(current) == [working, producer_head], "working merge parents")
    else:
        # Protected merge into main, whose second parent is the working merge.
        require(parents(current) == [main, head] and parents(head) == [working, producer_head],
                "main and working merge parents")
    require(rev(ROOT, current+"^{tree}") == rev(ROOT, producer_head+"^{tree}"),
            "consumer tree differs")
    if current != head:
        require(rev(ROOT, head+"^{tree}") == rev(ROOT, producer_head+"^{tree}"),
                "working tree differs")



def regular_files(commit, paths):
    for path in paths:
        require(git(ROOT, "ls-tree", commit, "--", path).startswith(b"100644 blob "),
                "non-regular producer file: "+path)
