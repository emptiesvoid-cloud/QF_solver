# Preparing a release reference

This procedure describes the proposed reference producer. Use it only after
the code owner has reviewed the producer and it has reached the protected
working branch through the normal development process. The [development
and release rules](development.md), scientific authorizations, evidence
policy and publication policy continue to apply. A local plan, a successful
simulation or an environment approval alone cannot qualify a release.

## Freeze the inputs

1. Confirm the full working-branch SHA, its tree and its `src` tree remotely.
   Record the previous published tag object and peeled commit. Update the
   reviewed `.github/release-data/release-intent.json` and the prospective
   resource delta in `distribution-resources.json` in the producer PR.
   Compare the intent with actual distribution metadata. Keep past evidence
   and the historical coverage and omission contracts immutable.
2. Use a detached, clean, full-history source checkout with Git line ending
   conversion disabled. Keep all generated inputs and receipts outside it.
   Install the reviewed standard and documentation dependencies. Use the
   same Python minor versions and limits as the reviewed profiles.
3. Build from the frozen source. Use one recorded UTC `SOURCE_DATE_EPOCH`
   derived from the latest change to the selected package inputs. Normalize
   new unsigned archives only, before sealing. Verify wheel executable modes
   against a reviewed JSON list of actual wheel destinations. An empty list
   is appropriate only when the source and installed-mode inventory justify
   it. Validate RECORD before and after normalization, compare every member,
   rebuild from sdist, install both routes in clean environments, and retain
   independent wheel and sdist SHA-256 fields alongside each outcome.
   Compare the two UTF-8 descriptions with README and render both using
   Warehouse-compatible sanitization. Review findings on the selected
   payloads independently of any repository-archive disposition.

## Collect and reconcile

Run from the reviewed producer with external pytest plugins disabled.
`SOURCE` and `PRIVATE` below are absolute paths to separate directories.
Use the shell's equivalent variable syntax on Windows.

```sh
python -B scripts/ci_collect_release.py --source "$SOURCE" \
  --extra-module tests/qf_cicd_031/test_fast.py \
  --extra-module tests/unit/test_errors_serialization.py \
  --output "$PRIVATE/observations.json"
```

Collection runs one explicit function at a time with `--collect-only`.
It checks the Git delta from the pinned test baseline, including new files,
and the hashes of all previously selected modules. Any missing historical
case, collection failure, unsupported dynamic suite or ambiguous identifier
requires review. Do not silently drop it. Review helpers, conftests, dynamic
imports and fixtures independently. Collect unchanged modules explicitly
when they contribute a new selection.

Preserve the observations. Add `p0_supplement`, a list of existing reference
identifiers from error serialization, `p0_reasons` keyed by those identifiers,
and `separate_profiles` mapping names to exact lists, to a working copy
named `collection.json`. In `dispositions.json` give every newly observed
identifier exactly one disposition. The supported objects contain
`profile`, `partition` and `reason`, or `separate_profile` and `reason`, or
an explicit `exclude` reason. A change to a previously excluded Owner
witness needs explicit reconciliation in the scientific admission.
Development checks and fast CI carry no solver coverage credit.
Use the prospective catalogue for the complementary inventory as well.

```sh
python -B scripts/ci_release_reference.py plan --source "$SOURCE" \
  --collection "$PRIVATE/collection.json" --dispositions "$PRIVATE/dispositions.json" \
  --output "$PRIVATE/plan.json"
python -B scripts/ci_release_reference.py preflight --source "$SOURCE" \
  --collection "$PRIVATE/collection.json" --dispositions "$PRIVATE/dispositions.json" \
  --output "$PRIVATE/software"
python -B tests/release_admission/exercise.py --source "$SOURCE" \
  --collection "$PRIVATE/collection.json" --dispositions "$PRIVATE/dispositions.json" \
  --output "$PRIVATE/doubles.json"
```

The historical R11 file supplies verified stage limits, selection anchors
and coverage controls. The new plan derives the actual test order, module
hashes, source, release intent and privacy comparison base. The six raw
branch databases must agree on source and event. Combine once for the 80%
global check. Require 90% on each P0 module using its best individual
eligible report. Never pool isolated P0 and global inputs. A failed
mandatory case leaves the entire run failed even if diagnostics continue.
An interrupted stage cannot be retried under the same request.

## Review and protected execution

