# L01 preliminary TET4 dynamic contracts

These cases were executed as bounded Windows development witnesses and are not
qualification evidence; their records are under `evidence/`. They use no
historical run. The single-mode and Newmark models leave only node 1 UX free;
the three-mode model leaves all three translations at node 1 free. Density is
7800 kg/m³; E=210 GPa and nu=0.3. The models use the public JSON and solve
interfaces.

| Case | Reference | Observables and limits | Scope |
| --- | --- | --- | --- |
| Modal TET4, one element | With C=lambda+2mu, k=C/6 and consistent mass m=rho/60, f=sqrt(k/m)/(2pi). These follow by integrating the linear vertex function and its square on the tetrahedron. | Frequency, eigenvalue, mass normalization and scalar residual all use 1e-8 normalized error. | One mode only. Cross-mode mass orthogonality is vacuous in this scalar case. |
| Modal TET4, three free components | The x stiffness is C/6, the two transverse stiffnesses are mu/6, and each consistent mass is rho/60. The two transverse frequencies coincide. | Three frequencies and eigenvalues, independently reconstructed residuals, the mass Gram matrix and the doublet's mass-weighted projector have normalized error <=1e-8. | This model uses a single vertex of one tetrahedron. The doublet is checked as a two-dimensional subspace, without selecting a preferred basis. |
| Newmark TET4, one element | Undamped free motion with initial q=1e-4 m, v=0. Average acceleration beta=1/4, gamma=1/2, dt=2e-5 s, 40 steps. Its independently solvable discrete phase is theta=2 atan(sqrt(k/m) dt/2); q_n=q_0 cos(n theta), v_n=-q_0 sqrt(k/m) sin(n theta). | Signed displacement history normalized by q_0, signed velocity normalized by q_0 sqrt(k/m), and total energy normalized by k q_0²/2 must each have maximum error <=1e-8. | This checks a single discrete mode and the stated consistent mass and integration parameters. It does not establish general transient accuracy. |

For m, the unit tetrahedron has volume 1/6 m³ and integral of the squared
vertex shape function is V/10. For k, the only nonzero strain is q in xx,
so the strain-energy derivative gives k=C V. These expressions are independent
of QF's assembled matrices. The discrete phase follows from applying the
trapezoidal rule to the two scalar state equations, rather than replaying a
QF trajectory. Zero crossings are normalized by the fixed initial amplitude,
not by a theoretical value near zero.

Serializing a checkpoint or resuming from a checkpoint left by an uninterrupted
full run alone would not establish the requested interruption behavior.

A prospective installed-wheel restart witness is prepared in
`test_restart_wheel.py`: the same scalar Newmark model runs for 1000 steps in a
continuous process, a second process writes atomic checkpoints and is stopped
after an intermediate checkpoint is observed, and a third process resumes
that checkpoint. The interrupted process must be alive when stopped, must not
produce a final result, and all its observed descendants must terminate. The
checkpoint step must be strictly between the initial and final steps. The
resumed signed displacement, velocity and total energy histories are compared
to the corresponding continuous steps, normalized respectively by the initial
displacement, initial displacement times angular frequency, and initial
energy; each maximum must be at most 1e-8. These criteria precede any execution
of this restart witness. The existing 40-step Newmark comparison remains a
separate check against the discrete integrator solution.

One Windows installed-wheel execution of this witness is recorded under
`evidence/restart-wheel-20261214`. It interrupted a running process after an
intermediate checkpoint and resumed in a separate process. Both completed
results report a qualification `WARNING`; this is development evidence only.

The original restart reduction could hide nonfinite inputs and did not verify
timestamps. The revised shared comparator checks both histories before any
reduction, including step order, timestamps, required fields and final nodal
dimensions. It checks the checkpoint digest captured before resume, the
Newmark metadata and the checkpoint state against the continuous history.
It also verifies the checkpoint remains unchanged after resume. The original
and instrumentation-change restart archives were reread with the corrected
checks; [the reread report](evidence/restart-corrected-reread.json) records
993 and 992 matching suffix steps respectively. This is a reread, not another
native solve, and the historical outputs and original reports are preserved.
