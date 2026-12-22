# L01 preliminary analytical TET10 contract

This case was executed as one bounded Windows development witness, with a
qualification warning; its record is under `evidence/`. It does not change
any qualification or maturity decision. No historical numerical result is used.

| Case | Public route and size | Independent reference | Observables and limits | Scope |
| --- | --- | --- | --- | --- |
| TET10 vertex | JSON load and linear_static direct solve; one straight unit tetrahedron, 10 nodes, one free DOF at node 1 UX | E=210 GPa, nu=0.3, nodal force F=1000 N. The Lagrange vertex function is N=x(2x-1); only ux=qN is free. Isotropic elasticity and the integral below give q=10F/(lambda+2mu). | q and derived strain energy Fq/2 use relative error <=1e-8. At all four integration points, all six stress components use absolute error normalized by (lambda+2mu)q <=1e-8, including zero components. The field-derived energy uses the point weights and reported stress and strain. | This highly constrained polynomial witness tests only this one load/support configuration; it is not a general TET10 qualification. |

With dN/dx=4x-1, the strain has only epsilon_xx=q(4x-1).
The unit tetrahedron cross-section at x has area (1-x)²/2, so the exact
integral of (4x-1)² is 1/10 m³. Differentiating the elastic energy gives
F=(lambda+2mu)q/10. Stress is
`(lambda+2mu, lambda, lambda, 0, 0, 0) * q * (4x-1)` in Pa.
The implementation uses a dimensionless unit geometry; SI units are assigned
to the stated dimensions and loads. An independent symbolic integration of
the polynomial gives 1/10. The four expected integration points are a
software-output contract, not the source of the reference integral.

For both static fixtures, the balance comparator reconstructs the reaction
resultant and moment about the origin from individual serialized nodal
reactions and model coordinates. It adds the known applied load, normalizes
force and free residual by 1000 N and moment by 1000 N m (1 m characteristic
length), and limits each ratio to 1e-8. These algebraic checks are separate
from the analytical accuracy checks and do not provide an independent
mechanical reference. The free-residual norm itself is reported by the solver.

The fixture's tetrahedron and node ordering follow `tests/helpers/models.py`;
the supports and analytical load case are newly defined here. Candidate
transfer requires an authorized execution of the recorded installed wheel;
the recorded Windows run provides one such development observation. No
previous run is asserted to transfer.
