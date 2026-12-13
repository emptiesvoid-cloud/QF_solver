# J23 and J24: original PR files and public replays

This record compares `0.3.0@781c48940c158feb7b693bc1d6ff9dca33be6aef` with the original PR heads. It does not change any historical scientific verdict or authorize a new calculation.

The companion [file inventory](archive_recovery/j23_j24_original_pr_files.json) enumerates the files reported by GitHub as changed by each PR. Each row records the Git blob, byte length and SHA-256. On 2026-12-13 all 69 file bytes were retrieved from the commit-pinned raw GitHub URLs and matched those hashes. The corresponding recursive GitHub trees were not truncated and matched the local Git blob identities. A source byte stream can be obtained by substituting the recorded commit and path in:

```text
https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/<source_commit>/<path>
```

The inventory is a record of source files, including historical controllers and results, not an instruction to run them. Keep the original Git commits reachable in the existing remote archival refs or source branches. The immutable source commits and PR references are:

| PR | Original head | Destination of the significant contributions |
| --- | --- | --- |
| [#150](https://github.com/emptiesvoid-cloud/QF_solver/pull/150) J24B | [`de3f39c536da73cf43cd19bae58b27a78bb528b2`](https://github.com/emptiesvoid-cloud/QF_solver/tree/de3f39c536da73cf43cd19bae58b27a78bb528b2) | The four historical meshes, setups and nodal-load files are identical in 0.3.0. The archive-backed asset builder is adapted to the public replay manifest and checks the ZIP and embedded historical contract. The original frozen contracts, preflight records, result ZIP and figures stay at the original commit; [PR #173](https://github.com/emptiesvoid-cloud/QF_solver/pull/173) supplies checked ZIP recovery. |
| [#152](https://github.com/emptiesvoid-cloud/QF_solver/pull/152) J24C/D | [`9970fcbaa949166ef01f1b88e7f70bbb529481dd`](https://github.com/emptiesvoid-cloud/QF_solver/tree/9970fcbaa949166ef01f1b88e7f70bbb529481dd) | The public archive analyses retain the numerical routines while accepting explicit archive/output paths and using the public replay contract. Original reports, CSVs, figures, and the prospective J24D protocol stay at this commit. The protocol is a historical proposal, not authorization or a qualification. |
| [#149](https://github.com/emptiesvoid-cloud/QF_solver/pull/149) J23 | [`c4ce0c8dee95c557d10832076531238cb3ecee1e`](https://github.com/emptiesvoid-cloud/QF_solver/tree/c4ce0c8dee95c557d10832076531238cb3ecee1e) | The `.inp` is identical. Preparation, extraction and comparison have public adaptations, including explicit external inputs and stronger validation of node identities, reactions and times. The independent external calculation remains NOT_RUN. Original model/history, animation, source result, contracts, graphics and receipt stay at the commit; [PR #169](https://github.com/emptiesvoid-cloud/QF_solver/pull/169) supplies verified recovery of the model and history required by the public tool. |

The original and public contracts are not byte-identical: public replay manifests describe external data, while the original frozen execution documents and their source identities remain historical records. Consult [the replay guide](README_consolidation_030.md) and [the recovery guide](archive_recovery/README.md) for executable recovery and replay prerequisites. Retrieval and byte identity do not establish numerical equivalence of every historical output or confer a new qualification.
