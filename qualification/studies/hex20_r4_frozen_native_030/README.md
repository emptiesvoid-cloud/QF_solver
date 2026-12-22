# Frozen HEX20 R4 · Owner-approved bounded observations

The Owner approved `QUALIFIED_BOUNDED` for the archived native R4 observations. The CLI and API report this decision in `observable_qualification`, with `decision_state=QUALIFIED_BOUNDED`. The query requires both the exact [JSON bytes](model.json) and the loaded model fingerprint. Reserialization and changes to geometry, material, load, supports or solver settings fall outside this observation record. The ordinary solve route remains `SUPPORTED_ROUTE` with no R4 model-level qualification. The existing HEX20 regular-L2 traceability scope is separate. Its admission query continues to report the ordinary supported route with no model-level scope, as on the reference wheel.

The archive covers one affine, unit-cube HEX20 in linear static isotropic elasticity with five QUAD8 face tractions and 24 constrained displacement degrees of freedom. Its experimental wheel entry is `solveur.experimental.r4_two_word.R4TwoWordSolver`. That entry generates the element matrix at the original 27 Gauss points, retains the ordinary sparse assembly, and reuses a single SciPy SuperLU factorization for one residual correction. Ordinary `solve` and `solve_model` keep their existing dispatch. The scope query reports archived evidence and makes no assessment of a new solve.

The moment at the global origin is qualified for the two-word representation `solver.r4_two_word.U_m` and `R_N`. Compute it from both words, with reaction defined by (Ku-F) at the supports. The outer displacement and reaction values carry the high words. Those single-word outputs do not satisfy the archived moment criterion.

| Archived calculation | Moment ratio at the 1e−12 limit |
|---|---:|
| Exported two-word displacement and reactions | 9.3862763205e−24 |
| Two-word displacement with exact reconstructed reactions | 9.3695791621e−24 |
| High displacement word with reconstructed reactions | 4.2636432715e−10 |
| High reaction words alone | 2.3283064365e−10 |
| Legacy binary64 restitution from the high displacement word | 2.1599670075e−9 |

The element matrix has 3,600 binary64 coefficients and is bitwise identical to the comparison block. The archive verifies the 60×60 global CSR with 3,408 nonzeros, its 36×36 free block with 1,200 nonzeros, the 13 original criteria and exact closure of (M=A-B). The approval covers this archive with the wheel-generated block and the two-word equilibrium at the origin.

## Provenance and replay

The sealed native evidence and its full receipts are not redistributed here. The historical replay depends on that archive and cannot be reproduced from the public model alone. The [decision record](../../../src/solveur/compatibility/hex20_r4_030_owner_promotion.json) identifies the archived contract, input, wheel and capture. The archived moment ratios are shown above. R2 and the unrefined full-matrix experiment retain their moment FAILs. R1 and the first generated attempt retain their infrastructure incidents.

The approval covers the archived Windows NumPy and SciPy configuration and the stated two-word observable. Changes to the numerical members, runtime, route or representation require evidence for any expanded scope. The [SciPy sparse LU documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.splu.html) describes the factorization interface used in the historical implementation.


La [notice sur les archives de rejeu](../../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.