The external reviewers must authenticate the underlying records and their
authors, check non-overlapping responsibilities, validate the resource
budget and confirm zero M2-J transitively before signing. Verify all real
non-FEM preflight cases and refusal tests, numerical prerequisites, native
gates, historical exclusions and authorizations on the exact frozen tree.
Resolve archive rights through the applicable review process. Keep private
records off GitHub. Hashing a file establishes its bytes only.

A private JSON index supplies `source`, `plan_sha256` and `catalogue_sha256`
from the reconstructed plan. Its `files` object maps `mandate`,
`zero_m2j_review`, `software_preflight`, `catalogue_review`,
`composition_inventory`, `wheel` and `sdist` to the actual originals.
Each reviewer reconstructs the request locally and compares its exact
bytes with the proposed file before the event identity is signed.

```sh
python -B scripts/ci_release_reference.py request --source "$SOURCE" \
  --collection "$PRIVATE/collection.json" --dispositions "$PRIVATE/dispositions.json" \
  --reviewed-inputs "$PRIVATE/reviewed-inputs.json" --output "$PRIVATE/reference.json"
```

A distinct contributor opens a draft PR from `release/reference-VERSION`
to `working_VERSION`. The single child of the frozen base must add only
`.github/release-data/VERSION/reference.json`. Check the contents for
sensitive data before submission. The Owner marks the reviewed request
ready. Validate the merge parents, tree, code owner approval on the exact
head, live event, attempt, probe outputs and independent recollection.
The unsigned observation in `verified.json` identifies the run. The Owner
must validate the admission. The Owner or an explicitly delegated technical
operator supplies the matching material through the protected channel. The secret
references are `QF_REFERENCE_MANIFEST_JSON`, `QF_REFERENCE_MANIFEST_SIGNATURE`
and `QF_REFERENCE_MANIFEST_AUTH_SECRET`. Never commit or log their contents.

### Delegated reference authentication

The Owner may authorize technical signing, provisioning, specific environment
approvals and retirement in advance. Bind the original private mandate to
`reviewed_sha256.mandate` in the request. Before approving the exact head,
the Owner checks the mandate and its digest, including the repository, release,
source and tests, producer, plan, catalogue, thresholds, validity window,
remaining machine budget, zero M2-J and delegated actions. The Owner must
personally approve the exact head as CODEOWNER before marking the PR ready.
A local file, a digest alone or a successful check grants no authority.
The first matching ready event consumes that request for one run and
attempt 1. No retry, publication, scientific waiver or change to protections
is delegated by this procedure.

Reconstruct the live event and reconcile all five probes before signing.
Check for pytest import name collisions within each planned batch. Use a
dedicated random HMAC key independent of the contributor App. Verify locally
before provisioning and again before each authorized admission. Serialize all
writers to the protected environment. Preserve the same identity and key until
the run ends and its receipts have been verified. Reconcile uncertain writes
against the service before proceeding. Never replace unknown material or
repeat an ambiguous approval. Retire only the campaign's own entries after
verification. Preserve adverse results and require a new reviewed request
after a failed attempt.

Every supervised segment checks the live approval, event and authenticated
manifest before it starts. Six protected jobs pass the previous ledger
digest in sequence. Check remaining machine time before each approval.
Any changed input, run, attempt or governance invalidates the association.
Keep the request separate from the scientific source. After completion,
verify from the exact synthetic merge with a detached source checkout,
read-only GitHub access, and the same authenticated manifest supplied
through the protected verifier channel.

```sh
python -B scripts/ci_release_reference.py verify --source "$SOURCE" \
  --artifacts "$PRIVATE/receipts.json" --output "$PRIVATE/reference-verification.json"
```

The artifact index includes a `probes` object keyed by the five OS and Python
matrix cells, such as `ubuntu-latest-3.13`. The six remaining keys are
`reference`, `docs`, `linux310`, `win310`,
`win313` and `finish`. Each entry supplies `workflow`, `event`, `head`,
`run_id`, `attempt`, `name`, `artifact_id` and `sha256` from the actual
service. Verify the artifact bytes before expiry. Preserve all raw records.

A reference receipt covers only this selection. The composition inventory
requires its own authenticated runtime, dependencies, limits, exact cases,
CLI routes, MITC4 observables and evidence. Use `ci_release_composition.py`
with the same `--collection` and `--dispositions` plus the external
`--wp14-archive`. The recovered evidence helper verifies its seven members.
The older producer's unrelated research fixtures provide no execution
credit. Historical R5 results, a local review, and passing fast tests
cannot substitute for the complementary authorization and receipts.
Stable integration and publication require their separate decisions.
