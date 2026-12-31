# Laminate orientation in complex shell recovery

QF-AUDIT-011 affects the experimental MITC3 and MITC4 laminate stress
postprocessor. With a spatial reference direction, the ply angle in a
facet is the angle of that projected direction **plus** the local ply
angle. The processor now passes the resolved section to the face, ply,
peak and nodal recovery paths. The orientation offset is applied once.
The response vector, stiffness and linear constitutive law are unchanged.

The error can be recognized by comparing a valid projected reference with
equivalent explicit ply angles in a known facet frame. Check real and
imaginary stresses, both outer faces, material strains and the phase of
resolved nonzero components. Engineering shear strain is twice the off-
diagonal tensor strain. Shear stress has no such factor. Real history
probes using the same averaging function are also affected.

For one unrotated facet, prescribing ε₁₁ = 0.001 + 0.0005 i and a 90°
reference gives a local S11 amplitude near 11.23 MPa for E1 = 140 GPa,
E2 = 10 GPa and ν12 = 0.25. Using the unresolved ply axes instead gives
157.23 MPa in that example. The direction and size of the change depend
on the state and layup.

The [software tests](../../../tests/unit/test_g02_axes.py) inject
generalized strains and use an independent compliance calculation.
They check the postprocessor only. Actual displacement recovery and
MITC3 condensation require native tests. A reference parallel to the
normal and nodal averaging across unaligned frames remain unsupported.
