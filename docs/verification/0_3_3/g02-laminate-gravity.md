# Laminate self-weight on flat MITC3 and MITC4 facets

QF-AUDIT-015 has two independent causes. Checking raw material-level density
rejects a valid layup when the input only declares ply densities. Multiplying
a mean density by the thickness recovers the force but drops rotational work.

## Input and mechanics

Supply each density through the existing ply fields. The effective surface
mass is I0 = sum(rho_i t_i). Gravity requires positive finite I0/t. The
strict JSON grammar is unchanged. Redundant Python metadata must agree
with the weighted mean to rounding accuracy. A pair of contradictory
density aliases on one ply is rejected. Missing ply densities keep the
existing section interpretation. Check all values before trusting a model.

For a normal n and physical spin w, the offset velocity is z (w × n).
The couple per unit area is I1 (n × g), where I1 is the signed first density
moment measured from the geometric mid-plane, bottom to top. Its projection
on the drilling direction is zero. Uniform translational acceleration a has
no rotational entries. The retained load is M a. The consistent operator
already includes the inertial cross blocks from QF-AUDIT-005. For MITC3
it also includes the bubble projection Cᵀ M_expanded C. Compare the work
against the expanded field with admissible virtual rotations before relying
on this path. A uniform split of a triangle's couple is generally unjustified.

At nonzero I1 this route evaluates an element mass, including the MITC3
condensation work and its admissibility checks, even for static gravity.
The existing surface path is retained at zero I1. User-defined body force
remains a prescribed force density. The change does not add a new load type,
modify constitutive stiffness, or change the projected, unvalidated status
of warped MITC4. The element mass uses the projected facet in that case.

## Reproduction and limits

For two 10 mm plies of 1000 and 8000 kg/m³ on a flat 0.5 m² rectangle,
n = +Z and g = 9.81 X m/s², the resultant is 441.45 N and the couple
about the mid-plane centroid is +1.71675 N·m along Y. A virtual rotation
of −0.4 rad around Y does −0.6867 J of work. Reversing the layup reverses
this couple. This example does not quantify errors in a general structure.

The software tests replace the mass and surface operators with analytical
doubles. They exercise decoding, admission, frame changes, independent
work and balance checks. Native element loads, condensation, assembly,
constrained reactions and numerical limits remain to be checked separately.
Re-evaluate prior gravity cases with nonzero I1 and tangential acceleration.
No release qualification is implied.
