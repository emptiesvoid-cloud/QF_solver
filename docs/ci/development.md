# Development CI and release admission

## Contributing on the working branch

Start from the current protected working branch and open a PR back to that
branch. Use a feature branch such as `fix/cli-diagnostics`. A `docs/` branch
declares that all its changes are documentation. A `release/` branch adds
candidate checks. The classifier uses the Git diff, with both paths of a move
included. A PR that touches several areas runs each applicable profile.

```bash
git fetch origin
git switch -c fix/cli-diagnostics origin/working_0.3.2
# Commit the requested change and any focused tests.
git push -u origin fix/cli-diagnostics
gh pr create --base working_0.3.2
gh pr checks --required
```

Integrate a PR within your assigned scope once GitHub reports the current
head as mergeable and **QF Development Gate** has passed with the base up to
date. Use a normal PR merge with the expected head SHA. If the base advances,
update the branch and examine the new run. Put the checks relevant to the
specific change in the PR description, including any local test and its
observable. The automatic catalogue provides shared regression checks.

## What Actions runs

| Changes | Checks |
| --- | --- |
| README and documentation | Git scope and whitespace, documentation contracts and README relative links. README and packaged metadata changes also build and check both distributions. |
| Software, API, CLI and packaging | Python compilation, Ruff on changed Python files, mypy on affected product modules, and focused software contracts. Packaging builds a wheel from the sdist, checks both with Twine and verifies their metadata against the candidate README. Software changes that affect packaging also smoke-test the installed CLI. |
| Elements, materials and methods | Software checks plus selected numerical cases for the affected families. The catalogue covers local element matrices, constitutive response, modal operators and input refusals. |
| CI and tooling | Changed Python syntax and lint, Actionlint on changed workflows, and Git fixtures that exercise identity, routing and refusal. |
| Qualification inputs and release candidate | Additional checks on changed qualification JSON and the branch-coverage floor. Candidate builds and their digests are recorded in the job log. Use the independent release procedure below for qualification and publication. |

Development checks run on a GitHub-hosted Linux runner with read-only
permissions and a 12-minute job timeout. The PR job records its event, run and
attempt, PR number, actual head and base, GitHub's synthetic merge commit,
ordered parents, tree, classified paths and selected profiles. It compares
both the contribution to the PR and the actual delta applied to its base.
Missing or unclassified input fails closed. The gate requires the selected
checks to execute successfully. Applicable tests that report a skip are
rejected. Unselected stages remain visible in Actions.

The post-integration **QF Integrated Identity** check records the actual
commit, tree and push delta. PR test results remain attached to their own
event. Use the tree identities to verify a normal PR merge without duplicating
development runs, and inspect push and PR records separately.

### Bounded FEM profile

The Owner-approved `bounded-v1` profile is enabled per protected working
branch by `QF_DEVELOPMENT_FEM` set to `<working-branch>:bounded-v1`.
It applies to PR changes under the solid element, material and core paths.
It runs the exact elastic one-free-DOF TET4 and six-increment TET10 Newton
nodeids in `scripts/run_development_checks.py`. The latter uses at most
40 Newton iterations per increment. The fixture is digest-bound. If the
fixture or its pytest configuration changes, run admission fails and the
Owner must review the revised profile.

Each run verifies the checkout and prints an admission record with the exact
event, source, nodeid and limits before execution. Attempt 1 runs the two nodes
once, sequentially, with one numerical thread, 30 seconds wall time,
60 CPU seconds and 2 GiB virtual address space per process. A failure, timeout
or skip fails the PR gate. The profile does not run on push. The limits bound
these controlled cases. Other FEM runs continue to require their own registered
scope and authorization.

## Stable integration and release procedure

On `main`, the same development gate applies. Changes beyond documentation
also require the Owner to admit the exact PR run in `qf-stable-admission`
after its checks. The protected environment has no secrets. Code owner review
on the protected base covers changes to workflows, the development gate,
qualification and release contracts. For those PRs, use a separate
contributor identity that the designated code owner can review.

For each release candidate, freeze the exact source commit and tree, the
qualification governance revision, the version, and the intended
distribution channels. Record all applicable approvals and limits in the
candidate's existing release dossier. Before promoting a candidate to stable:

1. Authenticate the required scientific receipts against their producer,
   source and exact GitHub event, run and attempt. Reconcile all required
   cases, recorded failures, permitted omissions and scope limitations.
   The scientific campaign and its catalogue require their own Owner admission.
2. Verify branch coverage against the global 80% and P0 90% floors, and
   apply the candidate's approved scientific thresholds to the complete
   applicable cases. Combine compatible raw coverage from exact-source
   partitions before applying the global threshold. The existing
   `scripts/qf_cicd_031/coverage_gate.py` combines and checks those receipts
   after producer authentication. Candidate-specific catalogues and
   applicable modules are inputs to this check.
3. Build and inspect the exact wheel and sdist, including clean installations
   in the applicable platform matrix, metadata, contents and hashes. Verify
   the intended source archives against the candidate and committed export
   attributes according to [Public Release Policy](../../PUBLIC_RELEASE_POLICY.md).
   Whole-repository archive clearance is a distinct release decision.
4. Bind Owner approval to the final candidate tree, applicable proof and
   selected artifact digests. Publication uses a separately approved release
   workflow and its restricted environment. The version-specific workflows
   and dossiers in the published tag retain their original scope.

Do not grant new execution credit to a historical or omitted result. An
explicitly admitted transfer identifies the original evidence, preserved
inputs, unchanged scope and limitations. A new candidate requires its own
run identities and distribution checks.
