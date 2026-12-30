# WEDGE6 development verification for 0.3.2

## Scope and existing capabilities

WEDGE6 already provides a six-node isoparametric solid kernel, a six-point
stiffness and recovery rule, consistent translational mass, and a geometric
Jacobian certificate. The historical static WP05 and first-three-mode WP10
records describe bounded cases. The public static route is experimental and
the modal route has a bounded status. This work does not promote either route
or alter historical qualification records.

The reference domain is the unit triangle in `r,s` times `-1 <= t <= 1`.
With `z=(t+1)/2`, the bottom and top shape functions are respectively
`(1-z) L_i` and `z L_i`, where the triangle barycentric coordinates are
`1-r-s,r,s`. They sum to one and reproduce affine physical displacement
fields under the isoparametric map. Strains use engineering shear in the
order xx, yy, zz, xy, yz, xz.

The existing geometry certificate minimizes the determinant over the full
reference prism using its affine dependence on triangle coordinates and
quadratic dependence on `t` at each triangle vertex. Positive sampled
determinants alone do not establish validity. A positive certificate does
not establish acceptable conditioning or accuracy for slender or warped
elements. There is no universal distortion cutoff.

### Rejecting false positives from roundoff

A coplanar prism can produce small positive floating-point determinants at
every production point. Even the computed polynomial minimum can be positive
when its scale is set by the same rounding error. Before accepting a prism,
the solver now checks the minimum again using integer ratios of the stored
coordinates. It evaluates the endpoints and any interior quadratic minimum
at each triangle vertex before converting back to floating point. This
additional check can only make the original decision more conservative.
Every mass integration point must also have a finite positive determinant.

Check any previously accepted prism with zero or suspect volume against
the original geometry. Remesh degenerate regions and repeat affected
analyses. Positive orientation alone gives no accuracy guarantee.

## Consistent mass on non-affine prisms

The six-point triangle-by-line rule is sufficient for affine mass geometry.
For general valid prisms, `N_i N_j det(J)` can have total triangle degree
three and line degree four. The previous mass integration can therefore
underintegrate non-affine geometry. The mass path now uses a positive
Duffy-transformed 3-by-2 triangle rule and three-point line quadrature.
Exactly affine stored coordinates retain the six-point path. Stiffness and
recovery retain their original six points.

An independent scalar witness uses `x=(1+z)r`, `y=(1+2z)s`,
`Z=z`. The physical determinant with respect to `r,s,z` is
`(1+z)(1+2z)`. The first diagonal mass entry per unit density is
`(1/12)(1/3+3/12+2/30)`. The original rule misses the quartic term.
The test checks all scalar mass entries against barycentric and beta
integrals, and checks permutation invariance on the tapered prism.
For this example the old rule underestimates the first diagonal entry per
unit density by `1/1080`, approximately 1.71%. The enriched rule integrates
the polynomial to floating-point accuracy.
The analytic quadrature witness and matrix tests have distinct execution
requirements. See the development test file for exact node identifiers.

## Bounded development checks

The development checks cover an analytically solvable constrained single-node
static and three-mode problem, tapered-prism pressure and body resultants,
rigid fields, a proper rotation, cyclic node permutation, affine strain,
and an interior inversion missed by the six integration points. These are
small witnesses and do not establish general qualification.

The bending check uses a manufactured pure-bending field with zero Poisson
ratio on a unit triangular cross-section and length four. Interpolation
introduces a shear strain proportional to the axial distance from the
segment midpoint. For segment length `h`, curvature `k` and total length
`L`, the excess energy is `mu*k^2*L*h^2/48` in the declared unit geometry.
The one-, two- and four-segment results follow this expression. The excess
relative to the exact bending energy is 12, 3 and 0.75 respectively.
This illustrates shear locking in this interpolation witness. It is not a
cantilever displacement convergence study.

The first pressure check failed because its expected triangle area was
incorrect. The corrected oracle uses area 3 and pressure 2, giving force
`(0,0,-6)` and moment `(-6,4,0)` about the origin. Both attempts remain in
the development records.

## Bending under a prescribed end moment

A second witness solves a cantilever with a unit square section, clamped
at `Z=0`, two conforming prisms per axial layer, `E=1200` and zero Poisson
ratio. For curvature `k=0.01`, the exact three-dimensional displacement is
`u_x=-k Z²/2`, `u_y=0`, `u_z=k(x-1/2)Z`. The only nonzero stress is
`sigma_zz=12(x-1/2)`. Consistent top-face nodal forces integrate that
linear traction and give a unit moment with zero net force. The exact
work product `fᵀu` is `0.01 L`. The table gives computed work divided by
this reference. Values below one indicate excessive stiffness.

| Length / width | 1 layer | 2 layers | 4 layers | 8 layers |
|---|---:|---:|---:|---:|
| 2 | 0.33333 | 0.66667 | 0.88889 | 0.96970 |
| 8 | 0.03030 | 0.11111 | 0.33333 | 0.66667 |

Refinement improves compliance in this nested sequence. At length 8 with
eight layers, the work is still one third low. The displacement solution
minimizes potential energy over the discrete space. The earlier interpolation
test instead prescribes nodal values of the continuum field. These two tests
measure different effects of the same interpolation constraint.

## Geometry, interfaces and data paths

A second analytic mass matrix uses `x=r`, `y=s`,
`Z=z(1+r+2s)`. Its volume factor is linear in the triangle coordinates.
Integrating the resulting cubic monomials with the simplex factorial
formula checks the part of the enriched rule that the first example does
not exercise. The total volume is 1. All six orientation-preserving prism
relabelings agree after DOF reordering on the first tapered example,
including triangle reversals paired with exchange of the two ends.

A six-element stack with three layers reproduces the constant uniaxial
traction solution `u_z=Z/E` through the shared faces at zero Poisson ratio.
Force and moment balance errors are below 10⁻¹² in that test. The tapered
[JSON example](https://github.com/emptiesvoid-cloud/QF_solver/blob/bf0b3ec3bfdaa66b753f49cdadc288f1c5cf8592/examples/wedge6_032.json) also checks VTU cell type 13,
connectivity and the exported displacement vector. These paths existed
before 0.3.2. The INP mapping for C3D6 and mixed-result HDF5 layout are
visible in the source but were not exercised in this study.

[Element tests](https://github.com/emptiesvoid-cloud/QF_solver/blob/bf0b3ec3bfdaa66b753f49cdadc288f1c5cf8592/tests/unit/test_wedge6_032.py) and
[integration tests](https://github.com/emptiesvoid-cloud/QF_solver/blob/bf0b3ec3bfdaa66b753f49cdadc288f1c5cf8592/tests/integration/test_wedge6_032.py) include
the analytical references and tolerances. The small experimental Newmark
and harmonic regression tests on an affine prism check finite outputs only.
They do not validate non-affine forced response.

## Limits and follow-up

The six-point stiffness integrand on a non-affine prism generally contains
inverse-Jacobian terms and is not guaranteed exact. Admissible node permutations
and affine strain reproduction are useful checks, but they do not establish
convergence in bending, torsion, pressure or extreme slenderness. The richer
reference rule is a numerical comparison, not an independent physical
validation. No general distortion limit or new modal qualification is
claimed. The example `examples/wedge6_032.json` supplies a small tapered
static model for inspection. No torsion or Lamé tube study was performed.
