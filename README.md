# QF Solver

QF Solver 0.3.1 corrects stress recovery, nonlinear convergence and dynamic load validation. [Release notes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/whats-new/0.3.1.md) · [Results to recheck after 0.3.0](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/whats-new/0.3.0-erratum.md) · [Scope and limitations](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.1.md)

**Open-source finite element analysis for computational structural mechanics in Python**

QF Solver computes displacements, stresses, natural modes and time histories from a structural model. You can follow a load from its definition in JSON through numerical integration, sparse assembly and the linear or nonlinear solve to the reactions at the supports. The same Python interface lets you inspect the mesh, check whether a method applies and trace a result back to its inputs.

**QF Solver 0.3.1 is a bounded release for engineering-method development, research and reproducible verification.** The examples below show how to read the evidence for a particular calculation. They also show where a converged solution can give a poor approximation.

[Install](#installation) · [First model](#first-model) · [Elements](#element-library) · [Analyses](#analysis-methods) · [Results](#results-and-diagnostics) · [Verification](#numerical-verification) · [Reports](#scientific-reports) · [Citation](#citation-and-contributions)

[Project site](https://qfsolver.org/) · [Python API](https://qfsolver.org/docs/api) · [Capability matrix](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.1.md) · [Examples](https://github.com/emptiesvoid-cloud/QF_solver/tree/c245e5022ad009a88021e64caf013c6c847730a9/examples) · [Changelog](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/CHANGELOG.md)

![First bending mode of a TET10 cantilever, with the original mesh in black and the mode shape in colour](https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/c245e5022ad009a88021e64caf013c6c847730a9/docs/assets/generated/content_closure/tet10_dynamic_code_aster.png)

*First bending mode of the 8 m × 1 m × 1 m TET10 cantilever used for the Euler–Bernoulli frequency check. The axes are in metres and the plotted deformation is magnified by 88.2. The colour shows mode-shape magnitude in the solver’s normalization.* [TET10 cantilever study](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/verification/revue_tet10_lineaire.md#masse-modal-et-charges)

### Which results should I recheck?

- **TET10** — Recheck nodal stress peaks and contour plots from earlier cubic-elastic calculations. The 64-point rule integrates the force and tangent. Nodal recovery evaluates the memoryless material law at each node using the local displacement gradient. Curved elements must pass a whole-element Jacobian sign check.
- **Newton** — Recheck small loads that appeared to converge without a displacement correction. The relative residual no longer has a one-unit force floor. Total Lagrangian TET4 now evaluates Green strain directly from the displacement gradient. VV-063 checks first-order convergence over three loads and retains the failed historical comparison at 1e-4.
- **Dynamic loads and supports** — Check the fallback excitation for any load without a history and verify both Rayleigh damping targets. Supply each fixed support as an integer node index and a list of restrained degrees of freedom. These supports enforce zero displacement.

<a id="installation"></a>

## Installation

QF Solver is distributed through [PyPI](https://pypi.org/project/qf-solver/). Use a fresh virtual environment with Python 3.10 or later. NumPy, SciPy and Matplotlib are core dependencies.

```bash
pip install qf-solver
qf-solver --version
```

For a downloaded 0.3.1 wheel, verify its SHA-256 against the matching manifest and install it with `pip install ./qf_solver-0.3.1-py3-none-any.whl`. Check that `qf-solver --version` reports 0.3.1 and record the wheel hash. Use `qf-solver --help` for commands and `qf-solver methods` for analysis methods.

<a id="first-model"></a>

## First model

The installed [tetrahedron](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/examples/tet4_static.json) has vertices at the origin and one metre along each coordinate axis. Its isotropic material has Young’s modulus 210 GPa, Poisson’s ratio 0.30 and density 7,800 kg/m³. Nodes 0, 2 and 3 on the plane *x* = 0 are fixed in translation. Node 1 carries 1,000 N in the positive *x* direction. Use a consistent unit system throughout a model.

First inspect the input without assembling the stiffness matrix.

```python
from pathlib import Path
import sys

from qf_solver import check_mesh, load_model, preflight_model, qualification_scope

path = Path(sys.prefix) / "examples" / "tet4_static.json"
model = load_model(path)
mesh = check_mesh(model)
print(mesh.status)
if mesh.status == "FAIL":
    raise ValueError(mesh.errors)
print(preflight_model(model).status)
print(qualification_scope(path)["verdict"])
```

For this model the mesh check reports `PASS` and preflight reports `SUPPORTED_ROUTE`. The scope lookup returns `NOT_QUALIFIED_BY_SCOPE` for this input. That third answer concerns the evidence attached to the model.

After reviewing the checks, run the direct linear static analysis in the same session. Use an unused output filename.

```python
from qf_solver import save_result, solve_model

result = solve_model(model)
print(result.status, result.max_displacement)  # largest absolute component, m
save_result(result, "tet4-result.json")
```

The support forces should sum to −1,000 N along *x*. Check the force and moment balances and the residual on free degrees of freedom before interpreting the displacement. A single constant-strain tetrahedron illustrates equilibrium but cannot resolve a stress gradient.

From a matching source checkout, the equivalent command is `qf-solver solve --input examples/tet4_static.json --output tet4-cli.json`. See the [model schema](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/schema_json.md), [API reference](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/reference/qf_solver_api.md) and [migration guide](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/reference/api_stability.md).

<a id="element-library"></a>

## Element library

The links in the first column give the interface, evidence and restrictions for each family. Availability depends on the combination of element, material, analysis, loads and constraints.

| Element | Nodes | Formulation and use | Evidence boundary |
| --- | ---: | --- | --- |
| [TET4](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c001) | 4 | Linear tetrahedron with constant strain in small-displacement elasticity | Static, modal, harmonic and Newmark cases. The finest VV3D energy check failed. |
| [TET10](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c002) | 10 | Quadratic tetrahedron for solids and bending | Straight-sided verification cases. Check quadrature and geometry before transferring results to curved meshes. |
| [HEX8](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c003) | 8 | Trilinear brick with 2 × 2 × 2 Gauss integration | Linear statics and dynamics, selected nonlinear cases. Sensitive to distortion and locking. |
| [HEX20](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c004) | 20 | Quadratic serendipity brick with 3 × 3 × 3 integration | Linear statics and dynamics. The regular pure-bending qualification covers one mesh and load vector. |
| [WEDGE6](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c005) | 6 | Linear triangular prism with consistent mass | Bounded modal evidence. Treat the current static route as experimental even where a historical case has a narrower acceptance. |
| [BEAM2](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c018) | 2 | Spatial Timoshenko beam with axial strain, bending, transverse shear and torsion | Straight, prismatic isotropic static cases and specific modal, axial transient and frequency-response tests. |
| [MITC3](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c020) | 3 | Triangular MITC3+ shell with condensed bubble rotations | Generic routes are experimental. Separate membrane, plate, curved-shell and vibration records retain their own scope and warnings. |
| [MITC4](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c024) | 4 | Quadrilateral shell with membrane, bending and assumed transverse shear | Isotropic patch tests and specific plate, roof and dynamic cases. Warping and drilling constraints matter. |

### Solid formulations and interfaces

- **[HEX8-SRI](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c007)** integrates the deviatoric part fully and the volumetric part at one point. This internal kernel has no general JSON selector or `HEXR8` alias. Distorted-mesh accuracy failures remain.
- **[HEX8-L1](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c008)** uses disjoint pairs of bricks on a fixed 16 × 2 × 2 mesh. The experimental selector `HEX8_L1_EXPERIMENTAL` checks the loaded model. The bounded J7 observation is the signed mean tip displacement across nine nodes. Separate [regular](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c009) and [distorted](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c010) tools retain two-word results. The distorted mean-arm deflection failed the 2% continuum comparison despite equilibrium checks.
- **[HEX8-EAS6](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c011)** adds six enhanced strain modes and condenses them by QR factorization. `HEX8_EAS_EXPERIMENTAL` requires a homogeneous, isotropic, small-strain direct static problem. Near-incompressible failures remain. Contact, discrete terms, multipoint constraints and dynamics are excluded.
- **[Mixed solids](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c015)** can share conforming interfaces. Selected TET4, WEDGE6 and HEX8 meshes have static and dynamic records. TRI3, TRI6, QUAD4 and QUAD8 describe surface geometry, integration or field traces here. For example, [QUAD8 traction](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c012) produces consistent nodal loads on HEX20 faces. These labels do not imply independent plane-stress elements.
- **[PYRAMID5](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c006)** has a five-node input and an internal feasibility kernel. Public solution is unsupported. WEDGE15, a separate truss element and a general discrete dashpot are outside the documented interface. BEAM2 carries axial load.

### Shells and composites

The MITC3 and MITC4 plate and shell models include transverse shear in the Reissner–Mindlin setting. For [layered shells](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c030), specify ply thicknesses, material axes and stacking order. The laminate matrices **A**, **B** and **D** describe extension, extension–bending coupling and bending. Check the local frame before comparing ply stresses on opposite faces.

![Faceted MITC4 laminate and quadratic CalculiX S8R deformed grids on a conical shell with an opening](https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/c245e5022ad009a88021e64caf013c6c847730a9/docs/assets/generated/content_closure/mitc4_conical_calculix_deformation.png)

*Conical laminate with a clamped outer rim and a [0/+45/−45/90] layup. Coordinates in metres, displacements magnified 6,074.2 times. CalculiX S8R receives the pressure forces integrated by QF Solver. This comparison therefore leaves pressure integration untested. Free-edge ply stresses remain for inspection only.* [Comparison method](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/src/solveur/verification/calculix_composite_conical_cutout.py)

### Inspection only

| Input identity | Status | What the interface allows |
| --- | --- | --- |
| [QF-HCT3](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c031) | `EXPERIMENTAL` | Inspect the triangular shell input. Previously authenticated fixed states have separate recovery guards. AC80 and DAM80 failed numerical checks. The Q12 limit remains `1e-8`. No general safe mesh size is established. |
| [QF-MITC4D-N](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c032) | `RESEARCH` | Inspect a four-node `QF-MITC4D` input with explicit stabilization `N`. |
| [QF-MITC4D-D](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c032) | `RESEARCH` | Inspect the corresponding `D` variant. Validated recovery and export remain closed for both variants. |

All three have qualification `NONE`. Use `load_experimental_model` and `inspect_experimental_model`. Public solves stop before assembly, with no silent fallback to MITC3 or MITC4. The N and D suffixes are resolved identities. There is no default stabilization.

<a id="analysis-methods"></a>

## Analysis methods

### Loads, materials and constraints

Use JSON schema v1 or the Python model interface. [Gmsh MSH 4.1](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c071) imports use a companion mapping for physical groups. The [Abaqus and CalculiX INP reader](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c072) covers a static subset with C3D4, C3D6 and C3D8, elastic sections, sets, boundary conditions and concentrated loads. Inspect the mapping report before solving.

Apply nodal forces and moments, gravity, body forces, pressure and compatible edge, line or surface tractions. Follower loads are refused. Prescribe degrees of freedom or combine linear and affine multipoint constraints (MPCs), rigid RBE2 links and weighted RBE3 relationships. [Discrete contributions](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c055) include linear springs, point masses and rotary inertia. A concentrated mass and a lumped element mass have different meanings.

Isotropic elasticity is available across compatible solids, beams and shells. [Orthotropic solids](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c059) use nine elastic constants and explicit axes on experimental routes. [First-ply indicators](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c060) include maximum stress, maximum strain, Tsai–Hill and Tsai–Wu when the required allowables are supplied. These experimental diagnostics cannot predict progressive damage or delamination. Hencky material-point studies do not establish an assembled finite-strain plasticity model.

### Static equilibrium and stability

| Question | Method | Interpretation |
| --- | --- | --- |
| How does the structure carry load? | [Linear statics](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c033) solves the constrained stiffness equations. | Inspect free residuals and recover reactions on constrained degrees of freedom. |
| At what load does the linearized system lose stability? | [Linear buckling](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c045) returns critical factors and modes on supported models. | The eigenproblem does not trace a postbuckling path. |
| Do rotations or strains change the response? | [Total Lagrangian](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c047) statics uses Green–Lagrange strain and St Venant–Kirchhoff elasticity on selected solids. [Corotational J2](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c049) has a specific HEX8 case with small local strains. | Large rotations alone do not justify general large-strain plasticity. |
| Does the material yield? | Small-strain von Mises J2 with hardening and history variables. Selected [coupled static cases](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c050) assemble geometric and material contributions to the tangent. | Check the material, element, stress measure and load history together. |
| Can the equilibrium path be followed? | [Newton, modified Newton and line search](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c046), incremental loading, adaptive cutbacks and trial-state rollback. Experimental [arc length](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c051) and checkpointed TET10 continuation have separate controls. | Check the final accepted load. A restart or a converged increment cannot establish completion. |

[Contact](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c052) includes restricted frictionless node-to-triangle penalty contact and regularized Coulomb stick/slip. Check gaps, pressures, force transfer and frictional work. Selected [opening and reclosure](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c097) cases retain restart memory and distinguish separation energy from dissipation. The work-conjugate small-rotation B* case remains `EXPERIMENTAL_BOUNDED` with parent WP-C01 `CLOSED_NEGATIVE`. General finite sliding, impact and self-contact are outside the demonstrated domain.

![Tangential displacement in metres for three saturated sliding loads, comparing QF Solver with Code_Aster](https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/c245e5022ad009a88021e64caf013c6c847730a9/docs/assets/generated/content_closure/contact_code_aster_comparison.png)

*Three-node Coulomb sliding test with friction coefficient 0.5, normal load −200 N and tangential loads 200, 250 and 300 N. The bars show UX in metres. The normal constraints and tangential regularizations differ. The comparison excludes the unsuccessful exploratory sticking case and does not establish surface-to-surface accuracy.* [Contact study](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/verification/contact_code_aster_friction_vnv.md) · [Load definitions](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/src/solveur/verification/code_aster_friction_contact.py)

### Dynamics and reduction

- **[Normal modes](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c036)** solve the generalized eigenproblem with stiffness and mass matrices. Check boundary conditions, rigid-body modes, mass normalization and orthogonality before projecting loads onto a retained basis.
- **[Harmonic response](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c040)** uses a direct complex solution over a frequency grid. [Modal superposition](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c041) is experimental and requires a compatible model and modal basis. Rayleigh damping can be specified by coefficients or compatible targets. Modal projection offers `legacy_direct` and opt-in `rayleigh_structured` paths. The optional [mode-acceleration correction](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c039) restores residual flexibility for physical Rayleigh damping. It excludes base excitation and prescribed modal damping. Native verification remains incomplete.
- **[Transient dynamics](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c042)** uses Newmark integration in physical coordinates. [Modal Newmark](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c043) is experimental and requires a compatible reduced system. Review displacement, velocity and acceleration histories against the time step and modal cutoff. Physical and modal checkpoints have distinct restart contracts. Experimental [uniform base acceleration](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c094) assumes compatible consistent mass and homogeneous co-moving supports. Distinguish relative from absolute motion.
- **[Rotating modes](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c056)** use a serial, dense gyroscopic eigenproblem for an undamped, straight, circular-isotropic BEAM2 shaft with centred axisymmetric disks. Experimental Campbell tracking uses complex modal assurance and assignment across signed speeds. Ambiguity at 100 rad/s remains. This model excludes bearing dynamics, distributed shaft gyros, centrifugal stiffening and forced response.

Prepared modal reduction is unavailable for MITC3, MITC4, WEDGE6 and the discrete-only combinations listed in the dynamic inventory. Check the [dynamic exclusions](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c066) before combining methods. A static element option does not imply a corresponding mass matrix, reduced solver or stress history. There is no general explicit time integrator or thermal solver.

<a id="results-and-diagnostics"></a>

## Results and diagnostics

The white-box implementation separates [element operators](https://github.com/emptiesvoid-cloud/QF_solver/tree/c245e5022ad009a88021e64caf013c6c847730a9/src/solveur/elements), [assembly](https://github.com/emptiesvoid-cloud/QF_solver/tree/c245e5022ad009a88021e64caf013c6c847730a9/src/solveur/core/assembly) and [analysis algorithms](https://github.com/emptiesvoid-cloud/QF_solver/tree/c245e5022ad009a88021e64caf013c6c847730a9/src/solveur/core/analyses). For sparse linear systems, choose a direct method or a compatible iterative method such as CG, GMRES, BiCGSTAB or MINRES. Check symmetry, definiteness, stopping criteria and the residual in physical coordinates. Restricted EAS and TET10 Newton paths offer additional residual checks on represented values.

| Inspect | What to keep with a result |
| --- | --- |
| [Solid fields](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c076) | Strain, stress, von Mises stress, quadrature weights and locations. Keep integration-point values separate from element averages and nodal reconstructions. The TET10 location correction concerns the tested reference coordinates. |
| [Dynamic stress](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c078) | Experimental recovery on a single compatible isotropic solid family. Retain the full fields and selected frequencies or times. Preserve phase for complex stresses. Probe values alone are insufficient. |
| [Shell fields](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c080) | Membrane forces, bending moments, transverse shear, face and ply stresses as available. Check compatible normals and local axes before averaging. A reconstructed resultant has its own evidence limits. |
| [Equilibrium](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c082) | Applied loads, support reactions, constraint forces, moment origin and configuration. Compare work and strain energy under the assumptions of the selected loading path. |
| [Export](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c083) | Structured JSON, CSV tables and VTU for ParaView. Preserve missing-value masks. The optional, experimental mixed-result HDF5 schema supports family, field and region selection and a semantic digest. |
| [Provenance](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c085) | Use `inspect_model`, `assess_result` and `save_audit_markdown`. Retain model and result fingerprints with `save_evidence` and check them with `verify_evidence`. |

For [large linear-static TET4 models](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/0.3.0.md#c064), separate tools support profiling, disk-based inspection and chunked post-processing. SciPy and optional PETSc/MPI configurations require different environments. Backend availability and memory limits must be checked on the target machine. There is no general HPC or nonlinear distributed claim.

<a id="numerical-verification"></a>

## Numerical verification

A useful verification question names an observable, a reference and an error measure. For example, a small free residual shows how closely a displacement solves the discrete equations. A mesh study asks how closely those equations approximate the continuum problem. An experiment adds a third question about the physical model.

**Implemented** means that code exists. **Publicly available** requires a documented entry point and admissible inputs. **Verified** describes an actual comparison. **Qualified within a bounded scope** (`QUALIFIED_BOUNDED`) refers only to the recorded inputs, settings, observables and tolerances. Experimental and research records keep their individual restrictions. An unsupported route, a missing comparison and a failed check are different outcomes.

### Four ways to check a result

| Check | Recorded observation | Limit of interpretation |
| --- | --- | --- |
| [Manufactured pure bending](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/examples/hex20_regular_l2/README.md) | For 128 regular HEX20 elements, curvature 10⁻⁴ m⁻¹ and *E* = 70 GPa, the tip centre moved +72 µm in *y*. Strain energy was 0.096768 J and the support moment −1,612.8 N·m. | Only the exact L2 case was qualified. L1 and L3 retain `WARNING`. Reproducing a polynomial field near roundoff gives no convergence order. The separate R4 single-word moment failure remains. |
| [Patch tests and refinement](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/verification/0.3.0.md) | The MITC4 plate studies include 2 mm and 20 mm plates on 40 × 32 meshes. On the curved Scordelis–Lo roof, the 40 × 40 record covers signed vertical displacements at just two nodes. | The 40-to-60 roof refinement failed. Raasch errors remain. On a separate solid study, TET4 L3 relative energy error was 0.061536 against a limit of 0.05. |
| [Time integration](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/examples/j23_tet10_transient/README.md) | An undamped 768-TET10 cantilever received a triangular pulse peaking at 100 N. Across 800 Newmark steps of 0.1 ms, the largest tip UZ difference from Code_Aster 18.1.0 was 7.497 × 10⁻¹³ m. | Descriptive comparison on one mesh. The terminal residual warning remains and the Abaqus comparison was `NOT_RUN`. In a separate TET4 time-step study, observed orders of 1.9672–1.9991 coexisted with residual exceedances. |
| [Independent field recovery](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/verification/0_3_0/solid3d-audit/README.md) | C48 compared imposed TET10 states with an archived DOLFINx/Basix path. At step 12 the revised residual was about 9.975 × 10⁻¹⁰ N against a 10⁻⁹ N limit. | The earlier residual failed. Across trajectories, 768 of 580,608 terminal Cauchy stress components exceeded the limit. A fixed-state check cannot establish agreement along the path. |

For a nonlinear example, the [F36 comparison](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/examples/f36_tet10/README.md) uses 57 common load states. The end displacement differs from Code_Aster by 2.044 µm at load factor 1.5. The QF path combines several captures and replays. A separate experimental segment failed at step 78. Its verified prefix ends at state 62. The offline J10 geometry, F36 prefix and J34C archive readers need their own authenticated inputs.

The L01 comparisons covered Windows and Linux on Python 3.10–3.13. Two revisions each recorded 16 cases in eight environments, including expected refusals. Native warnings and the restart residual limit of `1e-8` remain. In the [historical HCT3 checks](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/capabilities/index.md#hct3-bounded-evidence), the cubic patch had four favourable records. The quadratic patch had three, with a Linux harness failure before the engine. Neither establishes a public solve.

To reproduce a check, record the package hash and revision, mesh, units, material axes, constraints, integration rule, solver tolerances and output conventions. Compare the same components in the same frame and at the same locations. Use `list_benchmarks` or `list_demonstrations` to find cases, then consult the [reproduction guide](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/verification/reproduction-0.3.0.md) for missing data and external dependencies.

The [0.2.8 registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/qualification/0_2_8/consolidated_registry.json) preserves its historical decisions, including `NOT_VALIDATED` boundaries. A successful software check cannot establish physical validation, certification or general equivalence to another solver.

### Software checks

The [quality run](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/51260197682) on [c245e5022a](https://github.com/emptiesvoid-cloud/QF_solver/commit/c245e5022ad009a88021e64caf013c6c847730a9) recorded 5,140 passed, 0 failed, 9 skipped and 0 unrun tests. Coverage was 82.9597% overall, 100% for `errors.py` and 91.5179% for `traceability.py`. The WP13 checks recorded 45 passes. [Documentation and packaging](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/51260197679) recorded 74 passes and 2 skips.

The earlier distributions built from [593e6f339d](https://github.com/emptiesvoid-cloud/QF_solver/commit/593e6f339d1cc9b389c53a0d55e723ba4cd156b7) had 16 installation checks across Windows and Linux, Python 3.10–3.13, direct wheels and wheels rebuilt from source. These results belong to those revisions and files. Engineering evidence is partial. Historical `FAIL`, `ERROR`, `WARNING`, `SKIPPED` and `NOT_RUN` records retain their meanings.

<a id="scientific-reports"></a>

## Scientific reports

Quentin Farinazzo published both technical reports on Zenodo using QF Solver 0.2.12. Neither report has undergone peer review. Both examine discrete beam eigenproblems. Their archives support numerical post-processing without repeating the original assembly and eigensolves.

**Scenario A · 14 November 2026 · [Discrete spectral comparison of a weak-bending beam model](https://doi.org/10.5281/zenodo.24218291)**

An independent reconstruction compared six BEAM2 branches on 115, 230 and 460 elements, with and without added mass. All 36 frequency bounds and 18 shift bounds met their scalar tolerances, conditional on the spectral enclosures. Auxiliary vector residuals exceeded their threshold. The overall three-mesh conclusion remains `THREE_MESH_DISCRETE_ACCURACY_INCONCLUSIVE`.

**Scenario B0 · 18 December 2026 · [Numerical verification of finite-element modal analysis under localized mass perturbation](https://doi.org/10.5281/zenodo.25339195)**

A multiprecision solution used the same assembled weak pencil for six mesh and mass combinations. Adding 10 g reduced all six frequencies, with less sensitivity in mode four. The largest absolute frequency difference was 2.64840 × 10⁻⁸ Hz. Two historical mode assignments remain inconclusive and six native residuals exceed their separate threshold. The comparison establishes neither experimental validation nor formal eigenvalue certification.

For historical reproduction only, the package pin is `qf-solver==0.2.12` and the source reference is `git+https://github.com/emptiesvoid-cloud/QF_solver.git@v0.2.12`. Check each report’s frozen inputs and revision separately.

<a id="citation-and-contributions"></a>

## Citation and contributions

Cite [Quentin Farinazzo](https://orcid.org/0009-0007-1846-040X), *QF Solver*, [software concept DOI](https://doi.org/10.5281/zenodo.22697897). Include the version, source revision and distribution digest used. The version DOIs for [0.2.12](https://doi.org/10.5281/zenodo.24053923), [0.2.11](https://doi.org/10.5281/zenodo.23214487) and [0.2.10](https://doi.org/10.5281/zenodo.23106744) identify earlier releases.

The selected distributions are the wheel and source distribution. The historical repository review remains `G03=FAIL` and `WP14=HOLD_NOT_PROMOTED`. Neither repository history nor automatically generated source archives have distribution clearance. Some comparison data require separate permission.

Software is licensed under Apache-2.0. Original documentation and examples are under CC BY 4.0. Figures by Quentin Farinazzo, QF Solver, reproduced unchanged. See [licences and third-party notices](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/THIRD_PARTY_LICENSES.md).

[Contributing](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/CONTRIBUTING.md) · [Report an issue](https://github.com/emptiesvoid-cloud/QF_solver/issues) · [Version history](https://qfsolver.org/versions) · [Release notes](https://github.com/emptiesvoid-cloud/QF_solver/blob/c245e5022ad009a88021e64caf013c6c847730a9/docs/whats-new/0.3.0.md)

<!-- CI scope validation -->
