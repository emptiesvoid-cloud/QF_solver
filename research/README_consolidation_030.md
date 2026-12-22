# Offline research replays for QF Solver 0.3.0

The tools in this source lot process prepared models and archived numerical states. J16 keeps the original guard outcomes. J22 checks the residual of the represented linear system. The independent J23 calculation remains NOT_RUN. The J24 replay reproduces the historical observations on the frozen torsion states.

Keep the separately held evidence in a directory outside the repository. When running archive-backed tests, set QF_RESEARCH_ARCHIVE_ROOT to that directory. The input paths and SHA-256 values appear in the public replay contracts and are checked when the original data are read. The research archive is independent of the optional controlled V&V documentation corpus.

| Replay | External dependencies and entry point |
|---|---|
| HEX20 nodal bending | The [0.3.0 integration register](hex20_nodal_bending_port/REGISTRE.md) identifies the three confirmations on newly assembled systems, the six installed-wheel replays, and the QUAD8 and activation-scope regressions. |
| J7 distorted | The explicit experimental route and the wheel readback results for the 108-free-DOF witness at ν = 0.495 are recorded in the [J7 register](j7_distorted_port/REGISTRE.md). |
| J8 | In recover_method_archive, pass input_root pointing to the two J7 result/state pairs. Supply the original J8 diagnostic snapshot, method vectors, execution manifest and frozen contract separately. |
| J11 HEX8 | Run python -m research.j11_hex8.postprocess_archive with the public contract and the archived raw NPZ and result JSON. Use --help for the named input and output options. |
| J11 TET10 | Run python -m research.j11_transient.j10_spatial_pairwise_v3 with --result, --states and --output. Supply the archived J10 result JSON and time histories. The public contract uses the historical corrected v3 time grid. |
| J16 | Run python -m research.j16.replay_j15_harmonic_plot with --input, --output and --manifest. Supply the historical J15 sweep containing the exact peak probe. |
| J22 | Use research/j22/contracts/nafems13h_public_replay.json. Pass --input-root with the historical repository-relative layout and --j19-result with the archived J19 replay JSON. Run research.j22.archive_provenance with --stage preflight, then research.j21.supervised_exact with the same --contract and --input-root, then research.j22.archive_provenance with --stage compare and --run pointing to the supervisor journal. Use fresh output directories. |
| J23 | The committed .inp is ready for inspection. Run prepare_abaqus_case.py with --data-dir pointing to the archived model and history NPZ files and --output-dir for the rebuilt deck and traces. The separate public equilibrium record contains the original checkpoint observables and source digest. |
| J24 | Use --archive with the verified J24B ZIP for build_site_assets.py and analyze_archived_campaign.py, with separate output directories. Then pass the J24C output to analyze_h1_arc_offsets.py through --j24c. The public manifest binds the historical archive and contract by digest. |

The full J19/J21 launch contracts, J11 v1 and its failed attempt, the J23 animation, the full J24 receipt and the J24D prospective protocol remain in the historical archives. The public manifests carry forward the applicable source identities and input digests. Preserve the historical verdicts under the original execution identities.
