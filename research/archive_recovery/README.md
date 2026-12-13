# Recovery of archived research inputs

The manifest identifies Git blobs in the public commit
`b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf` of `qfusion-method`.
Keep the source branch while the broader historical corpus remains unaudited.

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

J22 also requires its exact historical J19 replay JSON and the contracts
listed in `research/j22/contracts/nafems13h_public_replay.json`. These
files are not included in this recovery set. Recovery of the three NPZ
files alone does not establish a complete J22 replay. No new solve or
qualification is implied by these files or their recovery.
