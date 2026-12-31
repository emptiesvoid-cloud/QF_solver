# Body-load geometry on HEX8 and HEX20

QF-AUDIT-016 concerns gravity and prescribed force per unit volume. The
previous extra test compared a dimensional determinant against the fixed
number 10⁻¹⁴. On a cube of edge L, det J = L³/8. In metres this created
an artificial cutoff near 43.0887 µm. A 40 µm cube was rejected in metres
and accepted in millimetres. Neither size alone diagnoses a bad element.

## Admission

Each load path reuses its own family's geometry contract before computing
nodal contributions. HEX8 compares det J to 10⁻¹⁴ times the cube of the
largest Cartesian extent. HEX20 checks det(J / ‖J‖₂) against 10⁻¹⁴.
The two tests can classify anisotropic cells differently. Both retain
the check for strict positivity on the entire closed reference cube.
Positive Gauss determinants alone do not rule out a fold. The relative
checks can also refuse a very slender cell which passed the old load
test despite failing its own element guard.

The raw integration weight must remain positive, finite and representable
with normal binary64 precision. The smallest normal number is an arithmetic
limit and supplies no physical length scale. Nonfinite coordinates, forces
and nodal values are refused. This change does not guarantee representability
of every product or remove the separate sparse accumulation filter on
very small loads. Inspect balances when using extreme unit systems.

## Checks and boundaries

Under positive rescaling, J scales by the length ratio and det J by its
cube. At fixed physical force, changing from m to mm divides the numerical
force per volume by 10⁹. In N–mm–s the corresponding mass unit is the
tonne. Enlarging the actual geometry at fixed force per volume instead
scales the resultant with the volume.

The regression tests leave geometry active and provide empty shape
sequences to bypass numerical loading. They check routing and admissibility.
The quadrature and interpolation weights are unchanged. For the future
native check on affine cells with a constant force density, expect weights
V/8 on HEX8, and −V/8 per corner and V/6 per edge midpoint on HEX20.
Check both force and moment for each unit system.

The HEX8 experimental EAS path continues to share this load helper with
no status change. Surface traction, non-affine mass, WEDGE elements and
native solve qualification are outside this correction.
