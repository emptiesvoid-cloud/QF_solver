# Supplementary evidence producer C, version 1

This offline tool emits a named report from a content-addressed store. It has no solver, network, qualification or publication entry point. Two input classes are supported for preparation, synthetic fixtures and archived evidence. Native certification is held until an independent controller and approved measurement adapters are bound. A consistent report cannot grant admission.

Run `python -I -B scripts/qf_cicd_ph/producer.py STORE PLAN_SHA256 INVENTORY_SHA256 --ledger LEDGER`. Recompute with `--verify REPORT` instead of writing to the ledger. Exit codes 0, 1 and 2 mean consistent observations, out of limit and insufficient evidence respectively. Treat any other termination, missing output, or mismatch as an interruption. Keep the externally monitored receipt even if the command fails.

Each file under STORE is named by the SHA-256 of its nonempty bytes. The release controller must supply both digests independently, verify the Git source and environment, retain immutable blobs and own the persistent SQLite ledger. Hash agreement alone cannot establish provenance or prevent a privileged operator from replacing both records. The ledger records internal observation events in one transaction. Each provider job requires a distinct external receipt charged only once, regardless of the number of cases. Never add internal time to job time.

The executable example in recipe.py defines the closed schemas. A qf-ph/1 plan pins the producer bytes, source commit, tree, dependency archive, ordered cases, common clock, time window and budget. Each case pins model, mesh, generator and support-specific oracle. Repeated inputs are allowed only under separate named cases with their own execution, trace and observation identities. Enumerate every required component or sampling point by a stable unique key. Empty sets are rejected. Preserve original labels using a separate bijective index. Declare the unit of each measured value, using 1 for dimensionless quantities.

Close means |x − y| ≤ absolute + relative × |y|. Other operators are lt, le, gt, ge and type-sensitive equals. Numeric comparisons use rational arithmetic on the supplied binary64 values. Floating JSON tokens must round trip through the shortest decimal representation without numeric change. Ambiguous quantization is refused. No default tolerance, unit conversion or availability fallback is supplied.

A pre-solve refusal requires a separate linked guard trace, exact exception class, stage and code, no solve and all required observables. It remains EXPECTED_REFUSAL. A failure during a solve must never be recoded as this status. An untrusted guard report cannot prove which path ran. The controller must attest the trace independently. Expired, overlapping, incomplete or substituted records cannot yield a consistent batch. Evidence reuse across ledgers is outside this tool's trust boundary.

For a software-only exercise, import qf_cicd_ph.recipe with scripts on sys.path and call exercise with a new empty directory (pathlib.Path). It creates synthetic blobs, a private ledger and negative controls. Never point it at production evidence.

## Serial protocol

serial.run accepts an independently operated controller instead of a command string. The controller must authenticate the authority digest, refuse untrusted producers and adapters, verify source and dependency bytes at the point of use, acquire the exclusive lease, and own the trusted monotonic clock. The supplied plan, ledger and evidence store must be controlled independently of the worker. They must never be supplied by an untrusted submission. The offline CLI always rejects native declarations. The serial protocol has no built-in execution backend, no credential handling and no qualification authority.

The controller implements identity(), open(authority, plan_sha, seal_bytes), and a channel supporting now(clock_id), reserve(intent_bytes), observe(reserved_intent_bytes) and close(report_sha). The reservation step allocates two unique identities without dispatching anything. Both are retained before dispatch even if observation later fails. The channel must refuse duplicate or late requests, enforce both process-tree guards and stop at the deadline independently of Python. It retains the original receipt even on timeout, crash or validation failure. On an exception, preserve the incomplete stage, hold the cost and investigate. The external supervisor is responsible for containment and settlement. Neither a channel error nor an interrupted transaction permits automatic resumption.

Each attestation includes raw artifact references and the observer's own reduction alongside the executed source, dependency, generator, support and oracle identities. The controller must authenticate the independent observer and establish the meaning of the artifacts, including the complete expected sample inventory and units. A matching digest does not demonstrate a scientific link by itself. A controller supplied by the worker cannot provide independence. Counts, times and final digest must be acknowledged independently before publication of a report. A first out-of-limit observation closes the batch with FAIL and leaves unstarted cases pending. This internal ledger does not post external charges.

