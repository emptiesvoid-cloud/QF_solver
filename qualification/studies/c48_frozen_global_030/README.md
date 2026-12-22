> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../../docs/evidence/g03_public_projection/NOTICE.md).

# Frozen C48×4×4 global observations in 0.3.0

**Owner decision pending.** The registry proposes `QUALIFIED_BOUNDED` for the
91 global checks in the sealed QF and Code_Aster comparison. The proposal is
bound to the archived input and QF wheel identified in the [registry](registry.json).
It applies to the recorded outputs of that wheel. The 0.3.0 source at PR base
`7fc6632` lacks the C48 candidate route and differs from the wheel's source
`555891fd`. The CLI and API retain their existing model and observation
verdicts. This evidence entry makes no runtime eligibility claim.

## Covered observations

The two trajectories start from rest and complete the same 471 fixed increments,
ending at p = 1.5. QF uses the Basix14 tetrahedral rule. Code_Aster 18.1.0 uses
FPG5, with a Newton relative stopping criterion of 2e−10. The five-point and
fourteen-point native quadrature sites have no per-cell matches. The record
uses six physical load levels.

| Step | p | Applied traction factor |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 12 | 0.003125 | 0.0020833333333333333 |
| 437 | 0.37083333333333335 | 0.24722222222222223 |
| 453 | 0.7375 | 0.4916666666666667 |
| 463 | 1.125 | 0.75 |
| 471 | 1.5 | 1 |

All acceptance inequalities are inclusive and use absolute tolerance plus
relative factor times the absolute reference. Fifteen checks apply at each
of the six levels. The QF terminal force export check adds the 91st. The
registry gives the metric, units and reference for every check.

| Check in the evidence | Units | Absolute limit | Relative factor | Reference |
| --- | --- | ---: | ---: | --- |
| `tip_uz_m` | m | 0.000002 | 0.0002 | Absolute QF mean tip UZ |
| `clamp_force_L2_N` | N | 0.0001 | 0.005 | L2 norm of QF support reactions |
| `cross_resultant_N` | N | 0.00002 | 1e-7 | L2 norm of applied force resultant |
| `cross_current_moment_Nm` | N m | 0.0003 | 0.0002 | L2 norm of QF current support moment |
| `energy_common_J` | J | 1e-7 | 0.0005 | Absolute QF Basix14 stored energy |
| `energy_native_rules_J` | J | 1e-7 | 0.0005 | Absolute QF Basix14 stored energy |
| `aster_force_export_L2_N` | N | 0.00002 | 1e-8 | L2 norm of reconstructed Aster FPG5 internal force |
| `left_terminal_force_export_L2_N` | N | 0.00002 | 1e-8 | L2 norm of reconstructed QF Basix14 internal force |
| `left_work_balance_J` | J | 2e-7 | 0.005 | Absolute QF internal energy under its native quadrature |
| `left_resultant_balance_N` | N | 0.00002 | 1e-7 | L2 norm of applied force resultant |
| `left_current_moment_balance_Nm` | N m | 0.00002 | 1e-7 | L2 norm of QF current support moment |
| `left_free_L2_N` | N | 1e-7 | 1e-8 | L2 norm of applied nodal loads on free DOFs |
| `aster_work_balance_J` | J | 2e-7 | 0.005 | Absolute Code_Aster internal energy under its native quadrature |
| `aster_resultant_balance_N` | N | 0.00002 | 1e-7 | L2 norm of applied force resultant |
| `aster_current_moment_balance_Nm` | N m | 0.00002 | 1e-7 | L2 norm of Code_Aster current support moment |
| `aster_free_L2_N` | N | 1e-7 | 1e-8 | L2 norm of applied nodal loads on free DOFs |

Support reactions are internal force minus applied force on the clamped DOFs.
Moments use current lever arms about the global origin. Tip UZ is the TRI6
area average. Work accumulates the trapezoidal increment of the nodal load
along the actual path. The reconstructed energies use the initial volume
and the quadrature recorded for each comparison. The all-increment native
residual sweep and exact direct-solver checks document run integrity. The
listed observation scope covers the 91 checks at the six specified levels.

At the terminal level, the absolute tip difference is 2.46359 µm against
84.2601 µm, the L2 reaction difference is 0.0769538 N against 16.0482 N and
the current moment difference is 0.000323459 N·m against 0.0449621 N·m.
The internal energy difference is 0.000420384 J under the native rules and
0.000616744 J under common Basix14, both under 0.0232834 J.

## Local stresses remain failed

Using each solver's own predicted displacement, the cross-trajectory Cauchy
comparison reconstructs both fields at the same Basix14 locations. With
Aster as reference and a component limit of 1e−4 Pa + 1e−10 |σAster|, the
counts are 0, 0, 570352, 578368, 579919 and **580271** out of 580608, in level
order. The terminal maximum is **935.612 Pa**. This **FAIL** is outside the
proposed scope. The zero-exceedance QF terminal export check at its own
displacement is separate evidence. The historical DOLFINx Cauchy comparison
still has 768 exceedances. C48-R1-fixed-H (full cross-trajectory reference retained privately; the six-state global scope and Cauchy FAIL remain unchanged; [limites de la projection](../../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md))
and the [imposed-displacement Aster cross-check](../../../research/c48_aster/CONTRE_EPREUVE.md)
retain their distinct identities.

## Evidence and replay

The checked-in extracts preserve both sealed ledgers, receipts and primary
inventories byte for byte, along with the confirmation summary and the
Sol–Terra comparison of all 91 checks. Both ledgers are `COMPLETE` at 1/1.
The registry also pins the full confirmation report, its index and Terra's
exhaustive independent audit.

```text
python -I -B qualification/studies/c48_frozen_global_030/verify.py
```

This command checks the checked-in evidence extracts and the proposed scope.
The full mechanical replay uses external sealed primaries on the Owner's host.
The QF archive is `[LOCAL_PATH_WITHHELD_001]`. See
`RESULTAT_CONFIRMATION.md` there for the two-anchor offline replay with
`analysis/replay.py` and the independent `analysis/replay_terra.py`.
The archived Aster trajectory is in `[LOCAL_PATH_WITHHELD_002]`.
The QF and Aster primary inventories give the expected SHA-256 for each
file under each trajectory's `run` directory. Access to those external files
is required for recomputing the original observations from primaries.
