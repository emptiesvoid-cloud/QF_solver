# Remaining L01 mechanical CI work

The installed-wheel development observations in `evidence/` are local
Windows results. The existing candidate distribution workflow checks wheel
construction and installation in eight cells; it does not run L01 mechanics.
Those green cells must not be reported as mechanical witnesses.
The seven local Windows pytest cases have an aggregated
[JUnit report](evidence/l01-windows-junit-redacted.xml) with hostnames removed;
[original report hashes](evidence/l01-windows-junit-original-sha256.json) bind
the unmodified local files. The per-witness JSON summaries are development
machine reports, not a CI matrix.
The instrumentation-change follow-up has its own
[JUnit report](evidence/remeasured-wheel-20261214/junit-redacted.xml) and
machine summary in the same directory.

The existing protected quality workflow uses `qf-fem-ci-approval`, validates
an externally authenticated manifest with `ci_verify_pr_identity.py`, and
the Linux bounded step verifies that its command and limits match an approved
profile. Its full engineering, recovered evidence and documentation evidence
jobs also contain an explicit fail-closed step. Those controls have not been
relaxed or repurposed for this L01 PR. The candidate distribution workflow is
a different workflow; the presence of its Linux software supervisor does not
itself register or authorize L01 mechanical jobs.

An L01 CI integration still needs all of the following before a mechanical
matrix can be claimed:

1. A CI-specific, versioned registration for the six exact nodeids and two
   installed-wheel build paths, binding the actual PR merge commit and tree,
   workflow, matrix cell, wheel and fixture digests, executable, fresh outputs
   and 60 s per case / 600 s per cell limits. It must not reuse a historical
   signature or approval.
2. A reviewed Linux execution adapter with the 4 GiB, 256 process and two CPU
   cgroup limits and complete cleanup/receipt tests. The local Windows Job
   Object adapter needs equivalent CI preflight checks and identity binding.
3. Distinct authorization appropriate to that CI route. If integrated into
   the existing protected quality mechanism, this means a new authenticated
   L01 manifest and the environment's required reviewer, not copying a current
   quality manifest or its signature. An external reviewer cannot supply that
   concrete approval until the registration and the CI run identity exist.
4. Actual execution, JUnit and machine reports in all eight OS/Python cells on
   both wheel paths, followed by comparison of the primary results across
   platforms. The local arithmetic recalculations are not cross-platform CI.

These are unfinished development and review tasks; they are not represented
as an existing registered CI route or as a request for blanket authorization.
