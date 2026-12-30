# Reading a convergence or scalar result after F1-R1

This development proposal supplements [the bounded scalar policy](vnv-engine.md).
It does not qualify QF Solver 0.3.3. It changes evidence handling only. No
mechanical equation, comparison limit or release threshold changes.

## Which computations support the fitted order?

Inspect `qf_observations` in `vnv_manifest.json` and the mandatory
`OBSERVATIONS` check in every multi-level run. The records bind each level to
the case, producer run, normalized file digest, reported mesh, observed
characteristic size, scalar values, units and any source identities available.
The reference pin covers the study and its reference files. It cannot certify
the origin of a solver measurement.

A minimal input fragment for one level of a multi-run study is

```json
{
  "producer": {"name": "QF_solver", "version": "0.3.2", "run_id": "job-187", "level_id": "h2"},
  "mesh": {"characteristic_size": 0.025},
  "quantities": {"tip_uz": {"value": -0.00037, "unit": "m"}}
}
```

Record the size from the mesh used by the calculation. Do not copy planned
sizes into old files to recover a missing order. Keep the underlying mesh,
unreduced result and producer receipt. If several observations share a run,
supply a unique `producer.observation_id` per observation and a separate
`artifacts.source_mesh` path per mesh. File contents are hashed. A renamed
copy has the same digest. When present, `level_id`, `mesh_id`, `run_id`,
`observation_id`, `source_mesh_sha256` and `source_result_sha256` in the
producer or diagnostics must agree with their other declarations.

| Situation | Outcome |
| --- | --- |
| Different source runs, corresponding recorded sizes and equal scalar values | Eligible for comparison. Equal numbers alone say nothing about independence. |
| Missing observed size, ambiguous shared run, reused mesh identity or repeated underlying observation | Unresolved observation binding. No measured order, monotonicity claim, finest-level approval or convergence plot. |
| File reused byte for byte, inconsistent sizes or conflicting level or artifact digests | Input rejected. |
| Independent physical check fails on an unbound series | Failure takes precedence over an unresolved order. |
| Single-level comparison | No multi-level binding or order claim. |

The two bundled benchmark importers copy their source VTU unchanged.
Some status-only result files are identical across levels. In these imports
the primary digest and the field digest identify the observation together.
The field must be present and match its unique manifest row. A mesh named by
a row digest must also be available. Reusing the same mesh and field under a
different run identifier or reformatting the primary JSON leaves the order
unresolved. A repeated mesh with missing field evidence cannot establish
independence in either input order.

For a retained JSON result object, `result_content_sha256` records the
content digest independently of the raw digest. Duplicate JSON keys are
invalid. A file with the same parsed result and the same measured field
cannot serve as a new observation, even without a separate mesh file.
The content comparison follows the V&V binary64 reader for real tokens.
Integral real values compare like their exact integer equivalents.

Inspect `mesh_sha256` for the supplied bytes and `mesh_support_sha256` for
a recognized standalone mesh. For JSON node arrays paired with segments,
elements, cells or connectivity arrays, this second check compares the
serialized geometry after JSON parsing, ignoring formatting, object key order
and unrelated top-level labels. A Gmsh mesh carrying node and element
sections is compared by file digest. Repeated standalone geometry cannot
demonstrate refinement by changing only the field. Opaque containers shared
across runs require distinct verified fields. A header alone does not identify
the geometry. No equivalence under node renumbering, unit changes or general
geometry transformations is inferred. A source digest supplied without a
retained source is a claim about that source. It does not authenticate the
producer.

These checks establish consistency within the supplied evidence. They cannot
detect an invented history with mutually consistent identifiers and sizes,
recompute the mesh metric from an arbitrary model or establish chain of
custody. For a certification decision, verify original results, jobs, mesh
metrics, units and reduction methods independently.

## Callback and replay contracts

Return an `ExecutionOutput` or a mapping with `observables`. Use mappings for
`units`, `provenance`, `artifacts` and named observations. Keys must be unique,
nonempty strings without outer whitespace. JSON duplicate keys are errors.
Pair sequences are never converted to these objects. Unit and artifact values
must be nonempty strings. A callback can omit optional blocks. Typed defaults
of `None` denote omission. An explicitly supplied dictionary block must be an
object, even when empty. Use `provenance` for additional metadata.
The executor's `units` and `provenance.observable_units` must agree when both
are present. The same applies to declared artifacts. The measured observable
must use the oracle unit whenever a unit map is provided.

Malformed input contracts raise a validation error before the callback.
A malformed callback result produces `INVALID_EVIDENCE`, even when the case
expects an execution failure. The runner checks status declarations in both
representations, including extended typed records. It rejects unknown top-level
evidence and executor fields. Execution times and memory figures must be
finite, nonnegative and representable. Stored evidence must pass the same
structural checks before replay. Missing required provenance or a wrong
observable unit blocks replay before a callback. Repeated execution does not
make invalid evidence valid.

Once a caller has converted duplicate entries into an ordinary dictionary,
overwritten entries are unrecoverable. Use the strict JSON reader at the
original boundary. Legacy schema-1 expected failures still match textual
messages. Reserve structured schema-2 expectations for identifying a stage,
error type and reason in new campaigns.

## Named checks

For `assess_result(..., required_checks=..., optional_checks=...)`, supply
one row per measured identifier. Use `id`, `name` or both with the same exact
identifier. Case and whitespace matter. The required and optional lists must
be disjoint and duplicate-free. An unknown, repeated or conflicting identifier
fails the plan even if its reported state is `PASS`. A missing required check
stays inconclusive in the plan. Consult the plan and the enclosing public
assessment separately. A compact success count cannot replace named checks.
An unplanned historical summary still describes only the supplied rows.

## A value printed as 2 may be on either side of 2

A displayed least-squares slope is rounded. The engine first checks resolution
and finite inputs. For resolved samples it compares the signed centered
logarithmic expression with its rounding enclosure. When that enclosure
straddles zero, equality at the inclusive bound can also be proved exactly.

Write the bound as p/q. For reflected pairs i and j, suppose every product
hᵢ hⱼ is constant. The centered log sizes are then opposites. If each pair
also satisfies (eᵢ/eⱼ)ᑫ = (hᵢ/hⱼ)ᵖ, its residuals q ln(e) − p ln(h)
are equal. Their weighted sum cancels. An unpaired central value has zero
weight, but must still be resolved. The comparisons use exact ratios of the
recorded numbers. The previous exact common-power test also applies to
uneven samples. The certificate is limited to exponents at most 32.

For h = [16, 8, 4, 2, 1] and e = [512, 128, 64, 8, 2], the fitted slope is
exactly 2 and meets an inclusive minimum of 2. Increasing the last error by
one binary64 step lowers the slope below the bound. A missing or unresolved
sample, or a numerical enclosure that cannot prove the sign or equality,
keeps the order inconclusive. The enclosure covers arithmetic rounding of
the comparison. It is not a statistical confidence interval. A slope from a
finite sample does not establish an asymptotic rate or certify the quadrature
used to measure the error.
