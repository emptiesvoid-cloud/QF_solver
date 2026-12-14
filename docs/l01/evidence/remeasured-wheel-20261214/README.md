# L01 instrumentation-change follow-up

The initial Windows receipts did not sample RSS or archive size. After adding
and synthetically testing those observations, the six witnesses and the
restart case were each repeated once in a new registered development envelope.
Each new reservation records `instrumentation_change` and the SHA-256 of its
preceding receipt; the original attempts remain unchanged. The updated
supervisor samples aggregate job RSS, temporary and archive size as soft
controls, in addition to the job's enforced commit and process limits.

All seven cases passed their numerical comparisons. The six witness solves
and the continuous and resumed restart solves each report qualification
`run_verdict: WARNING`. The deliberately interrupted partial process is not a
completed solve. The new restart stopped after step 8 of 1000 and a fresh
process resumed the 992 remaining steps; displacement, velocity and energy
history errors were zero at displayed precision against the predeclared 1e-8
limit.

All cases used source commit `d947ca7b9df825dad19284c7fa25ac38bc10021a`, tree
`89cd1d5189b1f6ceedfd3d815caf1e0c4bdb8712`, and an installed wheel with SHA-256
`0c2bb86391bd866ac1daba5ac6b64ec1dd0b69c3f219b0b2c9d2a9e5fe0777a9`. The
registered manifest SHA-256 was
`6b70aa74d57995d9a4af2f26daf7e974d05400c89b40bab0e36ee0368fab7644`;
the isolated controller commit was `1d65635291c5f8466a54da90a4507da07416f810`.
Per-case commands, complete receipts, wheel and import identities are retained
with the isolated controller. [summary.json](summary.json) provides nodeids,
resource observations, predecessor and receipt hashes, and primary hashes.

The six standard cases took 2.40–2.50 s each; the restart case took 7.40 s.
Peak sampled aggregate RSS ranged from 133,832,704 to 176,234,496 bytes.
Peak sampled archive size was at most 1,786,140 bytes. Each Windows job had a
4 GiB aggregate commit limit and a 256 active-process limit, a 60 s deadline,
and no remaining processes after completion. RSS and archive size were sampled
soft controls, not OS quotas; no Windows CPU quota was imposed. Numerical
thread environment variables were set to one.

Primary result JSON files are compressed with gzip; the uncompressed hashes
are in `summary.json`. Each case includes its comparator report and an
independent arithmetic recalculation from those primary results. The seven
local JUnit reports are aggregated in [junit-redacted.xml](junit-redacted.xml)
with hostnames removed; [junit-original-sha256.json](junit-original-sha256.json)
binds the unmodified local files. These are local development results, not
mechanical CI or qualification evidence.
