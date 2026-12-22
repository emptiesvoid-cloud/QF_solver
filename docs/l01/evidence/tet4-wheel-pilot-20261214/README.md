# L01 installed-wheel TET4 development pilot

One native static TET4 case ran on Windows with Python 3.13.1. The public
`load_model` / `solve_model` / `save_result` path returned `status: PASS` and
the prospective TET4 comparator and balance limits passed. The result also
contains **`run_verdict: WARNING`**: its qualification traceability reports
six requested formulas and zero covered. This is not a qualification PASS.

The wheel was built from a clean Git archive of commit
`cfccf8329551c59b0349d86c2e5077d694801b26`, tree
`c3512656c821f7884b7d8fc017536bf6a46404dc`. The installed wheel's SHA-256 was
`1e13530d32a8b1158f1ec4c1d652ac5f47a1a9fd53935d38816be8534edad906`;
the model SHA-256 was
`914d0a0b0262929a3681dcb930589ba84af6bf439b294dc666c70042b9334443`.
Both solver packages were imported from the separate virtual environment.

The registered node was
`tests/l01/test_native_tet4.py::test_installed_wheel_tet4`. Its exact command,
manifest and receipt are retained locally with the supervisor. The second
preflight receipt SHA-256 is
`88d1451f7d257a6f764baf2b03efdb0f5845ff17d4dfa9cb50dc8f2e954090fd`;
the native attempt receipt SHA-256 is
`aaebd4878a2a887399bf09827b239be7a211486e6fdef82f5b5a180a86bd431c`.
The isolated controller commit was `a6c9a071af0c40b88be04926946e13c92eb564b1`;
its manifest SHA-256 was
`54213ebca0d9c95daaab2145db88068ce597fcb7b60fdaef6b41d6cb8914008b`.
The L01 controller modules and Windows adapter under `scripts/` include later
instrumentation changes; the controller commit above identifies the code used
for this initial attempt. The [dispatch patch](../../controller-dispatch.patch) applies to the isolated
snapshot of the existing development controller, not to this branch, which
does not contain that controller. The machine-specific manifest and complete
receipts stay with the isolated controller because they contain local paths.

The first attempt was stopped before model load because pytest had added the
checkout's `src` to its import path. Its identity guard refused to proceed.
The launcher was corrected, the attempt and its receipt preserved, and a new
preflight checked the pytest import path before the successful second attempt.
The first attempt is not counted as a native solve.

The successful process completed in 2.406 s, with exit code zero and zero
active job processes afterwards. Windows Job Object limits were 4 GiB aggregate
commit and 256 active processes; observed peak job commit was 138,219,520 bytes
and the sampled peak process count was three. Job commit is not RSS. There was
no Windows CPU quota; numerical thread environment variables were set to one.
The 60 s case deadline and capture caps were active. The 600 s suite budget
was not separately exercised by this single-case run.
This initial supervisor did not sample RSS or archive size, so this receipt
does not satisfy those monitoring observations required by the development
workflow. It remains preserved as an initial numerical observation; the
[instrumentation-change series](../remeasured-wheel-20261214/README.md)
records the added measurements.

The primary [result](result.json) SHA-256 is
`d8e673658cf9a9c17bd5e164234647ec03db2bfff3551716638c220bf13d505a`.
The original [comparison](comparison.json) and a separate arithmetic
[review](independent-review.json) are included. The review script reads the
primary JSON without importing the solver or comparators. It also checks each
reaction analytically. That reaction check was added after the pilot and is
post-hoc for this result, not a predeclared pilot acceptance criterion.

The traceability warning was investigated read-only in the installed
environment. The formula registry refers to documentation, reference and test
paths unavailable to that installed wheel; readiness reported 50 missing linked
paths and all six formula checks failed. No qualification status or threshold
was changed. Other L01 cases, actual restart, solver input refusal and mechanical
CI matrix coverage remain open.
