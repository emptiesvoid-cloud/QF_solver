# L01 preliminary planar MITC4 membrane contract

This case was executed as one bounded Windows development witness, with a
qualification warning; its record is under `evidence/`. It adapts the one-element square,
material and edge loads in `tests/helpers/models.py::write_shell_model`,
changing the supports to permit the analytical affine plane-stress state.
It is not a transferred historical qualification result.

| Case | Route and size | Independent reference | Observables and limits | Scope |
| --- | --- | --- | --- | --- |
| MITC4 membrane | Public JSON and linear_static/direct; one 1 m × 1 m square, four nodes; UZ and all rotations fixed, UX fixed on x=0, UY fixed on y=0 | Constant plane stress: total 2 N uniformly distributed on the x=1 edge, E=1000 Pa, nu=0.25, thickness 0.1 m. Thus sigma_xx=20 Pa, epsilon_xx=0.02 and epsilon_yy=-0.005; the nodal loads 1 N each are the consistent edge resultant. | UX=0.02 m at nodes 1 and 2, UY=-0.005 m at nodes 2 and 3; relative error <=1e-8. Reconstruct force and moment from individual reactions including nodal couples: norms normalized by 2 N and 2 N m, and free residual by 2 N, all <=1e-8. | An in-plane affine membrane patch only; no bending, transverse shear, shell field recovery, general shell qualification or historical evidence transfer. |

The affine displacement `ux=0.02 x, uy=-0.005 y` satisfies the support and
traction conditions. The free-residual norm remains a solver-reported
algebraic observable; the force/moment comparator independently sums the
serialized reactions with the prescribed applied forces. The zero resultant
and moment are normalized by a nonzero force and a 1 m characteristic length,
not by their theoretical zero values. All six shell DOFs participate in the
reaction-wrench check, including support moments.
