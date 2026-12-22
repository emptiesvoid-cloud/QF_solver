# MITC4 static sinusoidal plate — bounded verification, lot 07

**Decision, 2026-12-09: accept the frozen 20 mm plate benchmark as bounded
verification evidence. This extends the documented verified scope; it does
not change the element formulation or promote the general MITC4 route.**

The three archived 20 mm plate states pass the prescribed algebraic checks.
At 40×32, all five prospective accuracy objectives pass. The 2 mm fine plate
and the Scordelis–Lo roof retain the failures below. A completed native solve,
an accurate observable and an accepted benchmark are distinct statements.

The decision is recorded in [bounded-evidence.json](bounded-evidence.json).
The native public verdict remains `WARNING / EXPERIMENTAL_ROUTE`; this
publication does not rewrite it or change runtime preflight recognition.

## Accepted scope

| Item | Frozen definition |
|---|---|
| Product | QF Solver 0.3.0; source `351c33af08610772c60c47d35d8ad8ad9dde134d` |
| Analysis | Linear static, direct SciPy route, MITC4 |
| Geometry | Planar XY rectangle, 1×0.8 m, normal +Z |
| Material | Isotropic E=70 GPa, ν=0.3, thickness 0.02 m, shear factor 5/6 |
| Surface load | qz=−sin(πx) sin(πy/0.8) Pa; coherent nodal loads |
| Supports | UZ=0 on all edges; RX=0 at x=0,1; RY=0 at y=0,0.8 |
| Membrane gauges | UX=UY=0 at (0,0), UY=0 at (1,0); no RZ fix |
| Meshes | 10×8, 20×16, 40×32, regular rectangles |
| Accuracy limits | Apply only to the 40×32 mesh |

The exact model files and their SHA-256 values bind this scope. No extension
to other thicknesses, loads, supports, distorted or warped elements, junctions,
nonzero membrane response, or shear-dominated regimes is inferred.

## Analytical reference and normalization

For `kx=π/a`, `ky=π/b`, `s=kx²+ky²`, `D=Et³/[12(1−ν²)]`, `S=(5/6)Gt`,
`B=q0/(D s²)`, `W=B+q0/(S s)` and `φ=sin(kx x)sin(ky y)`:

```text
w = W φ
RY = −B kx cos(kx x) sin(ky y)
RX =  B ky sin(kx x) cos(ky y)
beta = (RY, −RX); gamma = grad(w) + beta
MXX = D B (kx² + nu ky²) φ
MYY = D B (ky² + nu kx²) φ
MXY = −D B (1−nu) kx ky cos(kx x) cos(ky y)
QX = q0 kx/s cos(kx x) sin(ky y)
QY = q0 ky/s sin(kx x) cos(ky y)
work_exact = q0 W a b / 4
```

The center reference is **−0.0305746039239068 µm** for 20 mm, and
−30.4873674438972 µm for the separate 2 mm characterization.
The rotations depend on B, not W. The independent reimplementation checks
the load integrals, support conditions, gradients and MITC shear tying.

L2 errors include the square root of the ratio of integrated squared norms.
The moment norm uses `MXX²+MYY²+2MXY²`; the shear norm uses `QX²+QY²`.
N is exactly zero in this benchmark: no relative error to zero or accepted
nonzero membrane response is claimed. This is numerical verification against
the specified plate equations, not experimental validation of a structure.

The free residual is `||D(Ku−f)||inf / max(||DKu||inf, ||Df||inf)` over free
DOFs. Here Lc=1 m; rotational equations are divided by Lc. There is **no 1 N
floor**. Force/moment balances use `F0=3.2/π² N` and `Lc F0`; energy uses
`|fTu−2U|/max(|fTu|,|2U|)` with **no 1 J floor**. Each limit is 1e−8.
The energy is also integrated independently from recovered element fields.

## Results

### Accepted 20 mm series

| Mesh | Center UZ, µm | Free residual | Center error | L2 UZ | Work error | L2 M | L2 Q |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10×8 | −0.0303033369684 | 6.15449e−12 | 0.887230% | 3.032162% | 2.956508% | 8.522779% | 10.505822% |
| 20×16 | −0.0305075064014 | 3.82680e−11 | 0.219455% | 0.763133% | 0.743954% | 4.237994% | 5.254368% |
| 40×32 | **−0.0305578741073** | **2.42556e−10** | **0.054718%** | **0.191103%** | **0.186292%** | **2.116073%** | **2.627386%** |
| Limit at 40×32 | — | **1e−8** | **1%** | **1%** | **2%** | **5%** | **10%** |

All three meshes pass force, moment and work/energy checks. The observed
orders for L2 UZ are 1.990 and 1.998; those for M and Q are about one. This is
observed convergence on this series, not a universal convergence theorem.

