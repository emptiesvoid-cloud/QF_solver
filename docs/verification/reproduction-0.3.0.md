---
doc_id: DOC-VV-030-REPRODUCTION
revision: 1.0
status: controlled_candidate
applicable_version: 0.3.0
reviewer: ""
approver: ""
---

# What you can reproduce in 0.3.0

Start by identifying the question. Checking that a model matches a registered
input takes a file and a compatible installation. Reproducing a comparison
can also require another solver, original output, a mesh generator, a
specific environment and permission to use the data. A result table alone
cannot supply those dependencies.

## Evidence available to a reader

| Access level | What can be checked | What remains outside the check |
| --- | --- | --- |
| Self-contained public procedure | With the matching wheel and its declared dependencies, inspect the supplied TET4 model and look up the frozen J7 input as shown below. | No reference solver, private data or finite element solve is needed for either check. Matching an input does not recalculate a response. |
| External dependencies required | Build an independent comparison from an original model, the published method and an identified implementation such as Code_Aster or CalculiX. Record the solver version and all modelling choices. | A different mesh, element, quadrature or output convention creates a separate study. A third-party manual or model may have its own access terms. |
| Documented historical result | Review the quantities, reference and limits reported for the original calculation. Some figures and review PDFs are unavailable for redistribution. | The text preserves the conclusion. It cannot recover the plotted samples, convergence path or original figure. |
| Private evidence | Some solver output, checkpoint packages, execution logs and historical archives are withheld. An offline reader can check separately supplied, authenticated data. | The release provides no public replay of those archives. A file name or digest in an old report does not grant access or redistribution rights. |
| Incomplete validation | Check the recorded failure, missing comparison, untested state or limited observation. | A preserved warning, failed test or unrun comparison cannot be converted into a pass by repackaging the evidence. |

The levels apply to individual checks. The same study may have a public
input, a privately retained run and an unresolved comparison.

## Two checks using the installed package

Use a fresh virtual environment and the matching 0.3.0 wheel. Follow the
[installation guide](../getting-started/installation.md). This example reads
only the installed inputs. It does not assemble or solve a system.

```python
from hashlib import sha256
from pathlib import Path
import sys

from qf_solver import check_mesh, load_model, preflight_model, qualification_scope

examples = Path(sys.prefix) / "examples"
tet = load_model(examples / "tet4_static.json")
print(check_mesh(tet).status, preflight_model(tet).status)

tip = examples / "j7_hex8_l1_16" / "model.json"
expected = "827bd5cdad860fd9d52097f170b871be7a95a7c4d0e5d7f420769b8efb8a150a"
if sha256(tip.read_bytes()).hexdigest() != expected:
    raise ValueError("The installed J7 input does not match the recorded bytes")
record = qualification_scope(tip)
print(record["verdict"], record["observable_qualification"]["scope_id"])
```

The J7 model returns `NOT_QUALIFIED_BY_SCOPE`. The separate observation
identifier is `J7-HEX8-L1-030-D-16x2x2`. It covers the archived signed mean
tip displacement over nine equally weighted nodes. Changing even the input
serialization can break the match. The [first checks](../getting-started/0.3.0.md)
also show how to inspect a research shell without requesting a solve.

## How to read the historical comparisons

| Study | Publicly documented scope | Limit on replay and interpretation |
| --- | --- | --- |
| J7 and HEX20 R4 | The register distinguishes the paired HEX8-L1 tip observation from the two-word HEX20 force and moment observations. | The input query cannot reconstruct native accumulators. The single-word moment failure remains. Regular-L2 is a separate HEX20 study. |
| MITC3 and MITC4 | Plate thickness, coordinate frame, membrane and bending terms, mode or frequency, mass and damping are specific to each case. The 40×40 Scordelis–Lo roof record covers two signed global UZ values. | The 40→60 refinement failed. The MITC3 frequency-response archive cannot be recreated from an ordinary shell example. Historical shear and pre-twisted beam limitations remain. |
| J23 and L03 | The TET10 Newmark comparison used 768 elements, 800 steps of 0.0001 s and eight comparisons against Code_Aster. | Original replay data are separate. Retain the terminal residual warning and the Abaqus `NOT_RUN` status. A new transient example cannot establish this comparison. |
| C24, F36 and J34C | Understand state continuity, predictors and accepted prefixes. The F36 prefix reader stops at state 62. J34C checks named saved cases. | The historical step-78 failure and incomplete archives remain. A saved state cannot replace the original continuation controller. |
| C48 and L04 | Compare stresses at the same prescribed displacement and location before comparing different trajectories. L04-B-bis corrects the TET10 Gauss locations. | The cross-trajectory stress discrepancy remains. Correcting coordinates does not validate every field or integration rule. |
| Research shells | QF-HCT3 is `EXPERIMENTAL`. QF-MITC4D-N and QF-MITC4D-D are `RESEARCH`. All three are inspection only and refuse public solves before assembly. | Qualification remains `NONE`. HCT3 AC80 and DAM80 retain the recorded failures and the `1e-8` threshold. Validated MITC4D recovery and export remain closed. |

