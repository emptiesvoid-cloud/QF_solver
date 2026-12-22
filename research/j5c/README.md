# J5C archived modal comparison

The code comes from PR #135, commit
`65925d0ff4fae1114c858a77ad024b9c5123a42a`. The two JSON contracts in
this directory document that historical attempt. Their authorization and
one-attempt budget belong to the historical execution.

Recover and verify the input blobs using
`python -m research.j5c.recover_inputs --output <new-external-directory>`.
The expected hashes are in `copied_inputs.files_sha256` within
`independent_modal_postprocess.json`.
The historical result is available at the same commit under
`research/j5c/results/diagnostic-2026-11-16/postprocess-0001/`.

Use `python -m scripts.j5c_modal_postprocess --input-dir <archive> --check-archive-only`
to check the inputs without a spectral calculation.

The tool accepts an existing input directory and a new, separate output
directory. It checks every input hash and preserves the archived INCONCLUSIVE
statuses and the NOT_RECOMPUTED residual and mass-orthogonality statements.
Its Ritz sweep is a new spectral reference calculation and requires the
applicable authorization and resource protocol before execution. Reading or
validating archive hashes does not perform that calculation.

The original Git blob of `independent_modal_postprocess.json` has SHA-256
`f0b2024a4a13504ed0aaa290c2f8df2657bb61a5f5b22a5176e9cc660bddabdb`.
Its LF-to-CRLF reconstruction has the pre-run SHA-256
`465a5a6a7ef0a5c3909d9de15f52bf686ac1fd8b33f521d1fe78228be327c3f6`
recorded in the historical manifest. The tracked Git blob is kept unchanged.
