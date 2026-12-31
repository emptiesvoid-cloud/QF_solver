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
the geometry. No equivalence under unit changes or general geometry
transformations is inferred. A source digest supplied without a
retained source is a claim about that source. It does not authenticate the
producer.

These checks establish consistency within the supplied evidence. They cannot
detect an invented history with mutually consistent identifiers and sizes,
recompute the mesh metric from an arbitrary model or establish chain of
custody. For a certification decision, verify original results, jobs, mesh
metrics, units and reduction methods independently.

### Geometry carried by a benchmark model

Both bundled importers retain the model that supplied the mesh. The
cantilever route uses `source_model`. Torsion also supplies a separate
`source_mesh`. Compare the raw `model_sha256` with the digest in the
manifest. `model_support_sha256` identifies the mesh inside the model. A
level can have two descriptions of its mesh. A support present in either
role at another level cannot establish a second spatial resolution. A
missing declared model leaves the observation unresolved. A mismatched
digest invalidates the input.

For QF TET4 models, the identity uses the node coordinates and the
connectivity of the tetrahedra. It ignores element names, material labels,
cell order and local vertex order. Sorting by XYZ handles a consistent
renumbering of distinct nodes. Coincident nodes remain separate, with ties
in input order. This comparison uses no geometric tolerance. It checks
reuse, not element quality or orientation. Other cell formats keep the
ordered JSON representation described above.

For example, consider three tip displacement errors of 1/4, 1/16 and 1/64.
Pairing them with declared axial steps of 4, 2 and 1 m gives a slope of
two. If all three retained models contain the same 4 m discretization,
there is only one resolution. The slope is unavailable even when the
displacements and all three result files differ. Repeating a status-only
JSON is admissible when the retained supports and measured fields are
genuinely distinct.

The importer reads the size convention from the benchmark summary.
Distinct support digests alone do not prove the reported size, common
physical domain, consistent units or authenticity of the computation.
Check those against the study protocol and primary files. The software
fixtures use the longitudinal step of a fixed triangular bar. They are
synthetic observations for the two import routes, with no mechanical
accuracy claim for the bar or the reference solutions.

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
original boundary. Legacy schema-1 archives remain readable. A new execution with a text-only
expectation retains the exception message as INVALID_EVIDENCE, even for an
exact match. A replay of an old favourable record cannot attest to a physical
rejection. Use a schema-2 contract identifying stage, exception type, reason
and the expected code. Recheck that the intended guard actually ran.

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

## TET4 benchmark evidence binding

The cantilever and torsion importers now retain the primary JSON and benchmark summary alongside the model, manifest and undeformed-grid displacement VTU. A new run label is insufficient evidence of independent refinement. Re-import older records from their original sources if the primary or summary is missing. Keep previous reviews intact.

The evidence check uses SI, zero-based model indices, a single ASCII UnstructuredGrid piece, Float64 coordinates and Displacement, and linear tetrahedra (VTK 10). It matches unique points, handles joint permutations of points, field and connectivity, and preserves local tetrahedral orientation. Explicit indices must agree. Coordinates and translations must be identical or use the native 12-significant-digit writer representation. Collisions at that precision are unresolved. Supported sidecars are ASCII Gmsh 2.2 and native ASCII 4.1 with non-parametric nodes, linear tetrahedra and lower-dimensional point, line or triangle blocks. The physical source folder can be renamed. The manifest binds that directory to the actual filename, while the normalized record uses the logical benchmark identifier. Status-only primaries require the actual field. When nodal rows are supplied every translation must agree. The reported end value is independently extracted as the end-plane mean UZ or the sum of y·uz − z·uy divided by the sum of y² + z².

For layered witnesses the observed axial step comes from the station spacing. The roundoff comparison of spacing uses 32 binary64 epsilons relative, with zero absolute allowance. This is a geometric consistency check. It changes no order, displacement or stress criterion. A nominal mesh-generator target on an unstructured grid cannot in general be recovered from station spacing. Until its provenance is separately demonstrated, that route remains inconclusive. The check cannot authenticate a coordinated rewrite of all source artifacts. It does not validate stress recovery, screenshots, mechanical admissibility or solver correctness.

Contradictory digests and malformed inputs can stop import. Missing or incoherent support makes OBSERVATIONS inconclusive and prevents attribution of an order. Independent failed checks still take precedence. No status is an official qualification.

### Serialization and acquisition limits

MSH 4.1 coordinates also admit the exact 16-significant-digit encoding
of the source coordinate. VTU still uses its own 12-digit encoding.
Neither comparison searches a neighborhood. Empty native entity blocks
are allowed with consistent totals, tag ranges and bijective incidence.

For translated grids, direct comparison of increments can lose digits.
The alternative witness requires *every* station to be reproduced by
origin + index × declared step in binary64, and the maximum station ulp
to be smaller than the step times the square root of machine epsilon.
This resolution guard applies only to the alternative witness. For
status-only torsion records, a pure end rotation can also be checked
by reproducing every stored transverse end displacement from the
reported angle with the writer's precision. This is a consistency
check, not a reconstruction of digits lost in the export or an
inference of nominal h from an unstructured grid.
