# L01 CI runbook

This procedure applies only to the L01 development matrix in
`l01-mechanical-ci.yml`; it does not authorize scientific qualification,
merge, or release. A PR update creates a new run and a new identity.

1. The eight build jobs produce the two distribution paths and reports without
   mechanical solves. The proposal job uploads `l01-unsigned-manifest` with the
   exact run ID, attempt, merge SHA and tree, registry, workflow and source
   hashes, all 16 wheel hashes, commands, limits and criteria. The eight
   preflight jobs collect exact nodeids and exercise only synthetic processes.
   A failed preflight must be investigated before a pilot is authorized.
2. The authorized repository/environment reviewer inspects the proposal and
   no-FEM results for that run. Use a new L01 authentication secret of at
   least 32 characters and compute HMAC-SHA256 over the **exact downloaded
   manifest bytes** using the UTF-8 bytes of that secret as key. Configure the
   `qf-fem-ci-approval` environment secrets `QF_CI_L01_AUTH_SECRET` and
   `QF_CI_L01_MANIFEST_SIGNATURE` with the secret and its lowercase hexadecimal
   HMAC, respectively. Neither the secret nor signature belongs in the
   repository, manifest, logs, artifacts or a chat message. Do not copy a
   historical authorization or signature.
3. The required reviewer approves the protected pilot jobs for that same run.
   The workflow authenticates the manifest again and refuses differing run,
   attempt, commit, tree, registry, node or wheel identities. A change to the
   PR or a rerun changes the manifest and requires a separately reviewed
   authentication. Six remaining cells are eligible only after both pilots
   pass; protected-environment review applies to those jobs as configured.
4. Inspect the eight `l01-result-*` artifacts and `l01-independent-matrix-review`.
   Require both wheel paths, every registered node, primary hashes and passing
   non-skipped JUnit in every cell. Check the actual resource receipts and
   retain failures. Interpret numerical results and qualification warnings
   separately; this development route cannot promote qualification.

Until an actual proposal and successful preflight exist, the above is a
versioned preparation, not a claim that the protected run has been approved or
executed. Any workflow or matrix issue discovered by preflight must be fixed
and re-run before requesting review of a replacement manifest.
