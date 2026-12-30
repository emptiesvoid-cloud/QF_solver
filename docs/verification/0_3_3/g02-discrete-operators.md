# Discrete springs and central inertia at small scales

QF-AUDIT-008 concerns passive input operators. Strict JSON admission and the
Python point operators now use the same test. A small negative diagonal,
a coupling to a zero diagonal, resolved asymmetry or an indefinite block
can reject data that previously passed an absolute check. Zero and
rank-deficient positive semidefinite stiffnesses remain admissible.
Mass itself must be strictly positive.

For every active diagonal define Dᵢ = √Aᵢᵢ. The matrix D⁻¹ A D⁻¹ is
dimensionless, even when the spring couples translation and rotation.
This congruence preserves the sign of energy and gives the same test
under positive rescaling of each coordinate. On this normalized matrix
the symmetry and minimum-eigenvalue allowances are 10⁻¹². A zero diagonal
requires an exactly zero row and column by the principal minors.
Numerical semidefiniteness within this allowance is a finite-precision
admission test. It cannot certify exact positivity in a near-null direction.

For a central inertia, the largest principal moment must also be at most
the sum of the others, with a relative allowance of 10⁻¹² of the largest
moment. Principal moments use one common scale in the orthonormal physical
frame. Applying the diagonal congruence to this triangle check would
change the physical ratios. A center-of-mass offset cannot cure an
inadmissible central tensor.

For example, 10⁻¹³ diag(1,1,3) kg·m² has positive rotational energy but
fails the triangle inequality. The same scale times diag(0,1,1) describes
a legitimate limiting case. See the [point and schema checks](../../../tests/unit/test_g02_disc.py).
Global assembly and the experimental rotational analysis routes require
separate physical validation. This change does not extend their scope.

The direct Python mass path now checks the center coordinates before
taking the translation-only shortcut. Nonzero offsets select rotational
coordinates even when their squared norm underflows. An unrepresentable
coupling or a lost diagonal with a surviving coupling is rejected.
