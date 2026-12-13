# Frozen HEX20 R4 · proposed bounded decision

The local candidate reports `QUALIFIED_BOUNDED` with `decision_state=PROPOSED_FOR_OWNER` in `observable_qualification` for the archived native R4 observations. The candidate is for review before publication. The query requires both the exact [JSON bytes](model.json) and the loaded model fingerprint. Reserialization and changes to geometry, material, load, supports or solver settings fall outside this observation record. The ordinary solve route remains `SUPPORTED_ROUTE` with no R4 model-level qualification. The existing HEX20 regular-L2 traceability scope is separate. Its admission query continues to report the ordinary supported route with no model-level scope, as on the reference wheel.

The archive covers one affine, unit-cube HEX20 in linear static isotropic elasticity with five QUAD8 face tractions and 24 constrained displacement degrees of freedom. Its experimental wheel entry is `solveur.experimental.r4_two_word.R4TwoWordSolver`. That entry generates the element matrix at the original 27 Gauss points, retains the ordinary sparse assembly, and reuses a single SciPy SuperLU factorization for one residual correction. Ordinary `solve` and `solve_model` keep their existing dispatch. The scope query reports archived evidence and makes no assessment of a new solve.

The moment at the global origin is qualified for the two-word representation `solver.r4_two_word.U_m` and `R_N`. Compute it from both words, with reaction defined by (Ku-F) at the supports. The outer displacement and reaction values carry the high words. Those single-word outputs do not satisfy the archived moment criterion.

| Archived calculation | Moment ratio at the 1e−12 limit |
|---|---:|
| Exported two-word displacement and reactions | 9.3862763205e−24 |
| Two-word displacement with exact reconstructed reactions | 9.3695791621e−24 |
| High displacement word with reconstructed reactions | 4.2636432715e−10 |
| High reaction words alone | 2.3283064365e−10 |
| Legacy binary64 restitution from the high displacement word | 2.1599670075e−9 |

The element matrix has 3,600 binary64 coefficients and is bitwise identical to the comparison block. The archive verifies the 60×60 global CSR with 3,408 nonzeros, its 36×36 free block with 1,200 nonzeros, the 13 original criteria and exact closure of (M=A-B). This yields an archival qualification proposal for the exact case. The registry decision and merge belong to the Owner.

## Provenance and replay

[native-evidence.zip](native-evidence.zip) contains the original sealed 18-file payload, the final receipt, the ledger at 1/1, the manifest, preflight, double receipts and the independent post-processing reports. Paths within the historical JSON are provenance strings. The replay uses the ZIP members directly and needs no access to the original Windows evidence directory. The scope query reports a repository-relative evidence path. A wheel-only installation does not include that study. The proposed [decision record](../../../src/solveur/compatibility/hex20_r4_030_owner_candidate.json) pins its SHA-256, the contract, input, wheel and capture. It also pins the five earlier ledgers in the archive. R2 and the unrefined full-matrix experiment retain their moment FAILs. R1 and the first generated attempt retain their infrastructure incidents. The first generated attempt stopped during rank validation before loaded assembly.

Run from the checkout with Python and NumPy installed.

```text
python -I -B qualification/studies/hex20_r4_frozen_native_030/replay.py
qf-solver qualification-scope --input qualification/studies/hex20_r4_frozen_native_030/model.json
```

The replay is read-only and performs no native resolution. Terra's independent archived analysis covers the same signed moments, the generated element block and all 13 criteria. Evidence transfer for the candidate requires the numerical package members, including assembly, constraints, experimental kernel and result serialization, to match the executed wheel. The acceptance applies to the archived Windows SciPy and NumPy configuration. Any material change in those members, runtime, route, or representation requires equivalent evidence before widening the decision.
