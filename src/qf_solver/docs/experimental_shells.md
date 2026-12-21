# Experimental shell inputs in the 0.3.0 candidate

At the 2026-12-21 candidate freeze, this document describes an unpublished technical candidate. The historical
`MITC3` and `MITC4` routes keep their own inputs, defaults, and qualification
boundaries. They are never substituted for the experimental identities.

The candidate reads, saves and inspects three explicit selections using the
separate `qf.experimental.shell/1` envelope. QF-HCT3 is `EXPERIMENTAL`;
QF-MITC4D-N and QF-MITC4D-D are `RESEARCH`. Public input inspection remains
available for all three; public resolution is closed before assembly. Existing
HCT3 archive recovery retains its original checks. Public HCT3 resolution stops with
`HCT_PUBLIC_EXCLUDED` after technical input checks; malformed or unsupported
inputs may instead report their more specific input or domain error. MITC4D
execution stops before assembly with `MITC4D_PUBLIC_EXCLUDED`, even for all 26
previously reviewed registry entries; N03-N and N03-D retain
`THIN_ROUTE_NOT_ADMITTED`. No identity is substituted for a historical element.
Inspection never qualifies a calculation; the qualification field is `NONE`.
`ShellInspection.maturity` reports the Owner-assigned status above. Its legacy
`experimental=True` flag describes this separate interface, not the maturity
of each formulation.

| Input `formulation` | `stabilization` | Resolved identity |
| --- | --- | --- |
| `QF-HCT3` | Key must be absent | `QF-HCT3` |
| `QF-MITC4D` | `N` | `QF-MITC4D-N` |
| `QF-MITC4D` | `D` | `QF-MITC4D-D` |

The suffixed MITC4D identities are output identities, not input aliases.
There is no default variant or automatic conversion from a historical model.
The three `examples/experimental_shell_*_inspect.json` files are deliberately
unloaded and are examples of input handling, not executable analysis cases.
The separate `examples/experimental_shell_hct3_b1.json` is the documented
10×8 plate input copied from the I4 B1 fixture, SHA-256
`e3e5cc55ccf17a16055e4d290e5674c01a1d5916389569a83b46dc05bd5c4ec6`.

For a documented HCT3 sinusoidal-pressure input, the optional input
`analysis.parameters.hct3_free_order` may be set to
`"geometric_reverse_v1"`. It selects the geometric free-DOF dissection with
reversed subtrees and reversed leaves; it does not accept an arbitrary list of
indices. The value is retained in the saved document and semantic digest, and
the resulting permutation is sealed with the native constraints. Omission
keeps the existing default and its previous semantic identity. Other values,
MITC4D requests, and HCT3 patch laws are refused. This changes the ordering of
the reduced operator and load presented to the numerical engine, not the
physical geometry, contributions, boundary conditions, or recovery addresses.
It is retained for input inspection and private research, not public resolution or evidence of mechanical validation.

```python
from pathlib import Path
import sys
from qf_solver import load_experimental_model, inspect_experimental_model, save_experimental_model

examples = Path(sys.prefix) / "examples"
model = load_experimental_model(examples / "experimental_shell_hct3_inspect.json")
inspection = inspect_experimental_model(model)
print(inspection.resolved_id.value, inspection.status.value)
save_experimental_model(model, "hct3-copy.json")  # writes a new file
```

For the two MITC4D examples, inspection reports `MITC4D_PUBLIC_EXCLUDED`.
Neither an explicit choice of variant nor a registry changes that status.
A thin transverse input may report the more specific `THIN_ROUTE_NOT_ADMITTED`.
These refusals occur before assembly. Historical MITC3 and MITC4 inputs keep
their own defaults.

## HCT3 public boundary and historical evidence

A structurally admitted HCT3 request reports `HCT_PUBLIC_EXCLUDED`,
`available=False`, `domain_verified=False` and `qualification="NONE"`.
The public `solve_experimental_model` call refuses before assembly even with
explicit consent. It never substitutes MITC3 or MITC4. The private research
integrator and the original numerical guards remain in the implementation;
they are not a public execution route or an authorization to run research.

M2-J showed numerical failures on the documented 80×64, 2 mm AC and DAM plates
in both recorded orders. This is a demonstrated defect on those states, not
merely missing validation. Other inputs have incomplete validation; no general
safe bound on mesh size, thickness or conditioning follows from these results.
The mechanical threshold remains 1e-8. Historical AC80 and DAM80 warnings,
the AC80 0.04332% margin and the recorded P3 failures remain unchanged.

The earlier candidate has four scoped P0-2 cubic-patch lines, three P0-1
quadratic-patch lines with one Linux direct-wheel harness stop before the engine, and
three favorable P2-05 lines plus a favorable fixed-state reread after a
Windows direct-wheel harness failure. P2-05 covers one 40×32, 2 mm pressure
model and the original order only. These observations are tied to the earlier
candidate and their original installations; they do not authorize resolution
or qualify the new wheel. B1 has two historical fixed-state replays, not a
new solve on each distribution. Authenticated saved results retain their
original provenance and decision; reading one does not validate a new run.

