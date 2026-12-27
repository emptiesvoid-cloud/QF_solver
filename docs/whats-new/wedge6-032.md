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
The analytic quadrature witness and matrix tests have distinct execution
requirements. See the development test file for exact node identifiers.

## Limits and follow-up

The six-point stiffness integrand on a non-affine prism generally contains
inverse-Jacobian terms and is not guaranteed exact. Cyclic node permutations
and affine strain reproduction are useful checks, but they do not establish
convergence in bending, torsion, pressure or extreme slenderness. The richer
reference rule is a numerical comparison, not an independent physical
validation. No general distortion limit or new modal qualification is
claimed. The example `examples/wedge6_032.json` supplies a small tapered
static model for inspection and future bounded runs.