At 20 mm, transverse shear contributes only 0.288205% of the exact energy.
Similar error levels at 2 mm provide useful characterization but do not
establish general freedom from locking or a shear-dominated capability.

### Failures retained

| Case | Failed criterion | Observed value | Frozen limit |
|---|---|---:|---:|
| Roof20 | Distance to the literature band | 1.444547% | 1% |
| Roof60 | Growth of distance, 40→60 | +0.471512 percentage point | +0.25 point |
| Roof80 | Free residual | 1.1549881e−8 | 1e−8 |
| Plate2mm_40x32 | Free residual | 3.4702356e−8 | 1e−8 |

The 2 mm fine plate passes the five accuracy objectives separately, but its
joint acceptance fails. Its arrays are deliberately included so this failure
can be reproduced instead of hidden. The native solver's L2 residual limit
of 1e−7 differs from this study's weighted infinity-norm limit of 1e−8.

The roof60 has a genuine native result, mean UZ(A)=−304.032796495 mm,
matching the archived external Schur result at the two probes within
4.13e−9 mm. This establishes native execution, not convergence to the
literature reference. The roof sequence is −297.637177791, −302.608735569,
−304.032796495, −304.660480064 mm for 20/40/60/80. The last state fails its
algebraic gate. No added RX/RY/RZ constraint occurs in these soft models.

The roof band is a literature target, not a certified exact interval:
[Krysl and Chen, §6.1 and Fig. 2](https://doi.org/10.1007/s11831-022-09798-5).
The ratio |wA|/R=0.0120800…0.0120816 gives [−302.04,−302.00] mm at R=25 m.
The distance denominator is 302.02 mm. QUAD4 facets and curved Aster QUAD9
are different discretizations; identical-discretization gates are not applied.

Roof N/M/Q acceptance is not established. At 60 paired one-sided samples,
the difference Aster20−Aster40 in Q is 293.782% of the sampled Aster40 norm.
This is not an error against an exact field, but it prevents calling Aster40
a converged shear-field reference. Nodal equilibrium does not establish the
accuracy of the physical fields or their integrated traces.

## Public evidence selection

- [selected-fixtures-manifest.json](selected-fixtures-manifest.json) identifies
  54 original files selected for the six plates; every byte and SHA-256 is
  retained. They contain model definitions and numerical arrays, not machine
  paths or private execution metadata.
- [criteria.json](criteria.json) keeps every numerical threshold; its public
  copy omits the original internal authorization identifier and retains the
  original file's hash.
- [audited-algebraic-results.json](audited-algebraic-results.json) preserves
  the independently recomputed metrics for all ten states, including failures.
- [plate-metrics.csv](plate-metrics.csv) and
  [roof-profiles-comparison.csv](roof-profiles-comparison.csv) preserve signed
  values and the specified comparison profiles.
- [scripts/recompute_plates.py](scripts/recompute_plates.py) independently
  reconstructs the analytical reference, coherent loads and plate fields.

Original full archive SHA-256:

```text
8afdfeee93e97d22daea92ae0a51b20190932af777c6991479edc9141c3778e6
```

Executed wheel SHA-256:

```text
c0f8cfdefed430a7bb3f38c5826b3f3c6b033a03a05f482d147a09d1821edb3a
```

The complete original archive is not duplicated here. This public selection
supports independent plate readback; full roof matrices, full execution logs
and the original cumulative evidence history remain outside this selection.
The roof statements are retained audit findings, not new public solves.

## Reproduce the checks without solving

From the repository root, with NumPy, SciPy and pytest installed:

```bash
python -B -m pytest -q tests/verification/test_mitc4_lot07_archived_evidence.py
```

These tests verify frozen evidence: hashes, reduction, constraints, residuals,
balances, analytical accuracy and retained failures. They do not execute QF
or qualify numerical changes made to a future solver version. Recovered
fields are computed from archived native u; they are not new native exports.

For detailed plate readback, writing to a new directory outside the fixtures:

```bash
python -B qualification/studies/mitc4_static_030_sinus_t20_lot07/scripts/recompute_plates.py \
  qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures \
  lot07-plate-readback
```

The full engineering baseline has not been rerun for this evidence-only
publication. The current standard GitHub workflows target main, so a push
to this study branch is not evidence of green CI. Executed local checks are
listed in `verification-receipt.json`.

## Remaining work

First isolate the numerical precision issue on the frozen fine 2 mm system,
without changing its load, constraints or acceptance threshold. A diagnostic
external solution would not retroactively pass the original native result.
The roof40→60 mechanical trend remains a separate issue even if the roof80
residual is improved. Geometry, formulation and stabilization require a
controlled comparison; none is established as the sole cause by this lot.
