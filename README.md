# QF Solver

QF Solver 0.3.3 is a bounded release candidate. See the [candidate notes](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.3/docs/whats-new/0.3.3.md). Official qualification is pending. The published
0.3.2 distribution does not include the experimental WEDGE15 and compressible
neo-Hookean TET4 and HEX8 paths described in the [changelog](CHANGELOG.md).
Older versioned guides describe their respective releases.

For nodal stress arrays in candidate VTU files, consult `HasNodalVonMises`,
`HasNodalStressTrace` and `HasNodalPrincipalStress`. A mask of zero means
unavailable, even when the visualization buffer contains zero. Only a value
with a mask of one represents an observation. Invalid nodal stress numbers are rejected. These flags do not describe cell arrays.
Research buckling requires a positive initial constrained tangent and a
critical factor inside the search limit. Legacy total-Lagrangian TET10, HEX8 and HEX20 paths also
require a positive current Jacobian throughout each supported cell.

**Open-source finite element analysis for structural mechanics and dynamics in Python.**

QF Solver is designed for engineering-method development, research and reproducible
numerical verification. It goes from a mesh, materials, loads and constraints to
structural displacements, reactions, stresses, modes and response histories.
The source and documentation expose the element formulations, quadrature,
degree-of-freedom mapping, assembly, solver settings and result recovery so you
can trace how a result was obtained and decide whether the evidence fits your model.

