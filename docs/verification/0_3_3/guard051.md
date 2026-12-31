# QF-AUDIT-051 — Laminate shell middle

The geometric shell middle is the reference plane z = 0. Selecting the
nearest of the lower, middle and upper sampling positions of each ply can
return a nonzero z, or select plies that do not contain the reference plane.
For a 0.02 m laminate with 70/30 thickness fractions, the old selection
returns z = -0.003 m. Under pure bending it can report nonzero stress at
the reference plane.

The shell section recovery now finds the ply containing z = 0 and evaluates
the same oriented ply constitutive mapping at that position. At an exact
interface it returns both material-side limits. Thickness comparisons use
the exact values of the supplied binary floating-point thicknesses, avoiding
a length tolerance that could misclassify a nearby interface. The location
is `midplane` inside a ply and `upper` or `lower` on an interface.

The existing three samples per ply, outer-face results and failure-summary
extrema remain unchanged. The shared point formatter also evaluates failure
indices for the new section rows when strengths are provided. The change
applies to static MITC3 and MITC4 section recovery. Harmonic recovery has
its own complex-valued path and remains unchanged. No constitutive,
stiffness, mesh or solver changes are made.

The selection and constitutive mapping are covered by pure laminate
sentinels, including unequal plies, a true interface, a nearby interface
and an oriented ply with nonzero membrane strain. These checks do not
constitute an element-level or release qualification.
