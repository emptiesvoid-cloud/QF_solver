---
doc_id: DOC-CAPABILITY-028-001
revision: 2.0
status: controlled_candidate
applicable_version: 0.3.3-candidate
reviewer: ""
approver: ""
---

# QF Solver capability index

**Candidate documentation:** `0.3.3` (unpublished)<br>
**Current published release:** `0.3.2`<br>
**Rotating modal and Campbell:** `EXPERIMENTAL`, within their declared scope.

## Experimental solids in the 0.3.3 candidate

WEDGE15 is experimental for linear static isotropic response on strictly affine
prisms. The compressible neo-Hookean route is experimental for TET4 and
affine-reference HEX8 under the documented engineering profile in SI units.
Neither route has a release qualification. See the [candidate scope and
limitations](../whats-new/0.3.3.md) before interpreting the historical tables.

## Selecting a route

The [0.3.1 limitations table](0.3.1.md) identifies the routes affected by
that corrective release and links to the cumulative 0.3.0 capability matrix.

Use the [detailed capability matrix](0.3.0.md) to choose an interface
and the [evidence tables](../verification/0.3.0.md) to check a model,
method or archived observable. The summary below retains the original
decisions. A historical decision can differ from current preflight.
The [first checks](../getting-started/0.3.0.md) illustrate that distinction.

## Experimental shells in the candidate

| Explicit identity | Scope of the candidate |
| --- | --- |
| QF-HCT3 | `EXPERIMENTAL`; input inspection and previously authenticated archive recovery. Public resolution is refused before assembly, qualification `NONE`. Specific large AC80/DAM80 states have demonstrated numerical failures; no general safe size has been established. |
| QF-MITC4D-N and QF-MITC4D-D | `RESEARCH`; inspection only. Both variants refuse execution before assembly, including for previously attested inputs. Validated recovery and exports are closed. |
| Historical MITC3 and MITC4 | Existing inputs, defaults and evidence limits. No automatic substitution. |

