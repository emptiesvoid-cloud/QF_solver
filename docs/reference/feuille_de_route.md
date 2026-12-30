---
doc_id: DOC-REF-004
revision: 2.0
status: controlled_candidate
applicable_version: 0.3.2-candidate
reviewer: ""
approver: ""
---

# Public roadmap

QF Solver 0.3.2 is the current documentation baseline for this candidate.
QF Solver 0.3.1 is the current published release. The previous 0.2.11 release has version DOI
[`10.5281/zenodo.23214487`](https://doi.org/10.5281/zenodo.23214487). Version
0.2.9 was a development/source snapshot, not a PyPI package, GitHub Release,
or version DOI. This roadmap is a product-level orientation; it is not a release gate,
tag, publication decision, or promise that an unqualified route is ready for
production.

The 0.2.12 release does not change the Owner-approved WP12 state
`WP12_CLOSED_BOUNDED_FOR_0_2_12_ALPHA`; bounded dispositions preserve the
recorded FAIL, INCONCLUSIVE and NOT_ACQUIRED states and do not grant general
qualification. See the [0.2.12 release overview](../whats-new/0.2.12.md).

## Candidate scope

The [reproduction guide](../verification/reproduction-0.3.0.md) identifies
which checks use installed data. A new public benchmark would need
redistributable inputs, declared dependencies, predefined observables and
a separate review. Replacing a withheld figure or archive does not change
a past validation decision.

The [0.3.0 matrix](../capabilities/0.3.0.md) and [release notes](../whats-new/0.3.0.md)
distinguish available methods from off-line studies, limited observations
and deferred work. In particular, the C24 and F36 controls, HEX8-L1,
EAS6 and two-word HEX20 records do not authorize broad extensions.

QF-HCT3 is `EXPERIMENTAL`: input inspection is available and public resolution
is closed before assembly. QF-MITC4D-N and QF-MITC4D-D are `RESEARCH`, with
inspection only and no public resolution or validated recovery. Historical
MITC3 and MITC4 are separate, without automatic substitution. Specific HCT3
large-state failures are demonstrated; a safe general boundary is not.

Further HCT3 validation and any experimental activation of MITC4D are outside
the current 0.3.2 candidate. Both require separate evidence and a decision.
Neither qualification nor an activation date is promised.
Any change of scope requires a separate candidate and verification. The J10,
F36 and J34C tools inspect archived data offline and retain historical failures
and missing evidence.

## Current direction

Version 0.2.11 includes prospective V&V consolidation and experimental
gyroscopic modal/Campbell routes within a bounded BEAM2-and-disk scope.
Neither route is promoted beyond `EXPERIMENTAL`. The
[verification summary](../verification/0_2_11/README.md) records its evidence
and limitations. The selected 0.2.11 distribution has been published after
exact-source release gates; this does not clear the whole-repository archive
or broaden any technical claim.

Follow-up work will extend evidence and reproducibility without
generalizing the existing bounded nonlinear routes or changing the linear
element-analysis boundaries. The current release already includes common
Newton and residual/tangent infrastructure, transactional state management,
bounded geometric/J2/contact routes, and continuation diagnostics. The
[capability index](../capabilities/index.md) and
[0.2.10 V&V summary](../verification/0_2_10/README.md) state what the
evidence accepts and what it excludes. The
[0.2.11 summary](../verification/0_2_11/README.md) adds the experimental
rotating evidence without rewriting those earlier decisions.

## Follow-up themes

1. Keep each future source and package audit bound to exact Git blobs; keep
   package-scoped and whole-repository archive gates distinct.
2. Extend nonlinear evidence only through separately declared, reproducible
   scopes; do not generalize beyond the families, formulations, or loads tested.
3. Requalify current-source frictional contact and preserve its observed mesh
   sensitivity until a new decision changes that scope.
4. Improve the distributed PETSc/MPI path before making general nonlinear or
   scaling claims.
5. Extend external numerical correlation only for comparable meshes,
   formulations, conventions, and observables; keep it distinct from physical
   validation.

## Deferred or outside the current claim

General finite-strain plasticity, general finite-sliding/self-contact,
nonlinear transient dynamics, broad postbuckling/bifurcation, nonlinear
distributed MPI/PETSc, universal scaling, GPU support, and certification are
not current public claims. Each requires its own technical evidence and
decision. Historical plans and qualification records remain in the archive
for provenance; they are not the active product roadmap and do not
automatically become current claims.

## Historical 0.3.2 maintenance proposals

- **Curved TET10 volume diagnostics** — Integrate the cubic determinant with
  a degree-three exact rule or explicitly report the approximation. Compare
  the diagnostic with the analytic volume 0.206454166667 for the map
  `x_i = r_i + 0.15 r_i²`. Keep the consistent mass check separate.
- **Internal HEX20 diagonal mass** — Guard or document row-sum lumping.
  A regular cube gives a negative corner mass of one eighth of total mass.
  Preserve the public refusal of lumped dynamic mass.
- **SIGPIPE outside CI** — Test coexistence with the meshing library in an
  isolated Linux process, including custom signal handlers. Document the
  scope of the existing launcher restoration.
