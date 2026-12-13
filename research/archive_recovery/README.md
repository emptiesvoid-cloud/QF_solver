# Recovery of archived research inputs

The manifest identifies Git blobs in the public commit
`b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf`, formerly the head of
`qfusion-method`. The annotated tag `archive/20261213/qfusion-method`
preserves that commit and its history; recovery URLs remain pinned to the
commit itself. See the [archive decision](../README_archivage_sept_branches_20261213.md).

```text
python -m research.archive_recovery.recover --output <new-directory-outside-checkout>
```

The program downloads each blob from its commit-pinned raw GitHub URL,
checks its byte count and SHA-256, preserves it under `git-blobs` and
writes the verified replay input under `replay-root`. Existing output
directories are refused. For J10 result.json and the J11 CSV, the replay
copy normalizes line endings to LF and then converts LF to CRLF. Both the
original and replay hashes are recorded. The three guard frequency inputs
are stored under J16 in the source commit and reproduced at the J17 paths
required by the J22 contract.

The J19 replay JSON and historical J19 and J21 contracts are retrieved
from commit `8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579`. The J19 contract
also requires LF-to-CRLF reconstruction. J22 additionally verifies its
source code hashes, matrix and vector fingerprints and execution limits.
Recovering the inputs does not execute the supervised replay or establish
a new qualification.

For the J24B archive, use a separate new output directory:

```text
python -m research.archive_recovery.recover --collection j24b --output <new-external-directory>
```

This recovers the historical ZIP from commit `de3f39c536da73cf43cd19bae58b27a78bb528b2`
and checks it against the current J24 public replay manifest. The ZIP is
the input expected by the J24B, J24C and J24D archive tools. It is not
extracted or altered by the recovery command.

## J8 HEX8-SRI method archive

```text
python -m research.archive_recovery.recover --collection j8 --output <new-external-directory>
```

Under `replay-root/research/j8_hex8`, use `inputs/` as `input_root` for
`research.j8_hex8.recovery.recover_method_archive`. For each case key
(`regular` or `near_degenerate`), use its subdirectory under
`results/diagnostic-2026-11-16/`. Pass `original_diagnostic_snapshot.json`,
`method_solutions.npz`, `frozen_execution_manifest.json` and
`frozen_contract.json` in that order, then a fresh output file path.
The function reads the saved vectors and associated J7 states. Historical
geometry-contrast calculations and their outputs are held in the
[original J8 inventory](../README_j8_j22_original_pr_files.md).
