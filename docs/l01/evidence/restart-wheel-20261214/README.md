# Newmark interruption and resume development witness

One continuous 1000-step solve, one deliberately interrupted process and one
resumed solve were run from the installed wheel through the public route. The
interrupted process was alive when an atomic checkpoint was observed; its
process tree was terminated before it produced a final result. The preserved
[checkpoint](state.npz) contains completed step 7, and the resumed result
reports `restart_used: true` and `restart_step: 7`.

The 993 subsequent signed displacement, velocity and total-energy records
agree with the continuous run at the precision shown: each maximum normalized
error is zero, against the predeclared limit of 1e-8. Both completed solves
have numerical status PASS and qualification `run_verdict: WARNING`. The
interrupted partial solve is not counted as a completed solve.

The primary continuous and resumed results are provided as deterministic gzip
files. Their uncompressed SHA-256 values, along with the checkpoint, wheel,
manifest, preflight and receipt hashes, are in [summary.json](summary.json).
The separate `review_restart_primary.py` script recalculates the history
comparison from those primary results without importing the solver or the
original comparator. Its [output](independent-review.json) confirms the 993
steps. This arithmetic check was performed by the same author.

The source commit was `d947ca7b9df825dad19284c7fa25ac38bc10021a` and the
wheel SHA-256 was
`0c2bb86391bd866ac1daba5ac6b64ec1dd0b69c3f219b0b2c9d2a9e5fe0777a9`.
The full case took 7.41 s under the Windows job; the job enforced a 4 GiB
commit limit and 256-process limit, observed a peak of 171,651,072 commit
bytes and five sampled processes, and had no processes left at completion.
The case deadline was 60 s. No Windows CPU quota was imposed; numerical thread
environment variables were set to one.
The initial supervisor did not sample RSS or archive size, so this receipt
does not satisfy those monitoring observations required by the development
workflow. It remains preserved as an initial numerical observation; a separate
[instrumentation-change series](../remeasured-wheel-20261214/README.md)
records the added measurements.