[Install and start](#install-and-start) · [Model the structure](#model-the-structure) ·
[Choose an analysis](#choose-an-analysis) · [Inspect results](#inspect-results) ·
[Verification and limits](#verification-and-limits)

[Official site](https://qfsolver.org/) · [PyPI](https://pypi.org/project/qf-solver/) ·
[Python API](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/reference/qf_solver_api.md) ·
[Examples](https://github.com/emptiesvoid-cloud/QF_solver/tree/v0.3.1/examples) ·
[Changelog](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/CHANGELOG.md)

**Python 3.10+** · [Published versions and checksums](https://github.com/emptiesvoid-cloud/QF_solver/releases)

> **Newmark and WEDGE6 users of 0.3.1** · Use only one global load history.
> If you supplied both a table and a factor sequence, the recorded source can
> disagree with the applied force. [Check affected histories](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.2/docs/whats-new/0.3.1-erratum.md).
> Recheck mass-dependent results for tapered or warped prisms against the
> [WEDGE6 mass analysis](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.2/docs/whats-new/wedge6-032.md).

[0.3.2 changes and examples](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.2/docs/whats-new/0.3.2.md)
· [Single-thread benchmarks across eight element families](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.2/docs/performance/0.3.2.md).
The initial study covered 135 to 1,188 degrees of freedom. A separate static
study reached 23,808 on the same Windows host. Both measured development
builds before the final validation changes. Neither shows a general memory saving.
QF Solver 0.3.2 rejects competing global Newmark histories and corrects the
consistent WEDGE6 mass for non-affine prisms. For earlier static analyses
with multi-point constraints, review the [balance erratum](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.2/docs/whats-new/0.3.2-mpc-erratum.md).

> **Using historical results?** QF Solver 0.3.1 corrects stress recovery, nonlinear
> convergence and dynamic load validation. Review earlier TET10 nodal fields and
> curved meshes, small-load Newton runs, Newmark histories and Rayleigh targets,
> and Python fixed supports. The applicable cases, other corrections and
> historical failures are in the [0.3.1 release notes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/whats-new/0.3.1.md)
> and [0.3.0 erratum](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/whats-new/0.3.0-erratum.md).

![First bending mode of a TET10 cantilever, with the original mesh in black and the mode shape in colour](https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/c245e5022ad009a88021e64caf013c6c847730a9/docs/assets/generated/content_closure/tet10_dynamic_code_aster.png)

*First bending mode of the 8 m × 1 m × 1 m TET10 cantilever. The deformation is
magnified by 88.2 and colour shows normalized mode-shape magnitude.*
[TET10 cantilever study](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/verification/revue_tet10_lineaire.md#masse-modal-et-charges)

## Install and start

With Python 3.10 or later, activate a fresh virtual environment and install the
package. NumPy, SciPy and Matplotlib are installed as dependencies.

```bash
python -m pip install qf-solver
qf-solver --version
qf-solver methods
```

For reproducible work, record the installed version and verify the downloaded
wheel or source distribution against the corresponding release checksums.
Optional extras include `hdf5` for selected storage workflows and `mesh` for
Gmsh tooling. PETSc and SLEPc require a compatible environment and an applicable
analysis route. [Installation notes](https://qfsolver.org/getting-started) ·
[Package metadata](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.3/pyproject.toml)

The wheel installs [`tet4_static.json`](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/examples/tet4_static.json)
under the environment's `examples` directory. This single tetrahedron carries
a 1,000 N force in the positive *x* direction. Inspect the input first, then
solve the linear static model and save the result to a new file.

```python
import sys
from pathlib import Path

from qf_solver import check_mesh, load_model, preflight_model, save_result, solve_model

path = Path(sys.prefix) / "examples" / "tet4_static.json"
model = load_model(path)
mesh = check_mesh(model)
print(mesh.status, preflight_model(model).status)
if mesh.status == "FAIL":
    raise ValueError(mesh.errors)

result = solve_model(model)
print(result.status, result.max_displacement)
save_result(result, "tet4-result.json")
```

In a source checkout, or with the downloaded example saved under `examples/`,
the CLI provides the same workflow. Use a new output filename.

```bash
qf-solver check-mesh --input examples/tet4_static.json
qf-solver solve --input examples/tet4_static.json --output tet4-cli.json
```

For this input, the mesh check gives `PASS`, preflight gives `SUPPORTED_ROUTE`,
and the [scope lookup](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/reference/qf_solver_api.md)
(`qualification_scope(path)` or `qf-solver qualification-scope --input examples/tet4_static.json`)
gives `NOT_QUALIFIED_BY_SCOPE`. The scope command returns a nonzero exit code
for that verdict.
The support reactions should sum to −1,000 N along *x*. A single constant-strain
tetrahedron illustrates equilibrium and cannot resolve a stress gradient.
[Example catalog](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/examples/README.md) ·
[API stability and migration](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/reference/api_stability.md)

## Model the structure

Choose the element, material, analysis, loads and constraints together. The
[cumulative capability matrix](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md)
gives the baseline inventory through 0.3.0. Read it with the
[0.3.1 scope and limitations](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.1.md).

| Family | Formulation and applicability |
| --- | --- |
| [TET4 and TET10](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c001) | Four-node constant-strain and ten-node quadratic tetrahedra. Curved TET10 requires valid geometry and route-specific quadrature. |
| [HEX8 and HEX20](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c003) | Trilinear and quadratic serendipity bricks. Check distortion, locking and through-thickness refinement. The regular HEX20 pure-bending acceptance covers one mesh and load vector. |
| [WEDGE6 and mixed solids](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c005) | Six-node prism with bounded modal evidence and an experimental static route. Selected conforming TET4/WEDGE6/HEX8 meshes have their own records. Check sensitivity to shear locking in bending. |
| [BEAM2](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c018) | Two-node spatial Timoshenko beam with axial strain, bending, transverse shear and torsion for compatible prismatic isotropic sections. Check local section axes. Uniform torsion has no warping degree of freedom. |
| [MITC3 and MITC4](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c020) | Three-node triangular MITC3+ with condensed bubble rotations, and four-node quadrilateral MITC4. Both are Reissner–Mindlin plate and shell formulations. Generic MITC3 routes remain experimental. Review shell normals, drilling constraints and rigid-motion energy on warped MITC4 facets. |

**Materials and kinematics.** Isotropic elasticity is available on compatible
solids, beams and shells. Selected TET4 and TET10 routes expose experimental
orthotropic elasticity with explicit axes. Compatible solid routes implement small-strain cubic isotropic
elasticity and von Mises J2 plasticity with linear isotropic hardening.
Layered MITC shells use defined ply thicknesses, axes and stacking order.
Laminate stiffness includes extension, extension–bending coupling and bending.
Experimental maximum stress, maximum strain, Tsai–Hill and Tsai–Wu indicators
require appropriate allowables. Progressive damage and delamination are outside
scope. Finite-kinematic routes are listed below.
[Materials and laminate scopes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c058)

**Loads and constraints.** Compatible routes support nodal forces and moments,
gravity, body forces, pressure and line, edge or surface traction, including
consistent QUAD8 traction on HEX20 faces. They can enforce fixed or prescribed
degrees of freedom and selected multipoint constraints, including rigid RBE2 and
weighted RBE3 relationships. Linear springs, point masses and rotary inertia
are supported in specific routes. Check the compatibility matrix for
combinations. Follower loads and a general discrete dashpot are outside scope.
TRI3, TRI6, QUAD4 and QUAD8 surface labels do not imply standalone plane-stress
elements. [Load and constraint inventory](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c054)

**Model input.** Use JSON schema v1 or the Python model interface with a
consistent unit system. Gmsh MSH 4.1 import uses physical groups and a
companion setup. The provisional Abaqus/CalculiX INP reader covers a limited
linear-static subset. Review material assignments, node order, loads and
constraints before analysis.
[JSON schema](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/schema_json.md) ·
[Mesh interchange](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c071)

## Choose an analysis

| Analysis | Numerical method and scope |
| --- | --- |
| [Linear statics](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c033) | Constrained stiffness equations with recovery of support reactions. |
| [Normal modes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c036) | Generalized stiffness–mass eigenproblem. Bounded residual and mass-metric checks can be inconclusive. The retained eigenpairs do not establish spectral completeness. |
| [Harmonic response](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c040) | Direct complex frequency response with compatible damping. Experimental modal superposition uses a compatible prepared system and retained basis. |
| [Transient dynamics](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c042) | Linear Newmark time integration in physical coordinates. Experimental modal Newmark advances the reduced system. Check time step, modal cutoff and load histories. Per-load factor sequences override the global fallback for the specified loads. |
| [Linear buckling](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c045) | Linearized eigenvalue stability analysis gives load factors and modes on supported models. Postbuckling requires a separate equilibrium path study. |
| [Nonlinear statics](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c046) | Residual and tangent assembly, full or modified Newton, line search and adaptive increments on supported routes. Trial material states commit on acceptance and roll back on rejection. Selected restart and experimental arc-length workflows have separate contracts. |

**Geometry and contact.** Selected solid Total Lagrangian routes use
Green–Lagrange strain and St Venant–Kirchhoff elasticity. Corotational J2 has
bounded HEX8 evidence for large rotations with small local strains. Selected
coupled static cases combine material and geometric terms. Hencky
material-point research does not establish assembled finite-strain plasticity.
Experimental contact includes frictionless node-to-triangle penalty contact
and restricted regularized Coulomb stick/slip, with separately bounded
opening, reclosure and restart records. The small-rotation B* case remains
`EXPERIMENTAL_BOUNDED` and its parent WP-C01 `CLOSED_NEGATIVE`. Contact is
mesh-sensitive and general finite sliding, self-contact and impact lie
outside the demonstrated domain.
[Geometric and coupled statics](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c047) ·
[Contact scope](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c052)

**Reduced dynamics.** Reuse a prepared dynamic system and modal basis for
compatible serial models. The experimental uniform translational base
acceleration route requires consistent mass and homogeneous co-moving supports.
Optional mode-acceleration recovery addresses residual flexibility in harmonic
response with physical Rayleigh damping. It excludes base excitation and
prescribed modal damping, and native verification remains incomplete.
MITC3, MITC4, WEDGE6 and the listed discrete-only combinations remain outside
the prepared-reduction domain. The full-order and modal restart contracts
are distinct.
[Reduction and exclusions](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c066) ·
[Residual flexibility](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c039)

**Rotordynamics.** Experimental `rotating_modal` solves a dense serial
gyroscopic eigenproblem for an undamped, straight, circular-isotropic BEAM2
shaft with centred axisymmetric disks. Experimental Campbell sweeps track
complex modes across prescribed speeds with modal assurance and assignment.
The high-frequency ambiguity at 100 rad/s remains. GYRO-06 is internal
mesh-convergence evidence, not independent physical validation. This route
excludes distributed shaft gyroscopy, bearing dynamics, centrifugal
stiffening and forced response. A speed-line crossing gives a frequency
coincidence and requires separate evidence for an operational critical speed.
[Rotating modes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/mechanics/rotating-modal.md) ·
[Campbell tracking](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/mechanics/campbell.md)

## Inspect results

QF Solver assembles sparse global operators from element contributions and
applies the supported constraints before solving. SciPy paths include direct
and compatible iterative methods such as CG, GMRES, BiCGSTAB and MINRES.
Inspect the matrix assumptions, convergence criteria and free-degree-of-freedom
residual. Specialized large-model tools support structured TET4 generation,
chunked operations and post-processing. Optional PETSc/MPI evidence covers
specific linear-static workloads and environments. These results support
no general HPC or nonlinear distributed claim. Generic mixed distributed
execution remains `NOT_VALIDATED`.
[Assembly and solvers](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/fondements/assemblage.md) ·
[Backend and large-model scopes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c064)

| Output or tool | What to inspect |
| --- | --- |
| Solid and shell fields | Keep integration-point values, element averages and nodal reconstructions distinct. For shells, check the local axes and normals before comparing membrane, bending and shear resultants or face and ply stresses. Nodal averaging has no general error-estimator interpretation. |
| Dynamic and nonlinear results | Retain mode normalization, complex phase, time or frequency grids, accepted increments and available state histories. Experimental dynamic stress recovery has its own single-family restrictions. |
| Model and result audits | Use `check_mesh`, `preflight_model`, `inspect_model` and `assess_result`. A supported route, numerical convergence and acceptance under a verification profile answer different questions. Review loads, reactions, moments and work or energy where applicable. |
| Export and provenance | Use structured JSON, CSV, VTU or Markdown audits on supported routes. Optional mixed-result HDF5 supports family-aware selective reads on an experimental schema. Preserve units, frames and missing-field masks. Evidence bundles record fingerprints for later integrity checks. |

[Result conventions](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/conventions_resultats.md) ·
[Recovery and export contracts](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#c076)

## Verification and limits

Verification starts with an observable, a reference and an error measure.
QF Solver uses analytical identities and patch tests, manufactured solutions,
equilibrium and energy balances, mesh and time-step studies, regression tests
and selected external solver comparisons. A small algebraic residual measures
agreement with the discrete equations. Discretization error and physical
validation require different evidence. `QUALIFIED_BOUNDED` applies only to
the recorded inputs, settings, observables and tolerances. The
[0.2.8 registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json)
preserves the original 46 combinations. A successful software check cannot
establish physical validation, certification or general equivalence to another
solver.

| Evidence example | What the record supports |
| --- | --- |
| [HEX20 pure bending](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/examples/hex20_regular_l2/README.md) | The exact regular L2 case was qualified. L1 and L3 retain warnings, and the separate R4 single-word moment failure remains. |
| [Shell patch and refinement studies](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/verification/0.3.0.md) | Selected MITC4 plate checks and two signed Scordelis–Lo roof displacements have bounded records. The 40-to-60 roof refinement failed and Raasch errors remain. TET4 L3 also retains its separate energy failure. |
| [Code_Aster TET10 transient](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/examples/j23_tet10_transient/README.md) | The same-mesh pulse comparison covers one displacement history. The terminal residual warning remains and the Abaqus comparison was `NOT_RUN`. |
| [CalculiX conical laminate](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/src/solveur/verification/calculix_composite_conical_cutout.py) | The comparison uses QF-integrated pressure forces in CalculiX. Pressure integration is outside the comparison, and free-edge ply stresses are inspection data. |
| [DOLFINx/Basix TET10 field audit](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/verification/0_3_0/solid3d-audit/README.md) | The revised fixed-state residual and the historical failure are distinct records. Some terminal Cauchy stress components still exceed the comparison limit along the trajectories. |

![Faceted MITC4 laminate and CalculiX S8R deformed grids on a conical shell with an opening](https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/c245e5022ad009a88021e64caf013c6c847730a9/docs/assets/generated/content_closure/mitc4_conical_calculix_deformation.png)

*Clamped conical laminate with a [0/+45/−45/90] layup. Coordinates are in metres
and displacement is magnified by 6,074.2.*
[Comparison method](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/src/solveur/verification/calculix_composite_conical_cutout.py)

**Experimental and research boundaries.** HEX8-SRI is an internal kernel with
retained distorted-mesh failures. Paired HEX8-L1 is limited to the fixed
experimental J7 configuration and retains its separate distorted deflection
failure. HEX8-EAS6 is experimental for homogeneous isotropic direct
small-strain statics. Check single-layer bending and near-incompressibility.
PYRAMID5 is research-only for solution. WEDGE15 is experimental for affine isotropic linear statics only.
QF-HCT3 is experimental for input inspection and separately guarded archive
recovery. Its Q12 threshold is `1e-8` and AC80/DAM80 failures remain.
QF-MITC4D-N/D are research input identities with explicit stabilization.
These three shell identities refuse public solves before assembly, have
qualification `NONE` and have no automatic fallback. Validated recovery and
export remain closed for MITC4D-N/D.
[Experimental formulations and exclusions](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.0.md#controls-and-exclusions) ·
[HCT3 records](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/index.md#hct3-bounded-evidence)

QF Solver 0.3.2 is a bounded release for engineering-method development.
General finite-strain plasticity, nonlinear transient analysis, general
postbuckling, thermal analysis and a general explicit time integrator are
outside the documented scope. QF Solver has no general physical validation
or certification. `WP14=HOLD_NOT_PROMOTED` and historical `G03=FAIL` remain
in force.

Use `list_benchmarks` and `list_demonstrations` to locate maintained cases.
For comparisons, record the version and distribution digest, mesh, units,
material axes, quadrature, loads, constraints, tolerances and recovery
conventions. Some historical readers require authenticated inputs. The
[reproduction guide](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/verification/reproduction-0.3.0.md)
identifies required data and external dependencies. Historical failures,
warnings, skips and unrun cases remain attached to their original evidence.
[Evidence and maturity](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/verification/evidence-and-maturity.md) ·
[Technical limits](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/etat/limites.md) ·
[0.3.1 release checks](https://github.com/emptiesvoid-cloud/QF_solver/releases/tag/v0.3.1) ·
[Archived benchmark details and limitations](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/README.md#numerical-verification)

## Scientific reports and citation

Quentin Farinazzo's two Zenodo technical reports use QF Solver 0.2.12 and
study discrete BEAM2 eigenproblems. Both are published technical reports
without peer review.

- **Scenario A · Weak-bending beam spectral comparison.** Six branches on
  three meshes were compared with an independent reconstruction. The scalar
  frequency and shift bounds met their conditional tolerances. Auxiliary
  vector residuals exceeded their threshold, and the three-mesh conclusion
  remains `THREE_MESH_DISCRETE_ACCURACY_INCONCLUSIVE`.
  [Zenodo report](https://doi.org/10.5281/zenodo.24218291)
- **Scenario B0 · Localized mass perturbation.** A multiprecision solve used
  the same assembled pencil across six mesh and mass cases. Two historical
  mode assignments remain inconclusive and six native residuals exceed
  their separate threshold. [Zenodo report](https://doi.org/10.5281/zenodo.25339195)

For historical reproduction only, the package pin is `qf-solver==0.2.12`
and the source reference is `git+https://github.com/emptiesvoid-cloud/QF_solver.git@v0.2.12`.

Cite Quentin Farinazzo, *QF Solver*, with the
[software concept DOI](https://doi.org/10.5281/zenodo.22697897). Include the
version, source revision and distribution digest you used. Earlier software
versions have separate DOIs for [0.2.12](https://doi.org/10.5281/zenodo.24053923),
[0.2.11](https://doi.org/10.5281/zenodo.23214487) and
[0.2.10](https://doi.org/10.5281/zenodo.23106744).
[Software citation](https://github.com/emptiesvoid-cloud/QF_solver/blob/working_0.3.3/CITATION.cff) ·
[Report bibliography](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/CITATION_REPORTS.bib)

## Project and distribution

The selected distributions are the wheel and source distribution, with
checksums on the [corresponding GitHub release](https://github.com/emptiesvoid-cloud/QF_solver/releases).
The whole-repository archive remains outside the cleared scope, including the
automatically generated GitHub source archives. Some comparison data require
separate permission. [Public release policy](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/PUBLIC_RELEASE_POLICY.md)

Software is licensed under Apache-2.0. Original documentation and examples
are under CC BY 4.0. Figures by Quentin Farinazzo, QF Solver, reproduced
unchanged. [Licences and third-party notices](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/NOTICE)

[Documentation](https://qfsolver.org/docs) ·
[Version archive](https://qfsolver.org/versions) ·
[Contributing](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/CONTRIBUTING.md) ·
[Report an issue](https://github.com/emptiesvoid-cloud/QF_solver/issues)