The installed guide `qf_solver/docs/experimental_shells.md`
documents the separate input format, the N03 thin-plate refusal and the
restrictions on the HCT3 examples. The [bounded HCT3 evidence](#hct3-bounded-evidence)
retains favorable witnesses and adverse observations with their original scopes.
The tools described in `qf_solver/docs/candidate_examples.md`
read saved J10, F36 and J34C data and preserve their original status.

### Reading saved HCT3 results

Keep the original Python, NumPy and BLAS/LAPACK environment with saved results.
An otherwise intact archive may fail an exact operator check on another
platform. The same B1 record was accepted on Windows and refused on Linux
during candidate testing.
Treat a refusal as final for that environment. Keep the original digests
and use the producing environment to investigate.

## HCT3 bounded evidence

The 2026-12-21 review described an unpublished candidate. Its findings do not
establish independent acceptance or release authorization. QF-HCT3 remains
`EXPERIMENTAL`, with `qualification=NONE`.
The public interface reads, saves and inspects inputs, but refuses every HCT3
resolution before global assembly. This conservative boundary is independent of
filename, benchmark name, mesh ordering, coordinate frame and support labels.
The implementation retains its private research integrator and numerical guards;
research access does not confer public support or authorization to compute.
Previously saved HCT3 states can only be read or recovered through their existing
provenance and guard checks. Their original decision and provenance are not a
new solve or a qualification of this candidate.

### Evidence and its limits

The independent large-state review used candidate commit
`78231277416049782c54ad846b2cd15a7dbb7cfc`, tree
`7d7e2946b5cf9aee211670e9c0f2db382724de24`, and its separately identified
Windows 3.13 and Linux 3.12 installations. It reported the following:

| Observation | Evidence retained | Boundary |
| --- | --- | --- |
| P0-2 cubic patch | Four favorable scoped lines on the exact input and recorded installations. | Does not establish other inputs or a new candidate solve. |
| P0-1 quadratic patch | Three favorable scoped lines; Linux direct-wheel harness stopped before the engine. | No common four-installation success; no blanket claim. |
| P2-05 pressure | Three favorable scoped lines and a favorable Windows direct-wheel fixed-state reread after a harness failure. | One 40×32, 2 mm model, original order, recorded controls and installations only; the incident remains. |
| B1, 10×8 | Historical Windows and Linux fixed-state replays. | These are not new resolutions on each distribution. |
| P2-11, P2-12, P3-03 and P3-04 | Specific 80×64, 2 mm DAM and AC states in original and geometric-reverse order: 13 native failures, two public failures with incomplete native captures, one interrupted restitution. | Eight distinct model/platform numerical datasets underlie 16 distribution attempts. They do not prove a general mesh-size or conditioning threshold. |

The 13 complete native captures all failed balance; nine also failed the Q12,
closed-f8 and local-192 checks. The independent fixed-state investigation
identified accumulated double-precision bending-block rounding as the main
contribution to the observed balance defect, with additional contributions from
storage, summation and engine residuals. This is a demonstrated numerical
failure for these states. Missing evidence for other inputs is incomplete
validation, not proof of the same defect.

The mechanical limit remains **1e-8**. The historical AC80 warning at 0.04332%
margin, the excluded alternative at 1.1240805893777715e-8, the DAM80 and P3
failures, and all other original warnings remain. P0-1, P0-2 and P2-05 are not
silently promoted to a new source commit. The previous independent assessment
was conditional and did not grant global M2-J acceptance. Identity of a kernel
alone cannot establish equivalence of changed public interfaces or installations.

QF-MITC4D-N and QF-MITC4D-D remain `RESEARCH` and input-inspection only, without
resolution, validated recovery or substitution. Historical MITC3 and MITC4
remain separate and retain their own recorded scopes and restrictions. The
historical objective was to extend HCT3 validation and conditionally prepare MITC4D
experimental activation. No date or qualification is promised.

## Published evidence

**0.2.12:** B* small-rotation
frictional contact is recorded as `EXPERIMENTAL_BOUNDED` in a dedicated C01
record. This does not update the published 0.2.11 capability matrix or certify
the route. See the [scoped contract](../contact_small_rotation_work_conjugate_transfer.md)
and [example](https://github.com/emptiesvoid-cloud/QF_solver/blob/58e707da328c46a8797246a7ca75cdf6ca967dc4/examples/contact/frictional_bstar_small_rotation/README.md).
The parent WP-C01 disposition remains `CLOSED_NEGATIVE` with remediation open;
this sub-capability does not change that status.

The table combines the historical 0.2.11 baseline with later versioned
records. Their original maturity decisions remain in force. New experimental routes have separate
contracts and evidence. In particular, source implementation and a
successful test do not by themselves establish qualification.

## How to read the statuses

`QUALIFIED_BOUNDED` refers to the recorded scope, which can be limited to individual observations.
`EXPERIMENTAL_BOUNDED` means the route has limited evidence but is not a
general qualified capability. “Owner-accepted bounded evidence” is reported
as such and is not silently relabeled `QUALIFIED_BOUNDED`. “Audited; maturity
not promoted” means a technical audit exists but no maturity promotion was
recorded. The 46-case registry remains the authority for its original 0.2.8
scope and counts; this current index does not rewrite it.

## Capability matrix

| Domain | Capability | Maturity / evidence status | Scope and limitation |
| --- | --- | --- | --- |
| Linear | TET4, TET10, HEX8, HEX20 | `QUALIFIED_BOUNDED` — [registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json) | Recorded elastic element/analysis combinations only; read the registry row and route boundary. |
| Linear | WEDGE6 static | `QUALIFIED_BOUNDED` — [WP05 Owner record](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/wp05_owner_gate_final.json) | Historical Gmsh Prism 6 isotropic small-strain cases. The installed static route reports `EXPERIMENTAL_ROUTE`. |
| Linear | MITC4 static sinusoidal plate, 20 mm, lot 07 | `QUALIFIED_BOUNDED` — [public register](https://github.com/emptiesvoid-cloud/QF_solver/blob/59bd232785db66a56594c45f797d4dc4a1b99833/src/solveur/compatibility/mitc4_static_lot07_030_owner_promotion.json), [original lot 07 evidence](https://github.com/emptiesvoid-cloud/QF_solver/tree/59bd232785db66a56594c45f797d4dc4a1b99833/qualification/studies/mitc4_static_030_sinus_t20_lot07) | Only the frozen 40×32 JSON model on 0.3.0, a planar isotropic 1×0.8 m plate, 20 mm thick, with prescribed supports, coherent sinusoidal load and `linear_static/direct` with SciPy. Algebraic checks pass on the three 20 mm meshes (10×8, 20×16, 40×32). The five accuracy criteria apply to and pass on 40×32 only. The historical run retains its native `WARNING` (“Qualification scope 'mitc4-linear-static' is not readiness PASS.”). The original lot records failures for the 2 mm plate at 40×32 and for Scordelis–Lo. |
| Linear | MITC4 static sinusoidal plate, 2 mm, lot 07 R2 | `QUALIFIED_BOUNDED` — [public register and R2 evidence identities](https://github.com/emptiesvoid-cloud/QF_solver/blob/59bd232785db66a56594c45f797d4dc4a1b99833/src/solveur/compatibility/mitc4_static_lot07_t2_030_owner_promotion.json) | Only the frozen 40×32 planar isotropic JSON with prescribed supports and coherent sinusoidal load, `linear_static/direct` with SciPy. R2 passed the free residual limit of 1e−8 and the five accuracy criteria after one bounded correction. The Owner accepted the native `WARNING` for this model. The original residual `FAIL` and the R1 archive-limit `TECHNICAL_STOP` remain part of the evidence history. |
| Linear | MITC4 Scordelis–Lo soft 40×40 | `QUALIFIED_BOUNDED` for two observations — [public register](https://github.com/emptiesvoid-cloud/QF_solver/blob/59bd232785db66a56594c45f797d4dc4a1b99833/src/solveur/compatibility/mitc4_static_scordelis_lo_030_owner_promotion.json), [point contract and evidence](https://github.com/emptiesvoid-cloud/QF_solver/tree/59bd232785db66a56594c45f797d4dc4a1b99833/qualification/studies/mitc4_static_030_scordelis_lo_40x40) | Only the two signed global UZ values at A− and A+ of the exact JSON, tested separately in `linear_static/direct` with SciPy. CLI and API list them in `observable_qualification`. The roof route remains `EXPERIMENTAL_ROUTE`. The Owner accepted the native `WARNING` for these observations. The 40→60 convergence check remains `FAIL` and N/M/Q remain diagnostic. C80 corrects an archived state and X6040 measures one refinement path. |
| Linear | J7 distorted HEX8-L1 16×2×2 | `QUALIFIED_BOUNDED` for one observation — [public register](https://github.com/emptiesvoid-cloud/QF_solver/blob/59bd232785db66a56594c45f797d4dc4a1b99833/src/solveur/compatibility/j7_hex8_l1_16_030_owner_promotion.json), [archived observation scope](../verification/0.3.0.md#exact-input-decisions) | Signed weighted tip UZ only, on the frozen JSON under the specified distributed traction. The native `linear_static/direct` SciPy result is −493.336395462386 m with at most 0.897870% relative error. The route stays experimental, and both engineering warnings remain. Other outputs and new solves are outside scope. The historical HEX8-SRI case remains excluded at 2%. |
| Linear | Frozen single-element HEX20 R4 | `QUALIFIED_BOUNDED` for the archived two-word observations | Exact JSON and wheel-generated rigidity with two-word equilibrium at the origin. The moment ratio is 9.38628e-24 at a 1e-12 limit. The single-word displacement check fails at 4.26364e-10. The ordinary solve route and HEX20 regular-L2 retain their existing scope. See [`qualification/studies/hex20_r4_frozen_native_030/README.md`](https://github.com/emptiesvoid-cloud/QF_solver/blob/1a554fbddda001d610e07f93f492c24faf1301fb/qualification/studies/hex20_r4_frozen_native_030/README.md) in the source tree |
| Dynamics | Modal | Route-dependent — [registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json) | Controlled linear eigenvalue cases; mass formulation and family coverage vary by route. |
| Dynamics | MITC4 modal 16×4 witness | `QUALIFIED_BOUNDED` | Frozen planar isotropic cantilever, four `eigh` modes, one refinement iteration, and `experimental_exact_mitc4_modal_guard=true` at `1e-8`. The general MITC4 modal route remains experimental. |
| Dynamics | MITC4 modal Navier 16×16 witness | `QUALIFIED_BOUNDED` | Frozen isotropic simply supported square plate, six SciPy `eigh` modes, zero refinement and `experimental_exact_navier_modal_guard=true` at `1e-7`. Navier comparison covers four frequencies and the UZ subspaces for mode 1, the 2–3 doublet and mode 4. The sealed execution retains the Owner-accepted generic traceability warning. |
| Dynamics | MITC4 Newmark 8×2 witness | `QUALIFIED_BOUNDED` | Frozen isotropic console in undamped free vibration of its first QF mode. Direct Newmark, 160 steps of 0.0014945894591117854 s and signed tip UZ. The QF-mode reference checks time integration on that mode. |
| Dynamics | MITC3 damped harmonic 24×6 witness | `QUALIFIED_BOUNDED` | Frozen planar isotropic console at the three recorded frequencies with mass-proportional Rayleigh damping and the exact MITC3 guard enabled. The full QF spectral reference checks signed complex mean UZ at the seven tip probes. |
| Dynamics | MITC4 damped harmonic 8×2 witness | `QUALIFIED_BOUNDED` | Frozen planar isotropic cantilever, `direct_frequency`, mass-proportional Rayleigh damping and the bounded exact MITC4 guard at `1e-7`. The revised spectral reference checks signed complex UZ at node 25 for the seven recorded frequencies. |
| Dynamics | WEDGE6 modal | `QUALIFIED_BOUNDED` — [registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json) | Homogeneous isotropic consistent-mass route; first three modes in the declared refinement scope. |
| Dynamics | Newmark | Route-dependent / mixed route experimental — [registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json) | Linear transient scope only; timestep, damping and mass assumptions apply. |
| Dynamics | Harmonic | Route-dependent / mixed route experimental — [registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json) | Recorded linear frequency-domain cases; no general nonlinear transient claim. |
| Rotating dynamics | `rotating_modal` | `EXPERIMENTAL` — [WP05 contract](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_11/wp05_gyroscopic_contract.json) | Serial dense QEP; straight circular-isotropic BEAM2 shaft, centered axisymmetric disks, constant signed spin, undamped/unprestressed small perturbations only. |
| Rotating dynamics | Campbell / modal tracking | `EXPERIMENTAL` — [WP06 contract](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_11/wp06_campbell_contract.json) | Explicit speed sweep over the WP05 model; complex MAC and ambiguity-preserving tracks. High-frequency pair ambiguous at 100 rad/s; no forced response or validated critical-speed prediction. |
| Material NL | Small-strain J2 | `QUALIFIED_BOUNDED` — [registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json) | Recorded homogeneous constitutive cases and element combinations only. |
| Geometric NL | Total-Lagrangian StVK | Audited `GO_WITH_LIMITATIONS`; maturity not promoted — [audit](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_9/wp04f/wp04_final_closure_audit.json) | Selected static serial TET4/HEX8 cases within explicit deformation/formulation bounds; excludes contact, dynamics, MPI/PETSc and high-order routes. |
| Geometric NL | Frozen C48×4×4 global response | Proposed `QUALIFIED_BOUNDED` pending Owner decision | The historical record concerns a frozen pair of trajectories. Access to the full archived pair is separate. Only the 91 global checks at steps 0, 12, 437, 453, 463 and 471 of the pinned QF wheel and Code_Aster trajectory. Cross-trajectory Cauchy remains `FAIL`. The public CLI and API retain their existing verdicts. |
| Coupled NL | Material + geometry | Owner-accepted bounded evidence — [WP10 decision](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_9/wp10_owner_acceptance.json) | Selected static cases across recorded families; not frictional contact, dynamics, Code_Aster correlation or MPI. |
| J2 rotations | Corotational J2 | `QUALIFIED_BOUNDED` within accepted scope — recorded Owner decision for this scope only | HEX8 route; large rotations with small local strains. Not general multiplicative finite-strain plasticity. |
| Contact | Frictionless penalty | `EXPERIMENTAL_BOUNDED` — [capability record](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/wp13_07d_contact_capability_record.json) | Node-to-triangle, penalty, bounded small-sliding cases; not self-contact or impact dynamics. |
| Contact | Frictional stick/slip | Owner-accepted bounded evidence; current-source formal requalification not established — [progress and limitations](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_9/progress.json) | Narrow serial route; mesh sensitivity remains; no general updated search or finite sliding. |
| Continuation | Adaptive increments / cutback | Bounded route evidence — [WP03 records](https://github.com/emptiesvoid-cloud/QF_solver/tree/main/qualification/0_2_9) | Full Newton, line search, stagnation and retry mechanisms are not a guarantee of convergence for arbitrary models. |
| Continuation | Arc-length | Experimental bounded evidence — [WP06 decision](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_9/wp06d_owner_bounded_experimental_decision.json) | No general bifurcation or postbuckling capability claim. |
| HPC | PETSc/MPI | Owner-accepted bounded evidence — [WP11 decision](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_9/wp11_owner_acceptance_r2.json) | Two-rank linear-static cases with replicated input and root-side assembly; no scaling or nonlinear distributed claim. |
| HPC | Distributed mixed PETSc/MPI runtime | `NOT_VALIDATED` — [historical runtime limits](../verification/0_2_8/README.md) | Development-cycle bounded linear evidence does not close generic mixed distributed gates. |
| Large model | Structured TET4 PETSc route | Route-dependent historical evidence — [limitations](../etat/limites.md) | Exact workload/environment only; not general scaling or hardware-independent performance. |
| External correlation | Code_Aster 18.1 | Owner-accepted bounded correlation — [WP12 decision](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/qualification/0_2_9/wp12_owner_acceptance_r2.json) | Same-mesh, linear-static and comparable observables; not physical validation or general nonlinear correlation. |

For the nonlinear architecture see the [mechanics overview](../mechanics/nonlinear-overview.md).
For concrete route restrictions see [known limitations](../etat/limites.md).
For published 0.2.10 evidence see the [0.2.10 V&V summary](../verification/0_2_10/README.md).
For GYRO-01–06 evidence see the [0.2.11 V&V summary](../verification/0_2_11/README.md).

## Registry boundary

The consolidated 0.2.8 registry contains 46 element-analysis combinations:
32 `QUALIFIED_BOUNDED`, 14 `EXPERIMENTAL`, and 0 `NOT_QUALIFIED`. These are
historical, scoped counts, not a current score or a count of every separate
workflow above. Mixed workflows, mechanics evidence, and external correlation
remain separate records. WP14 is on HOLD while the whole-repository G03 scan
is failed; the selected-package audit does not waive or clear that gate.
