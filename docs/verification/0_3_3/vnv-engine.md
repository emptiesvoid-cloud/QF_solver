# V&V evidence and scalar comparisons

Development proposal for 0.3.3 · F1 · `bounded-scalar-v1`

A successful comparison establishes a specific claim about the supplied records. For example, an error of zero at the finest sampled level establishes agreement there at the recorded precision. It cannot establish an exact solution, an asymptotic rate or independent approval. The development checks described here confer no release qualification.

## Reading a study

```python
from solveur.api import run_vnv_study

result = run_vnv_study("study.json", "new-output")
print(result.automated_verdict, result.owner_decision, result.status)
print(result.evidence["missing"], result.evidence["unresolved"])
print(result.oracle["scope"])
```

Use a fresh or empty output directory. Review `comparison.json`, `study_report.md` and `vnv_manifest.json` together. A directory left by an interrupted attempt may contain partial data. The reader must verify completion and hashes before reuse. An exception while loading a mandatory input does not produce a successful study.

Input schema 1 remains available. The comparison record keeps schema 2 and adds a policy identifier, `evidence_assessment`, `oracle_binding`, metric units and reasons, and order diagnostics. Consumers with closed lists of fields or verdicts, numeric-only plots, or a previous assumption that `relative_error` always contains a number need review before adoption.

## What must be present

The runner builds the required identifiers from the study before examining the observations. They cover reference binding, both sources, the declared observables at each level, visualization agreement, required deformation artifacts and the selected convergence properties. The existence checks on visualization files do not certify the physical fields inside them.

| Evidence | Effect on the automatic assessment |
| --- | --- |
| A failed check, unknown check, duplicate result, contradictory record or unknown check state | `FAIL` |
| No required plan, a missing required row, or a required `INCONCLUSIVE`, `NOT_RUN`, `NOT_APPLICABLE` or `PENDING_REVIEW` | `INCONCLUSIVE` |
| A warning or an optional `INCONCLUSIVE` or `PENDING_REVIEW` | `WARNING` |
| Optional absence, `NOT_RUN` or `NOT_APPLICABLE` | Neutral if the required checks pass |
| All required checks pass and no adverse evidence remains | `PASS` |

The table is ordered by precedence. Optional failures remain failures. Exclude an inapplicable obligation from the plan with a documented reason before observing results. Repeated identifiers in the plan invalidate it. If an obligation has no admissible measurement, it cannot be inferred from other successes.

An automatic failure takes precedence over review. Otherwise an explicit rejection sets `REJECTED`. An automatic warning or unresolved requirement cannot be approved by a review flag. After automatic success the recorded decision determines `ACCEPTED`, `ACCEPTED_WITH_RESERVATIONS` or `PENDING_REVIEW`. Author, independence and review fields record declarations. They do not authenticate the reviewer. A change to a declaration changes the study bytes.

`qf-solver vnv-compare --study study.json --output new-output` returns exit code 4 on a completed comparison with any automatic verdict other than `PASS` or an explicit rejection. Add `--require-approval` to reject pending review as well. A successful command without that option can still be awaiting review. Input and execution errors follow the separate CLI error path.

## Scalars and units

For measurements `q` and references `r` use the same observable identifier, extraction, unit and unit system at every level. The optional `quantities[].unit` binds the expected label even if the two files agree on a wrong label. There is no implicit conversion or dimensional inference. Legacy files without a unit in the study establish label agreement between producers only. The study describes the extraction, which requires independent checking against the actual data.

* `absolute_error` is `|q − r|` in observable units.
* `relative_error` in a comparison record is `|q − r| / |r|` for nonzero `r`. It is null at zero, even for equal observations.
* The acceptance metric for a relative study uses `scaled_error = |q − r| / max(|r|, absolute_floor)`. The floor is in observable units. A positive floor that changes the denominator must be explicitly specified. A zero denominator or an active implicit floor yields `INCONCLUSIVE`. Use an absolute contract for a zero target unless a scale is justified in advance.
* `limit` and `finest_error_limit` are positive inclusive bounds in metric units. Absolute comparisons retain the observable unit. Normalized comparisons use unit `1`. The per-level bound and finest-level bound apply independently.

The comparator works with rational values of the stored finite scalars before rounding for display. This protects the boundary comparison, including cases where displayed values coincide. It does not recover information lost before input or during conversion of decimal real data to binary64. Non-finite inputs, ambiguous JSON keys, booleans in numeric fields and integer inputs that would silently lose precision are refused. An unrepresentable diagnostic is null. A provable violation remains a failure. A passing metric that cannot be represented remains unresolved.

## Observed order

