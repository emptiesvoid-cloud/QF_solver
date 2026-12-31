# Direct INP boundary conditions

The supported subset accepts zero restraints on a node or NSET and translational DOFs 1 through 3. Empty fields retain their position. For example, `12,1,,0` restrains UX only. The record `12,1,,2` prescribes nonzero motion and is rejected, even though 2 could be a valid end DOF in the third position. The record `12,1,2,0` restrains UX and UY. An explicit range must be ascending. A three-field zero retains its legacy interpretation.

For older imports, examine the original boundary cards, including blank end fields, and compare the resulting constrained DOFs with the intended supports. A successful import alone does not establish that the intended kinematics were represented. Prescribed nonzero motion, including scientific notation that underflows binary64, remains unsupported. This parser change adds no other INP feature.