Loading from a file retains its exact immutable UTF-8 bytes and SHA-256 in the
model. Each public boundary checks that those bytes still decode to the same
semantic request. Private native transactions bind those bytes to their evidence store.
An in-memory model has no file bytes or file SHA. Saving writes canonical bytes
to a new path; loading that file creates a new raw SHA, while the semantic SHA
remains the same. Original bytes are never reconstructed from a digest. Holding
them costs memory proportional to the input size.

The legacy CLI and API do not accept this envelope. The archived director
attestations do not enable execution. N03 is rejected
before assembly for both variants. An installed wheel can expose this guide via
`importlib.resources.files("qf_solver").joinpath("docs").joinpath("experimental_shells.md")`.

The bundled Q12 resource retains the original SHA-256
`0b43be510d37c39b261c87ef1fe021573f8a45b084cf8dcfd2ad5b6ca50a339c`.
The HCT3 AC80 warning and failed alternative stiffness representation remain;
REC-T and QUATER limits apply. MITC4D Scordelis–Lo 20×20 remains a failure,
40×40 is limited to the recorded signed displacements, curved local shear is
inconclusive, and B2a recovery masks and provenance remain required. These
statements do not qualify any new formulation or wheel.

## HCT3 operator and energy checks

The numerical decision requires the original guards and a replay of both
physical blocks for each parent. The replay compares signed stiffness,
canonical coefficients, scatter, raw sums and the symmetric matrix. The
reported element energy uses those verified blocks and the lifted displacement.
Summation and storage rounding can separate the sum from a single global
matrix product. Failure to reproduce an operator prevents validated recovery.
Archive compatibility covers the current line rule and the recorded pairs
of historical quadrature weights. A missing or unrecognized rule is refused.

## Historical MITC4D campaign registry

The Owner named independent reviewer D for the prospective M2-J campaign.
Two exact registry byte sequences are pinned in `campaign_authority.APPROVED_REGISTRIES`:
the separate P01-N pilot and the collective registry covering 25 other reviewed
inputs. They must be obtained through the controlled delivery channel and passed
explicitly; they are not embedded in the package. Each entry covers only its
exact model, variant, source record and revisions. New or modified meshes and
variants require independent review, a separate Owner approval of the exact
registry bytes and a newly reviewed candidate. There is no general public
attestation service. The pins are local trust configuration, not cryptographic
signatures or protection from modification of the Python process. Registry
content is public technical evidence; never include private keys.

The JSON envelope has exactly `schema` (`qf.m2j.director-registry/1`),
`campaign` (`M2-J`), `issuer` (`M2-I1-BIS-D`), `owner_approval` (the
identifiable approval receipt), and `entries`. Each entry has `id`, `variant`
(`N` or `D`), `semantic_sha256`, the four revisions (`kernel_revision`,
`storage_revision`, `recovery_revision`, `domain_revision`), `binding`
(`source`, `source_record_sha256`, `mesh_sha256`, `atlas_sha256`),
`source_record_b64` (base64 of independently supplied source-record bytes),
`local_nodes`, `origin`, `authority_sha256`, nonempty `checks`, nonempty
`provenance`, and nonempty `producer_evidence` entries each containing exactly
`description` and `sha256` for the independently reviewed source pieces. D must independently establish the model, physical source, atlas,
mesh, local chart, scope and checks. The native source record must use the
existing I4 canonical chart contract. `authority_sha256` pins the native
canonical object containing `scope`, `binding`, `local` and `origin`; a hash
computed solely from an unreviewed submitted request is not a visa.

The arguments `campaign_registry` and `attestation_id` cannot open any
mechanical route in this candidate. For MITC4D, an old favorable result cannot authorize public recovery,
averaging, element energies or linked exports. Archived
adverse states can be examined diagnostically. The enriched balance remains
diagnostic only. A new review and a separate Owner decision would be required
for a future release.

Direct HCT3 fixed-state archive recovery requires the independently trusted result
SHA-256 as `result_sha256=`. The stored verdict and all required checks must
pass; result, solution, reduction, assembly, lifted bytes and the sealed
producer inventory are rechecked. For MITC4D, both the authority and director
source must occur in that inventory and match the pinned campaign registry.
`NativeRun.recover` supplies its already verified result seal automatically.
A caller-supplied digest is not evidence that the caller obtained it through an
independent trusted channel. Diagnostic adverse runs are not accepted results.
Direct archive recovery rechecks every producer-inventory payload and rejects
duplicate roles. For HCT3 integration points, it reconstructs the verified
native run and compares each supplied site and weight with the archived Q8
sites; this costs additional time and transient memory. No solve is repeated.
The archive verifier also follows the result's guard and factorization operand
references, including referenced sparse-matrix component records, and checks
their content hashes. These checks do not replace independent numerical review.
