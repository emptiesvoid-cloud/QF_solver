# Independent primary-data review

A separate GPT-6 Luna High review read the eight archived primary JSON results
and the checkpoint, without calling the project comparators or executing FEM.
It checked the finite numeric values, independently reconstructed the analytical
references and rehashed the checkpoint. The reviewed wheel source is
`d947ca7b9df825dad19284c7fa25ac38bc10021a`; the source tree and wheel hash are
recorded in [summary.json](summary.json). The review confirms the primary
arithmetic, not the wheel provenance or general physical validity outside the
six specified witnesses.

| Witness | Independent result |
| --- | --- |
| TET4 static | `UX = 2.122448979591837e-8 m`, `sigma_xx = 6000 Pa`; maximum individual reaction error `5.69e-13 N` |
| TET10 static | `UX = 3.5374149659863945e-8 m`; maximum normalized stress error `1.82e-16` |
| MITC4 plane membrane | displacement, force, moment and residual errors at most `1.74e-16` |
| TET4 modal scalar | frequency `3029.910679374876 Hz`; errors at most `2.23e-16` |
| TET4 modal three DOF | frequencies `1619.5553821068938`, `1619.5553821068938`, `3029.910679374876 Hz`; Gram and doublet-projector errors at most `2.23e-16` |
| Newmark | 40 discrete steps; normalized displacement, velocity and total-energy history errors at most `1.24e-14` |

The continuous history contains steps 1–1000; the resumed history contains
steps 9–1000. Their displacement, velocity, acceleration and energy values
agree exactly after alignment by step, with the prospective normalized limit
`1e-8`. The checkpoint reports completed step 8, time `0.00016 s` and
Newmark `beta = 0.25`, `gamma = 0.5`; its SHA-256 is
`39603c49cd213d628b5f53dee78ba78aa95a64dadf9ed08bb8fcaac95cdbca85`.
The separately recorded interrupted process exited with code 15; it is not
a completed solve.

Every result has `run_verdict: WARNING`. Besides unavailable qualification
links, each restart result has an `equilibrium:free_relative_residual` audit
warning. A separate analytical reconstruction gives `1.210719347000122e-08 N`
where the solver audit gives `1.30385160446167e-08 N`. The latter is exactly
reproduced from the primary JSON's serialized internal and inertial forces at
the free DOF; cancellation and floating-point evaluation order account for
the difference. Both values are
above the unchanged `1e-8` PASS threshold and below the `1e-6` WARNING
threshold when compared to the audit's 1 N load-reference floor. See the
[warning inventory](../warnings-primary-inventory.json) for the primary hashes
and reconstructed force terms. The read-only reconstruction is reproducible
with `python -B tests/l01/review_warnings_primary.py`. This review is a reread,
not a new resolution.