## Public extracts of historical evidence

The [provenance notice](../evidence/g03_public_projection/NOTICE.md) and
[catalogue](../evidence/g03_public_projection/CATALOGUE.csv) identify each
public derivative and its source. The notice is in French.

These JSON files are public summaries. Only the information present in each
extract can be checked. The original files have separate identities and
may have restricted content. A digest that identifies an original file
cannot authenticate a different public extract. No extract is an input
for an exact replay or a new qualification.

| Extract | What the record can show |
| --- | --- |
| [WP07-D R2.5 contact analysis](../evidence/g03_public_projection/0379c3c5e64ed25267fd.json) | Analysis and case bindings. Preserve the PENALTY warning. |
| [WP08 R1.10 area-supported contact](../evidence/g03_public_projection/84567162bb366b1068f4.json) | Diagnostic case status and mesh sensitivity. |
| [WP08 closure decision](../evidence/g03_public_projection/bdcb2d96a9c0874f6b63.json) | Scope and status of the recorded components. |
| [WP12 expanded comparison R3.4](../evidence/g03_public_projection/7f336d9727c2bc4d5364.json) | Interrupted audit. The interruption remains part of the record. |
| [TET10 geometry sample](../evidence/g03_public_projection/7155eb4eafcbaacb868b.json) | Sample provenance and recorded checks. A full CAD replay needs separately obtained source geometry. |
| [J7 research input readiness](../evidence/g03_public_projection/7d31a06affa48b00411e.json) | Prototype input preparation. This is separate from the native observation. |
| [J7 native input readiness](../evidence/g03_public_projection/14568265ebc626bba4ad.json) | Frozen input identity and preparation status. |
| [J7 double receipt](../evidence/g03_public_projection/5442b2247808c82da930.json) | Historical file identity checks. The archived byte streams cannot be recovered from this summary. |
| [J7 native preflight](../evidence/g03_public_projection/0805293ab0b5a9aeb3df.json) | Preflight status for the recorded input. It grants no additional qualification. |

### External references and missing replay inputs

The [13H reference notice](../evidence/g03_public_projection/EXTERNAL_REFERENCE_13H.md)
identifies the benchmark and the external documentation. The partial public QF projection records historical response values. Verifying
the reported differences requires authorized reference data. The original
transcription and displacement plot are withheld. An independently sourced
comparison needs its own provenance and cannot inherit the historical status.

The [QF-only 13H projection](../evidence/g03_public_projection/nafems13h_qf_only.json)
contains selected QF results and is not an external validation.

The [archive inventory](../evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)
describes the limits on replay packages. Both notices are in French.

## Designing an independent comparison

1. Start with a redistributable example or write an original input. Record the units, geometry, material, loads, constraints, integration rule and mesh. Record the input bytes and package hash.
2. Define the observable before comparing values. For a shell, specify local axes, surface, ply and through-thickness position. For dynamics, match the mass, damping, sampling, phase convention and initial conditions.
3. For an original verification problem, use an analytical reference where applicable or a separately installed reference code. For instance, an axial bar with uniform traction and a compatible uniaxial state permits the small-strain check `u = FL/(EA)`. Document end effects and boundary conditions. This exercise cannot replace a distorted bending or shell benchmark.
4. Save the raw and reduced quantities, tolerances, balance checks and every failure or warning. Keep a new study separate from the archived result. Do not copy restricted inputs or plots into a public report.

See the [capability matrix](../capabilities/0.3.0.md), [exact scope and
method tables](0.3.0.md) and [verification terminology](evidence-and-maturity.md).
The historical distribution decision remains `G03=FAIL` and
`WP14=HOLD_NOT_PROMOTED` remains in force.
