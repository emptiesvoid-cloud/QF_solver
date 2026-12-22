# Public Volumetric Geometry Dataset

## Purpose and boundary

This is a reproducible geometry and meshing corpus for QF Solver 0.2.6a0.
It is not a structural validation campaign and it does not promote any FEM
formulation. A generated QF case is a neutral linear-static smoke case only.

The source is the official [FreeCAD-library repository](https://github.com/FreeCAD/FreeCAD-library),
whose parts are distributed under **Creative Commons Attribution 3.0
Unported** according to its repository README. The pinned source commit and
per-record attribution fields are in the [machine-readable manifest](public_volumetric_dataset_manifest.json).
Raw STEP files and generated meshes remain in the ignored local cache
`datasets/public_volumetric/`; they are not silently treated as tracked proof.

## Corpus snapshot

| Metric | Result |
| --- | ---: |
| STEP candidates in pinned tree | 2,894 |
| Selected records | 100 |
| Downloaded records | 100 |
| Volumes with a valid Gmsh TET4 mesh | 76 |
| Usable neutral QF cases | 56 |
| Records rejected or not meshed | 51 |
| TET4-ready records | 56 |
| TET10-ready records | 54 |
| HEX8-ready records | 0 |
| HEX20-ready records | 0 |

The 22 non-meshed selected records and 29 rejections remain visible in the
manifest with their reasons. Twenty additional valid meshes are retained as
`MESH_ONLY` because they contain disconnected components and are not suitable
for the single-domain neutral boundary convention. No HEX result is inferred
from a tetrahedral mesh and no recombination success is claimed where Gmsh did
not produce a coherent hexahedral mesh.

## QF execution

The generated TET4 cases were attempted independently with the standard QF
CLI and SciPy sparse direct route. The runner records command, return code,
duration, peak RSS when `psutil` is available, solver diagnostics and a digest
of each result before deleting the large runtime JSON.

| Metric | Result |
| --- | ---: |
| QF cases attempted | 56 |
| Numerical solve status PASS | 34 |
| PASS with `run_verdict=PASS` | 15 |
| PASS with `run_verdict=WARNING` | 19 |
| True QF FAIL | 21 |
| Timeout | 1 |
| Maximum completed-case DDL | 8,178 |
| Maximum observed RSS | about 1.79 GiB |

Warnings are not promoted to qualification: they principally report mesh
quality below the bounded TET4 audit threshold. The true failures are retained
as diagnostic evidence. They are low-quality connected meshes plus one
120-second timeout. Earlier triage also identified disconnected assemblies
and repeated connectivity; the generator now keeps those as `MESH_ONLY` or
`REJECTED` instead of sending ambiguous cases to QF. The campaign therefore
demonstrates pipeline diversity and fail-closed behavior, not universal solve
success.

### Paired TET10 sample

A separate bounded sample executed 24 of the connected TET10-ready records on
the same neutral cases. The TET10 connectivity was created by deterministic
straight-sided mid-edge elevation of each accepted TET4 mesh; the curved
high-order Gmsh output is not treated as a QF node-ordering contract. The
sample produced 17 PASS, 7 audit FAIL and 0 timeout results. Every TET10 FAIL
also had a TET4 audit FAIL, so no TET10-specific numerical defect was
demonstrated. The largest sampled elevated mesh had 16,476 nodes; among the
17 passing pairs, the median TET10/TET4 duration ratio was about 4.68 and the
median RSS ratio was about 2.04. These figures characterize this exploratory
sample only and do not qualify TET10 or establish formulation equivalence.

The detailed paired report is
[`public_volumetric_tet10_results.md`](public_volumetric_tet10_results.md),
which describes the sampled cases. The original machine-readable record is separate. The archived sample contains 17 PASS and 7 audit FAIL results. The [source library](https://github.com/FreeCAD/FreeCAD-library) provides geometry, subject to its attribution terms. Individual provenance is recorded in the manifest.

## Reproduction

The counts above describe the archived 0.2.6 campaign. Raw STEP files and generated meshes were held in a local cache. They are not redistributed as part of this document. The historical commands depended on those inputs and the optional Gmsh environment. Recreating the complete campaign requires separately available, appropriately licensed inputs. The public reports allow inspection of the recorded outcomes.

## Provenance and limitations

- The source tree commit, source blob SHA, pinned URLs, original SHA-256 and
  transformations are stored per record.
- The current source selection is filtered by explicit excluded-domain terms;
  license and domain review remain bounded by the source metadata and path
  audit.
- FreeCAD-library attribution is required by CC BY 3.0; the generic author
  field points to the pinned source history rather than inventing a contributor
  name.
- The generated structural setup fixes the minimum-x nodes, constrains two
  transverse DOFs at one maximum-x node and distributes 1,000 N across the
  maximum-x nodes. This is a reproducible smoke convention, not a physical
  load case for the represented object.
- TET10 availability is recorded as a mesh capability; the main 56-case QF
  campaign uses TET4, while the separate 24-case paired sample uses
  deterministic straight-sided TET4-to-TET10 elevation. HEX8/HEX20 comparison
  is not available in this corpus snapshot.
- The corpus does not qualify stresses, convergence, element formulations or
  material behavior, and it is not a replacement for element-level V&V.


The [public extract of the TET10 geometry sample](../../docs/evidence/g03_public_projection/7155eb4eafcbaacb868b.json) records the available details. It is a derived summary with a separate digest. The original file and its execution context cannot be reconstructed from this extract.


### Supporting records

These sources document the original study. Reading them does not require the withheld replay package. The recorded hashes retain the identities of the historical files.

- [`public_volumetric_triage.md`](public_volumetric_triage.md)
