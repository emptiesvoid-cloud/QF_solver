# Condensing shell rotations with zero inertia

QF-AUDIT-010 changes the test for a massless drilling rotation. A small
number of kg·m² cannot be compared directly with the sum of kilograms
and rotation couplings in a different row. A fold may give positive
inertia to the mean director even if every facet is individually free
of drilling inertia.

The reducer keeps the boundary-compatible free space. For each candidate
director d and free column j it checks the magnitude of dᵀM[:,j] divided
by the sum of the absolute contributions to that same scalar. The test
also runs on the transpose. An exact zero needs no division. A lone
nonzero contribution has ratio one independently of its units. Rescaling
an entire conjugate column preserves the ratio. A separate check verifies
the transformed coupling rows against the corresponding absolute matrix
product before the stiffness Schur complement.

A resolved change of incident facet normal or an independent point
inertia in the drilling direction prevents condensation. A protected
rotation without a positive assembled diagonal raises a diagnostic.
`drilling_mass_tolerance` remains 10⁻¹⁰ by default, must be finite and
strictly between zero and one and now applies to dimensionless projection
residuals and facet tangent components. The diagnostic
`maximum_candidate_mass_row_ratio` reports the two-sided projection
test. `condensed_mass_coupling_ratio` reports the maximum transformed
relative residual. Neither field is a global mass fraction.

For two facets tilted by ±30° with a local coefficient of 8 × 10⁻¹¹ kg·m²
per tangent projector, the director carries 4 × 10⁻¹¹ kg·m². The
[algebraic cases](../../../tests/unit/test_g02_drill.py) compare energy,
rank and the response of prescribed matrices. They cover planar null
rotations, first-moment couplings, separate point inertia and aligned
constraints. The lazy check uses real vectors only.

This test cannot recover information rounded away during assembly.
A retained very small inertia may still lead to an ill-conditioned
problem. Native modal and dynamic analyses on folded shells need their
own evidence. Reconstruction of derivatives for time-dependent algebraic
forcing is a separate issue. The experimental domains are unchanged.