serial_recipe.exercise uses only synthetic inputs and requires the directory that recipe.exercise populated. It tests controller failure modes with an in-memory double. Successful fixtures do not demonstrate a native measurement adapter, a production controller or a complete campaign.

The controller must provide one normalized capture row per expected component, with exact execution and support identity. Archive the original native files as well. The producer reduces the component rows and checks them against both the measurement packet and the independent attestation. Capture decoding and scientific interpretation of solver-specific files remain responsibilities of the reviewed adapter. A durable closing intent precedes the external close call. Its response is a digest naming the receipt, which acknowledges the report before the closure field is appended. Missing receipts leave the batch held.

## Native preparation adapter

The controller entry for a completed pilot is
`terminal.conclude(root, manifest_pin, receipt_pin, ledger)`. Supply a Path
to the sealed evidence folder, two independent SHA-256 anchors and the same
durable local ledger for the entire mission. Call it only after the external
controller has stopped, checked the process trees and frozen the receipt.
The inner reader is not a stand-alone decision path. Any exception, missing
field or interrupted transaction holds the result. Never restart the solver
as a response to an evidence failure.

The initial preparation adapter is tet4-shear-free-ux/1. It checks a
one-cell SI shear problem using a rational oracle, separate support and
free residual scales, archived arrays, field exports and the controller
receipts. The ledger references the original cost without charging it again.
The engineering warning and inconclusive qualification assessment remain.

contracts.compile_routes reconstructs the nominal route inventory from
independently pinned archives. Its output cannot launch a worker or certify
a result. The G1 derivative records both operands of each comparison and
retains both symmetry tests under distinct keys. It requires separate
admission before use. The original failed rank remains failed.

The optional operands module prepares separate observer derivatives by
inserting a capture at the start of the named comparison function. The supervising
controller must provide the recorder in the isolated worker namespace,
authenticate its index independently and enforce the original units,
sampling and model contract. The two arrays are checked point by point
against the original reference-side tolerance. An aggregate maximum alone
cannot establish that result. Once an upstream cast has erased types, this
reader cannot reconstruct them. The ledger never promotes a historical failure.

## Queue and native control

Use `programme.build` with an independently pinned request, source tree,
Git identities and a complete ordered catalogue. Bind the input bytes,
generator tests, observer code, contract, units, rules, support and
resource limits to the queue. An identical input file can serve multiple
proposals. Each still needs its own rank, witness, intent and charge.

A supervised process calls `programme.receive` once for its registered
selector. It requires the queue digest in the authorized manifest, the
exact wrapper and working tree, and a fresh rank directory with a recorded
intent. Each rank runs in its own interpreter. The adapter must supply the
sealed common module, pinned external files and both process guards.
The generator path checks the original pytest item and a separate trace.
The comparison path records numeric operands and preserves native
predicates. The G1 observer keeps separate symmetry checks. Review the
original checks wherever the evidence contains no numeric pair.

Use `programme.reconcile` from the independent controller with the
externally trusted manifest and final receipt digests, mandate, dependency
digest, reviewer, complete order and durable ledger. It rereads both
process receipts, charges, raw data, units and checks. A historical subset
requires explicit pilot mode, records missing proposals and can only yield
PILOT_ONLY. A complete queue can yield COMPLETE_FOR_REVIEW. Neither result
is certification. Never reissue a consumed attempt after an exception.
A new authorization must identify any new work and the previous stop.

`programme.replay` exercises the provider handshake. Its channel is a
trust boundary. A channel supplied by the worker, a test double, or an
unauthenticated report cannot substitute for independent reconciliation.
The Windows profile requires separately authorized supervision and an
external store. No workflow is dispatched by this package.

## Reference worker

`reference.Fixture` binds exactly the registered WEDGE15 pilot items
inside the authenticated approved-fem partition. The original pytest
test bodies, limits and skip rules remain unchanged. The fixture cannot
authorize an individual invocation outside the approved worker.
