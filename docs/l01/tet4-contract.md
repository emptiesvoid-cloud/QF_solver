# L01: preliminary analytical TET4 contract

This is a development contract, not qualification evidence. A native
installed-wheel TET4 pilot and the other prepared L01 witnesses are recorded
under `evidence/`. The mechanical CI matrix and cross-platform comparison are
not complete. No historical numerical result is transferred or claimed here.

| Case | Public route and size | Independent reference | Observables and limits | Scope |
| --- | --- | --- | --- | --- |
| TET4 axial | JSON load and linear_static direct solve; one unit tetrahedron, 4 nodes, 12 total DOFs and 3 free DOFs | Constant-strain isotropic elasticity, homogeneous E=210 GPa, nu=0.3. The supports give strain xx=u, all other strains zero. Volume = 1/6 m³; lambda=E nu/((1+nu)(1-2nu)), mu=E/(2(1+nu)). Applied nodal force F=1000 N. | u=F/(V(lambda+2mu)) m; stress xx=F/V Pa; stress yy=stress zz=lambda u Pa; energy=Fu/2 J. For each nonzero observable, absolute error divided by the analytical magnitude <=1e-8. | This is an exact one-element constrained-strain problem, not a general element qualification. |

TET4 does not expose a serialized element energy; the comparator derives it
from the reported constant stress and strain as V sigma:epsilon/2. This is a
field consistency check, not an independently reported solver energy. The
comparator also calculates half the external work from the returned loaded
displacement; each is separately compared to analytical Fu/2 at relative
limit 1e-8. All six strains are checked; zero strains and the difference
between reported strain and the strain reconstructed from returned nodal
displacements have absolute limit 1e-16. Support displacements have absolute
limit 1e-16 m. These limits were specified before any native L01 result.

The reference follows directly from small-strain Hooke's law and virtual work:
internal energy V (lambda+2mu) u²/2, differentiated with respect to the sole
nonzero displacement, equals F. Zero shear and transverse free displacements
are checked with absolute limits of 1e-6 Pa and 1e-16 m, respectively. Those
absolute thresholds avoid division by a zero reference. The numerical tolerance
is deliberately much larger than double precision roundoff and much smaller
than a 1% perturbation. Mechanical accuracy is distinct from algebraic
residual, force and moment balances, which are checked separately by
`compare_balance.py` using the serialized reactions and residual.

For this TET4 fixture the analytical individual reactions are additionally
checked against `(-F, -r, -r)` at node 0, `(0, r, 0)` at node 2 and
`(0, 0, r)` at node 3, with `r=F nu/(1-nu)`. The maximum component error is
normalized by F and compared with 1e-8. This additional check was introduced
after the first native pilot, so it is a post-hoc diagnostic for that run and a
prospective criterion for later runs; it is not part of the pilot's original
acceptance claim. A balanced but wrong set of reactions must not pass it.

The fixture matches the topology and loading of `tests/helpers/models.py`'s
`_tet4_static_model`; its derivation here is independent of QF assembly and
post-processing. No historical run is reused. Candidate transfer requires a
clean, recorded source SHA, installed-wheel origin and actual execution; the
pilot record supplies these for its one Windows case.
