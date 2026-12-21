# F36 segment-2 archive inspection

Internal reader of the exact archived F36 prefix. This is a read-only adaptation of replay_partial_step78.py at 4db1a3fd9baa07fc9432b11a9c021ec7ee6f31b7. The input hashes and failure interpretation are bound to the report at 580f17bc. It reads the saved segment inputs, summary, ledger, checkpoints and correction-system files. The historical F36 worker has no role in this entry point.

~~~sh
python -m research.f36_archive.inspect_prefix --segment <segment-2> [--previous <frozen-step-46.npz>]
~~~

The JSON output keeps the original PROCESS FAILED / INCOMPLETE_OR_INVALID / UNVERIFIED dispositions separate from the offline inspection. The state at step 62 has incomplete diagnostics. The attempt at step 78 failed. If the optional step 46 checkpoint is available, the reader reports the maximum component difference between stored displacements in metres. It does not reconstruct missing diagnostics or recompute forces, residuals or mechanical balances. This reader is limited to the exact archived packet and uses the existing NumPy dependency.
