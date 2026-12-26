# Example inputs in QF Solver 0.3.1

Wheel data files are installed beneath the environment prefix, generally
`<sys.prefix>/examples/`; obtain the prefix with `python -c "import sys; print(sys.prefix)"`.
These examples carry forward the documented 0.3.0 routes. See the 0.3.0 erratum in the repository before reusing results from affected configurations.
Copy an input to a working directory before use. Example availability and a
completed analysis do not grant a general qualification.

| Purpose | Input or procedure | Scope |
| --- | --- | --- |
| Linear solid | `examples/tet4_static.json` | Standard API or CLI model. |
| Historic shells | `examples/mitc3_shell_static.json`, `examples/mitc4_shell_static.json` | Different historical formulations, with their own restrictions. |
| Frozen historical MITC3 membrane | `examples/mitc3_membrane_frozen.json`; SHA-256 `a89ccd596e6fa8d5706cddb62dfea46011b2a1e15879bd79a570fb8dab016656` | One recorded triangular membrane patch only; no extension to bending, shear or roofs. |
| Frozen historical MITC4 static | `examples/mitc4_static_frozen/{plate20mm,plate2mm,scordelis_lo}/model.json` | Original 40×32 plate and 40×40 roof input bytes. Each recorded bounded scope remains restricted to its own model, route and observables; roof 40→60 convergence failed. |
| Frozen historical MITC4 harmonic | `examples/mitc4_harmonic_frozen/model.json`; SHA-256 `656440ffd471a9ecb88ae0f68c012162d22594e4e89e9bf2f5962a334e946386` | The recorded MITC4 8×2 response only; it does not supply the separately recorded MITC3 input or qualify other frequencies or damping. |
| Frozen MITC3+ harmonic witness | The installed scope record is `solveur/compatibility/mitc3_frf_030_owner_promotion.json`. Use `qf-solver qualification-scope --input <model.json>` to inspect a supplied model. | `MITC3-FRF-030-24x6` is bounded to the frozen planar isotropic undamped 24x6 cantilever, its supports and load, and the signed complex mean global UZ at nodes 168-174 at 0.8225, 2.0563, 4.1126 and 6.1689 Hz. The exact guard is opt-in through `analysis.parameters.experimental_exact_mitc3_guard`. The original native evidence is excluded from public distribution and the frozen input is not a standalone wheel example. The scope record alone cannot reproduce the reference comparison. |
| New shell selection | `examples/experimental_shell_hct3_inspect.json`, `experimental_shell_mitc4d_n_inspect.json`, `experimental_shell_mitc4d_d_inspect.json` | Read and inspect only. QF-HCT3 is `EXPERIMENTAL`; QF-MITC4D-N/D are `RESEARCH`. Public resolution is closed for all three; MITC4D validated exports remain closed even with a reviewed registry. See [the shell guide](experimental_shells.md). |
| HCT3 frozen B1 input | `examples/experimental_shell_hct3_b1.json`; SHA-256 `e3e5cc55ccf17a16055e4d290e5674c01a1d5916389569a83b46dc05bd5c4ec6` | Exact documented plate geometry, material, analytic load and support; inspection only. Prior fixed-state replays on Windows and Linux do not establish a new solve on this wheel. |
| Frozen HEX8-L1 | `examples/j7_hex8_l1_16/model.json` | Exact J7 input, SHA-256 `827bd5cdad860fd9d52097f170b871be7a95a7c4d0e5d7f420769b8efb8a150a`. Only its recorded signed weighted tip UZ has the cited bounded status; no extension to other geometries or dynamics. |
| HEX8-EAS | `examples/hex8_eas_inspect.json` selects `HEX8_EAS_EXPERIMENTAL` in a one-element, homogeneous isotropic, small-strain, direct linear-static input. | Illustrative experimental input; no new solve was recorded for this example. This is not a general EAS qualification; preserve the historical failed cases. See the [versioned route documentation](https://github.com/emptiesvoid-cloud/QF_solver/blob/1a554fbddda001d610e07f93f492c24faf1301fb/docs/verification/hex8-eas-experimental-route-2026-11-25.md). |
| Frozen HEX20 L2 | `examples/hex20_regular_l2/regular-l2.json`; its `check.py` default validates the model without solving. | Exact model SHA-256 `97b589bd793697c5d6513cf390bb250459f66b0d4fa3f5fc8491ba436ba3eb78`; the formal scope applies only to the recorded model and conditions. |
| Dynamics | `examples/tet4_transient_dynamic.json`, `tet4_harmonic_response.json`, `mitc3_newmark_cantilever.json` | Direct and reduced routes have separate applicability and evidence. |
| Nonlinear | `examples/tet4_nonlinear_static.json`, `tet4_geometric_nonlinear_static.json`, `tet4_elastoplastic_static.json` | Inspect warnings and route-specific evidence. |
| J23 transient comparison | The repository guide `examples/j23_tet10_transient/README.md` describes a historical comparison. | QF/Code_Aster comparison is descriptive and Abaqus was not run. The native archive is excluded from public distribution. The replay cannot be reproduced from the published example or wheel alone. It requires separately authorized original inputs and the matching research scripts. No public download of the excluded archive is provided. |

The EAS exact-residual diagnostic and acceptance options are distinct and
mutually exclusive. The latter is opt-in via
`analysis.parameters.experimental_eas_exact_residual_acceptance=true` only
within the [documented direct linear-static EAS route](https://github.com/emptiesvoid-cloud/QF_solver/blob/1a554fbddda001d610e07f93f492c24faf1301fb/docs/verification/eas-exact-acceptance-experimental.md).
The existing guard runs first and historical rejections remain recorded.

The [Newton exact-residual option](https://github.com/emptiesvoid-cloud/QF_solver/blob/1a554fbddda001d610e07f93f492c24faf1301fb/docs/verification/c24-newton-exact-policy-2026-11-26.md)
is also explicit and off by default. Its standard and F36 profiles have
different bounds; absent monitoring or inconsistent evidence leaves rejection
in place. Neither option promotes a scientific qualification.

## Offline archive tools

Three bounded M3 readers are available with explicit input paths. They do not
run the solver and do not bundle the original archives. Availability of a
private or historical input must be established separately.

```text
python -m qf_solver.archive_tools.j10_geometry --help
python -m qf_solver.archive_tools.f36_prefix --help
python -m qf_solver.archive_tools.j34c_archive --help
```

J10 accepts only its authenticated [result JSON](https://github.com/emptiesvoid-cloud/QF_solver/blob/0d6b6384c7b334d664e7645d75c8413499b9036f/research/j10/results/diagnostic-2026-11-16/hex8_j7_distortion/result.json)
and [geometry state](https://github.com/emptiesvoid-cloud/QF_solver/blob/0d6b6384c7b334d664e7645d75c8413499b9036f/research/j10/results/diagnostic-2026-11-16/hex8_j7_distortion/hex8_j7_distortion_states.npz).
Download the raw bytes; the reader checks both SHA-256 values before writing.
F36 retains the failed
step 78 and the partial status of the accepted prefix. J34C accepts only the
registered J33S-002, J33U-003 and J33V-001 cases and preserves the historical
`PYTEST_FAILED` and `RESULT_ARCHIVE_INCOMPLETE` dispositions. These tools
check saved evidence; they do not recompute mechanical balances or validate a
new result. The exact J33V historical controller and full J33S-001 summary
remain unavailable in the reviewed corpus.

For supported historical models the public entry points are `qf_solver.load_model`,
`qf_solver.inspect_model`, `qf_solver.preflight_model`, `qf_solver.solve_model`,
and the `qf-solver` CLI. Consult `qf-solver --help` and the installed package's
qualification records before choosing a route. Do not solve an experimental
shell inspection example using these historical entry points.
