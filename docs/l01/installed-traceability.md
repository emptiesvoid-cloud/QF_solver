# Installed-wheel traceability warnings

The recorded Windows development results have numerical `status: PASS` but
`run_verdict: WARNING`. A read-only inventory of their installed wheel is in
[installed-traceability-inventory.json](evidence/installed-traceability-inventory.json).
It was produced outside the checkout without a mechanical solve and is bound
to the source commit and wheel recorded in that file.

| Scope | Requirements present | Formula links covered | Missing linked paths |
| --- | ---: | ---: | ---: |
| TET4 linear static | 13/13 | 0/6 | 50 |
| TET10 linear static | 10/10 | 0/5 | 52 |
| MITC4 linear static | 12/12 | 0/9 | 41 |
| TET4 modal | 8/8 | 0/6 | 34 |
| TET4 transient | 10/10 | 0/7 | 50 |

The missing paths are primarily repository documentation and test files; some
are historical review artifacts or the changelog. Formula records lack their
linked document, reference or test file in the installed environment. A
present requirement record is not proof that its linked resources exist. These
are resource-availability findings, separate from the numerical comparisons.

The runtime distribution contract intentionally excludes the `docs/`,
`tests/` and `qualification/reviews/` trees. Copying that material wholesale,
fabricating placeholders, or interpreting absent links as present would change
the evidence semantics and is not a packaging fix. In the engineering profile
the unresolved scope is reported as a warning; profiles configured to fail on
warnings can reject the run. The records therefore cannot be treated as a
qualification PASS or as release qualification evidence.

There is a second warning in both the continuous and resumed 1,000-step
restart results, in each historical series. The primary audit reports
`equilibrium:free_relative_residual = 1.30385160446167e-08`, above its
`1e-8` PASS limit and below its `1e-6` WARNING limit. The independently
recomputed final-state terms are `K u = 3467880.144822985 N` and
`M a = -3467880.144822973 N`, giving `1.210719347000122e-08 N` with the
analytical stiffness evaluated by a different sequence of floating-point
operations. The separately serialized assembled forces give
`3467880.144822986 N` and `-3467880.144822973 N`, whose sum reproduces the
audit's `1.30385160446167e-08 N`; the two reconstruction paths differ by
about two floating-point units at the magnitude of the cancelling terms.
The audit's applied-load reference is floored at 1 N; relative to either
internal force term, the independently reconstructed residual is about
`3.49e-15`. This alternative scale helps interpret the magnitude but does
not replace the solver's audit criterion or remove the warning. The
[per-result warning inventory](evidence/warnings-primary-inventory.json)
identifies every reread primary by hash, records every non-PASS audit check,
and includes this calculation. Rereading archives is not a new solve.

The bounded locator correction in this PR binds resource lookup to the imported
package's own checkout or installation prefix. An installed wheel no longer
borrows a similarly named resource merely because the current working
directory happens to be inside another checkout. A negative regression checks
that a document genuinely missing from the installed prefix remains missing,
even when an unrelated checkout contains a copy. This correction intentionally
does not make the above warnings disappear. Resolving their effect on a release
requires a separate decision about distributing and authenticating the required
evidence resources under the existing qualification controls.

A no-FEM check of the wheel built from commit
`d52bb3a838d5a4999d8c6c229ffc27ef0a173d92` (tree
`b7848c852346183bd43d28de2fee89e63cabcb4c`, wheel SHA-256
`241b52e2cf84b75295b197c567589319d3d6813dcb936dac8acf1dd8f299cbdc`)
was run outside the checkout in a fresh Windows virtual environment. From an
unrelated fake checkout containing the missing document, the package resolved
its own installation prefix, did not borrow that document, and still reported
the genuinely missing TET4 scope resources: readiness FAIL, 0/6 formulas and
50 missing paths. No qualification status was promoted.