Use at least three positive, distinct characteristic sizes in decreasing order. Nonuniform refinement is allowed. All samples must have positive errors strictly above `convergence[].error_resolution` for an order measurement. Its default is `1e-15` in metric units. Declare the resolution independently of the observations. The same resolution bounds a tolerated increase in the non-increasing trend check. Rounding, censoring and missing samples are reported separately. No samples are removed to make a fit possible.

For resolved samples set `x = ln(h)` and `y = ln(error)` and center both. The reported order is `sum(x y) / sum(x²)`. The minimum-order check compares `sum(x (y − p x))` with zero, accounting for logarithm rounding before displaying the slope. A narrow ambiguous boundary requires a separate exact power-ratio proof or remains inconclusive. An increasing segment can fail the trend requirement even when the fitted slope passes. A constant, resolved error has slope zero. A zero tail has no measurable log slope.

| Errors at sizes 4, 2, 1 | Observed order | Effect of requiring order ≥ 1 and non-increasing error |
| --- | --- | --- |
| 1, 0.5, 0.25 | 1 | Both pass |
| 1, 0.25, 0.0625 | 2 | Both pass |
| 1, 1, 1 | 0 | Order fails |
| 0.1, 0, 0 | Unresolved | Order inconclusive |
| 0, 0, 0 | Unresolved | Order inconclusive |
| 1, 0, 0.1 | Unresolved | Trend fails |

Omit `minimum_order` only when no rate is claimed. The finest-error and any requested trend checks still apply. The examples describe rates and trends only. They assume no separate violation of an error bound.

## External reference review

The default scope `declared_data_only` compares supplied data. To require an externally reviewed reference set `acceptance.require_oracle` to `true`. The optional `reference.verification` values `required`, `verified` and `unverified` also require an external digest. Declaring `verified` never supplies the digest. A reference marked `unverified` cannot pass even with a matching digest.

An independent reviewer should first verify the scope, model, units, observable extraction, levels, uncertainty, resolution, thresholds and reference derivation. Freeze the study and normalized reference bytes. Compute the pin from that separate copy. For a study with canonical level identifiers, the following code uses only the Python standard library.

```python
from hashlib import sha256
import json
from pathlib import Path

path = Path("reviewed/study.json")
raw = path.read_bytes()
levels = json.loads(raw)["levels"]
references = {
    level["id"]: sha256((path.parent / level["reference_result"]).read_bytes()).hexdigest()
    for level in levels
}
payload = {
    "protocol": "qf-vnv-reference-v1",
    "study_sha256": sha256(raw).hexdigest(),
    "reference_sha256": references,
}
encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
pin = sha256(encoded.encode("ascii")).hexdigest()
```

Supply the approved digest as `oracle_sha256=pin` or `--oracle-sha256 HEX`. Missing required approval evidence is inconclusive. An identity mismatch fails. The digest covers study and reference files, including their formatting. It excludes evaluated QF output bytes, separate visualizations and reviewer identity. Those need their own evidence. A digest copied from the candidate's report can verify file identity but cannot supply independent scientific review.

## Other callers and migration

* `assess_result(result, required_checks=[...], optional_checks=[...])` compares audit records with a separately declared inventory. Compact counts cannot prove a named check. Without an explicit plan the legacy scope covers only submitted records and consistent compact counts. It cannot detect wholly omitted obligations. Missing evidence maps to a warning under quick or engineering profiles and blocks strict or qualification profiles. The public run verdict keeps `PASS`, `WARNING` and `FAIL`. Inspect `evidence_assessment` for the cause. The trust score never certifies a result.
* The V2 scalar runner checks its primary declared observable. A `present` rule requires a non-null value. An `exact` rule checks recorded data equality and distinguishes booleans from numbers. A zero relative reference requires a different contract. Provide `ExecutionOutput.units` when checking the producer unit is required. Without it the legacy scalar protocol assumes the declared unit. Separate composite oracles need their own executors. Reading a historical catalogue does not establish scalar executability.
* Only an executor exception can satisfy an expected failure. Use a structured schema-2 failure with stage, type, reason and code for prospective tests. Schema-1 text-only expectations cannot yield a new expected-failure pass. Their reason remains available for review. Reproducing a failed, unavailable or resource-limited run does not give a favourable replay verdict. Archive original evidence before reassessment.
* The legacy registry adapter no longer treats unrelated read, decoding or export failures as expected invalid elements. For its executable inverted-element cases it checks geometry rejection during the solve stage. A warning requires review. This change needs physical confirmation in a separately authorized campaign. Historical release records retain their original meaning.

F1 exercises synthetic scalars, records, doubles and archived metadata. Do not infer validation of a material law, finite element, physical model, external solver or historical qualification from this work.
