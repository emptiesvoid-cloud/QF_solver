# L01 automatic CI policy and runbook

This Owner-authorized development policy applies only to the eight registered
small L01 cases in `l01-mechanical-ci.yml` and `tests/l01/ci-registry.json`.
It permits automatic runs for same-repository pull requests targeting `0.3.0`
on `opened`, `reopened` and `synchronize`, and for non-forced updates to
`refs/heads/0.3.0` whose previous commit is a verifiable ancestor of the new
tip. Fork PRs, branch creation or deletion, forced updates, `main`, dispatches,
and other events are refused. Each event and each rerun has its own manifest.

The policy trusts repository contributors who can push a same-repository PR or
update `0.3.0` and the GitHub Actions runner and artifact service. A contributor
with that access can change the workflow, its checks, or the test code. The
manifest and digest bind data within a run; they are not a signature, a
security boundary against such a contributor, or evidence of an individual Owner decision.
No L01 HMAC secret, manual signature, or `qf-fem-ci-approval` review is used by
this route. The shared protected environment and the approval mechanisms for
other scientific campaigns, `main`, qualification and release are unchanged.
This policy does not authorize local FEM execution, scientific qualification,
merge, or release.

1. Eight jobs build direct and sdist-derived wheels. The proposal job records
   the GitHub event, repository, branch or PR, commit and parents, tree, run
   and attempt, registry, exact nodeids, source and workflow hashes, all 16
   wheel hashes, commands, limits, and criteria. The eight preflight jobs
   verify their wheel identities and collect the exact nodes without running
   test bodies; they also exercise synthetic supervision.
2. Both Python 3.13 pilots independently reconstruct and verify that identity,
   recreate preflight environments, and run both wheel paths under supervision.
   The six remaining OS/Python cells start only if both pilots succeed. Each
   case controller repeats the identity, wheel, node, source and preflight
   checks before executing a single registered node. Active native guards fail
   closed. Any failure remains visible in the receipts and JUnit reports.
3. Each case has 60 seconds; both wheel paths share 600 seconds. Linux uses
   cgroup v2 limits of 4 GiB memory, 256 processes, and two CPUs. Windows uses a
   Job Object limit of 4 GiB **job commit** and 256 active processes; sampled
   RSS is an observation, and this route does not set a Windows CPU quota.
   Both supervisors check disk space, cap captured output, terminate the
   descendants and record their controls. Temporary and archive sizes are
   observed soft controls. See the receipts for the limits actually applied.
4. Inspect all eight `l01-result-*` artifacts and the
   `l01-independent-matrix-review` artifact. Require 16 wheel paths, eight
   passing non-skipped cases per path, the interruption and resumed suffix,
   invalid-input refusal, receipts, JUnit, hashes and the cross-platform
   comparison. A passing numerical comparison does not promote qualification.

Preserve `WARNING` qualification verdicts in the primary results and receipts.
The historical restart audit residual is `1.30385160446167e-8`, above its
`1e-8` PASS criterion. It is not replaced by a matrix result or an adjusted
threshold. L01 remains partial until the full evidence and warning disposition
have been reviewed.
