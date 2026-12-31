# QF-AUDIT-044 — Signed TET10 quadrature and stateful J2

The opt-in `code_aster_5` tetrahedral rule has a negative centroid weight
(-2/15 on the reference tetrahedron) and four positive weights (3/40 each).
It is a valid polynomial integration rule. For spatially varying J2 states,
however, a signed sum of nonnegative local dissipation increments need not
be nonnegative. Likewise, a signed sum of positive local material tangents
need not be positive semidefinite. The archived affine TET10 witness has
normalized directional curvature -0.7779868297 with this rule and
+0.0122295390 with Hammer4. Its separate cyclic witness has nonnegative
pointwise increments and negative integrated dissipation. These are local
observations and do not establish a negative global dissipation.

Stateful Von Mises/J2 TET10 now rejects `code_aster_5` explicitly when
selecting the integration rule, including the total-Lagrangian and
corotational TET10 paths. No replacement rule is selected automatically.
Choose `hammer4` explicitly and rebuild the corresponding integration-point
states. The restriction also covers homogeneous J2 states for which the
signed rule might be admissible. It provides a conservative guarantee at
rule selection and avoids a state-dependent change of quadrature or
remapping history. Existing signed-rule J2 results must be assessed within
their documented scope. The five-point rule remains available for linear
materials and its mathematical weights are unchanged.

Positive quadrature weights alone do not guarantee stability of a full
finite-deformation tangent or accuracy for distorted geometry. This
restriction does not qualify J2, change the constitutive law, or authorize
an automatic migration of committed states. The selection-only unit
sentinels exercise rejection, default Hammer4 and the linear five-point
rule without running a finite-element solve.
