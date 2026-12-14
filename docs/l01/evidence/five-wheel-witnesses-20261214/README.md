# Five additional installed-wheel development witnesses

Each listed model was loaded, solved and serialized through the public route
in its own supervised Windows process. Each node had its own preflight and
single reserved attempt. Source commit was
`eafc04defed07f67dc8243200e54a4cbc1f45553`, tree
`1b7d25014a9302d28f51916e267e882539dcd14e`; the new wheel SHA-256 was
`32a9c9dcf2ffe065a5f080b2baa7ee7b0b7e7e0c943c65c7bcb3a18a4d50069c`.
The recorded registration manifest SHA-256 was
`932f63062c86d5dda183c524e95e06707ee8ad30fed893c80e9edb5dc0620ca5`.
The isolated controller commit was `224ccda8015aa0e66fe33be14b668971fef77e99`; full hashes, per-process
resource observations, receipt hashes, nodeids and result hashes are in
[summary.json](summary.json). Exact commands, installed origins and complete
preflight and supervisor receipts remain with the isolated controller.

All five reported numerical `status: PASS`, and their prospective comparison
limits were met. All five also reported **`run_verdict: WARNING`** because
their corresponding qualification scopes were not readiness PASS. These
development results do not promote qualification status.

| Witness | Largest reported normalized error | Limit |
| --- | ---: | ---: |
| [TET10 vertex](tet10_vertex/comparison.json) | 1.82e-16 | 1e-8 |
| [MITC4 membrane](mitc4_membrane/comparison.json) | 1.74e-16 | 1e-8 |
| [TET4 single mode](tet4_modal/comparison.json) | 2.23e-16 | 1e-8 |
| [TET4 three modes](tet4_modal_three/comparison.json) | 2.23e-16 | 1e-8 |
| [TET4 Newmark](tet4_newmark/comparison.json) | 1.24e-14 | 1e-8 |

These are maxima over the respective comparator's reported metrics, not a
single common physical quantity. Results and comparator reports are stored in
each case directory. MITC4 is only the planar membrane patch; Newmark is
compared with the discrete integrator solution. The TET10 energy is derived
from reported fields, not an independent solver energy output.

Wall times were 2.35–2.46 s. Each Windows job had a 4 GiB aggregate commit
limit and a 256 active-process limit; peak job commit was 134–165 MiB and the
sampled peak was three processes, with no active descendants afterwards. This
is job commit, not RSS. No Windows CPU quota was imposed; the numerical
thread environment was set to one. The 60 s per-case deadline was active.
The initial supervisor did not sample RSS or archive size, so these receipts
do not satisfy those monitoring observations required by the development
workflow. They remain preserved as initial numerical observations; a separate
[instrumentation-change series](../remeasured-wheel-20261214/README.md)
records the added measurements.

The separate `review_remaining_primary.py` script recalculates the reported
metrics from the primary JSON without importing the solver or comparators;
its output is in each case directory. For the Newmark energy the last digits
differ slightly because the independent calculation orders the reference
floating-point multiplications differently. This is a separate arithmetic
check by the same author, not an external reviewer.

The separate restart witness is recorded under `../restart-wheel-20261214`;
the cross-platform mechanical matrix remains open.
