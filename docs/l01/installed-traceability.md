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

The bounded locator correction in this PR binds resource lookup to the imported
package's own checkout or installation prefix. An installed wheel no longer
borrows a similarly named resource merely because the current working
directory happens to be inside another checkout. A negative regression checks
that a document genuinely missing from the installed prefix remains missing,
even when an unrelated checkout contains a copy. This correction intentionally
does not make the above warnings disappear. Resolving their effect on a release
requires a separate decision about distributing and authenticating the required
evidence resources under the existing qualification controls.
