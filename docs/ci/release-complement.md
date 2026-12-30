# Release engineering complement

Use this route only after a reference has been independently authenticated and closed.
It covers a separate selection on the exact frozen source and tests. It cannot grant
publication, a scientific waiver, a retry, credit for historical failures or skips,
or authority to execute a separate research campaign.

## Prepare a protected request

Keep the original [reference admission](release-admission.md) and its receipts.
Confirm the run, attempt, request, event, final receipt and ledger against the
protected archive, the current selection, dependencies, catalogue and approved
thresholds. A file or hash alone cannot establish approval. Obtain a separate Owner
mandate for the complement and independent reviews of the selection, resource usage
rights, runtime and transitive exclusion of M2-J. Keep private records off GitHub.

Integrate the producer under normal review. Its revision may differ from the
scientific checkout only on the explicit producer paths. Use a new single-child
data PR from `release/complement-VERSION` to `working_VERSION`. Its only change
adds `.github/release-data/VERSION/complement.json`. Check the payload for
sensitive data before submission. The request uses canonical sorted JSON and
a final newline. The constructor in `scripts/qf_cicd_release/complement.py`
validates the following inputs.

- The original public reference request, plus the identity of its verified result.
- The reviewed composition catalogue origin and the compact dependency table
  built by `pack_dependencies` from the exact selected nodes. Rebuild on every
  release. Do not copy previous engineering outcomes. The producer rejects new
  groups, changed resources and cases shared with the reference.
- Reviewed resources and the private record digests for the mandate, budget,
  transfers, dependencies, resources, preflight and zero M2-J assessment.
  Authenticate their authors and contents independently. Confirm the WP14
  manifest, all original members and their permitted use.
- A UTC validity window, one attempt, zero M2-J credits and both cumulative
  balances. Include previous expenditure, pending work and the full cost of
  development events separately. Reconcile again before Ready and admission.

The contributor opens the PR as a draft. Wait for development checks. The Owner
must personally approve the exact head as code owner before marking the PR ready
once. Verify the review, protections, exact merge and remaining balances first.
The first matching Ready event consumes the request, including in case of failure.

## Historical inputs

Both checkouts verify the frozen WP04-F audit before collection. A complete
branch history can still lack a detached audit revision. The reviewed producer
pins the audit file digest, commit and tree. When the commit is absent it fetches
only that revision from the canonical public repository, without updating
branches, tags or FETCH_HEAD. It verifies the recorded source and failure blobs
and the historical evidence inventory before proceeding. The science checkout
must remain clean at its original revision.

Check this path in an isolated object store without the historical commit.
Repeat with the object already present. A failed fetch, changed input or
unverified tree stops preparation. Never take a fetch target from the request.
The probe cannot substitute for execution of the mandatory evidence tests.

## Run and verify

The workflow reserves 10 minutes for the unprivileged probe and 180 minutes
for one protected Linux job, including setup and closing overhead. The serial
work has a separate maximum of 10,200 seconds, further bounded by the signed
budget, expiry and per-group limits. A batch that cannot complete within the
remaining allowance fails. The benchmarks use separate scratch mounts with a
shared group clock. No failure or omission can be promoted.

Verify the actual probe, its digest, exact parameter collection and locked
environment before signing. Authenticate the event reconstructed by
`complement_event.identify` with the additional field `probe_sha256` set to the
SHA-256 of the verified probe file including its final newline. The probe itself
binds the unsupplemented identity. Use the existing protected channel and a fresh
dedicated secret, never the contributor key. Serialize all writes with the same
environment lease as the reference. Recheck the protected base, review,
authorization, time and budget before admitting the single engineering job.
Do not rotate active credentials, repeat an ambiguous decision or approve
another event with the same mandate. Review each uncertain action against
service metadata.

The worker uses the existing bounded Linux supervisor. It accepts the recovered
WP14 profile only for its intended batch. The CLI uses the reviewed argument
vectors. The Python authority guard supplements the independent review of
imports, native code and child processes. It cannot establish that review by
itself. The probe collects without running tests. Each actual batch must produce
the exact successful cases or command traces and all required observables.

Preserve original receipts including incomplete and adverse results. Before
acceptance, verify the run, attempt, head, service jobs, environment decision,
artifact identities, byte digests, member names, sizes and complete inventory
off the runner. Reconstruct the original plan, signed event digest and probe digest.
Apply `complement_run.verify` to the authenticated files. Reconcile actual
runner time separately from the enclosed supervisor durations. Remove only
the materials owned by this campaign after terminal verification. A green
job alone cannot establish this result. Keep stable integration and the two
publication channels subject to their own approvals.
