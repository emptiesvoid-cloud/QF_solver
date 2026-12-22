# QF Solver

QF Solver is an open-source Python finite element solver for structural mechanics
and dynamics. Start with a JSON model, inspect its mesh and analysis settings,
then solve from Python or the command line. The result includes diagnostics
that help you check residuals, reactions and the limits of the selected method.

**QF Solver 0.3.0 is a bounded release for engineering-method development,
research and reproducible verification.** The selected distributions are the
wheel and source distribution. For actual availability, check
[PyPI](https://pypi.org/project/qf-solver/) and
[GitHub Releases](https://github.com/emptiesvoid-cloud/QF_solver/releases)
for published files. The version number alone does not identify a build.

[Getting started](https://qfsolver.org/getting-started) ·
[Capability overview](https://qfsolver.org/capabilities) ·
[API](https://qfsolver.org/docs/api) ·
[Verification](https://qfsolver.org/evidence) ·
[Published versions](https://qfsolver.org/versions)

The matching source revision includes the detailed 0.3.0 guides under
`docs/`. Open `capabilities/0.3.0.md` for the full matrix,
`reference/api_stability.md` for migration, `verification/reproduction-0.3.0.md`
for evidence access and `whats-new/0.3.0.md` for release notes.

## Choose a model

| Task | Available methods | What to check |
| --- | --- | --- |
| Calculate stiffness, displacement and stress | Linear statics with TET4, TET10, HEX8, HEX20 and WEDGE6 solids, BEAM2 beams, MITC3 and MITC4 shells | Material, integration rule, distortion, loads and constraints. Mixed solids require compatible interfaces. |
| Study plates, shells and composites | Membrane and bending response, transverse shear, oriented elasticity, layered shells and first-ply indicators | Local axes, ply order, thickness and recovery location. First-ply indicators are experimental. |
| Investigate vibration | Modal analysis, direct harmonic response, modal superposition, direct and modal Newmark integration | Mass model, basis, damping, time step, restart state and the requested output. |
| Examine instability or nonlinear response | Linear buckling, selected small-strain J2, Total Lagrangian and corotational routes, Newton iterations, line search, cutback and bounded continuation | Admissible element and material combinations. An eigenvalue gives no postbuckling path. |
| Model connections and contact | Springs, masses, rotary inertia, MPCs, RBE2/RBE3 and selected frictionless and frictional contact cases | Constraint compatibility and the contact formulation. General finite sliding and impact are outside scope. |
| Explore shaft modes | Experimental rotating modes and Campbell tracking for straight BEAM2 shafts with centered axisymmetric disks | The serial, undamped model can leave branches ambiguous. It does not predict forced response. |

Use Gmsh meshes or the supported subset of `.inp` where appropriate.
Inspect strains, stresses, shell resultants, reactions and balance checks
for the selected route. JSON, CSV, VTU and optional HDF5 serve different
result types. SciPy handles core numerical work. Selected large linear
problems have separate PETSc/MPI workflows with native dependencies.

## Install and inspect an example

Use Python 3.10 or later in a fresh virtual environment. For a published
version, run `python -m pip install qf-solver`. To reproduce the earlier
release, use `python -m pip install "qf-solver==0.2.12"`. Its Git tag is
[`v0.2.12`](https://github.com/emptiesvoid-cloud/QF_solver/releases/tag/v0.2.12).

To install the previous source by Git tag, use
`python -m pip install "git+https://github.com/emptiesvoid-cloud/QF_solver.git@v0.2.12"`.

For an exact 0.3.0 build, verify the supplied wheel against its matching
SHA-256 manifest. In the directory containing that wheel, run

```bash
python -m pip install ./qf_solver-0.3.0-py3-none-any.whl
qf-solver --version
qf-solver --help
```

A standard virtual-environment installation puts example data under the
environment prefix. This first check reads a small tetrahedral model
without solving it.

```python
from pathlib import Path
import sys
from qf_solver import check_mesh, load_model, preflight_model

path = Path(sys.prefix) / "examples" / "tet4_static.json"
model = load_model(path)
mesh = check_mesh(model)
print(mesh.status)
if mesh.status == "FAIL":
    raise ValueError(mesh.errors)
print(preflight_model(model))
```

After reviewing the checks, continue in the same Python session to run the
static analysis and save a new result file.

```python
from qf_solver import save_result, solve_model

result = solve_model(model)
save_result(result, "tet4-result.json")
```

Alternatively, from a matching source checkout use
`qf-solver solve --input examples/tet4_static.json --output tet4-cli.json`.
Choose an unused output name. Check units, supports, loads, free residuals
and reaction balance before interpreting the displacement.

## What changed in 0.3.0

- **Migration.** Keep using `qf_solver` and `qf-solver`. Migrate old
  top-level `solveur` imports and `solveur-ef` calls. Use `preflight_model`
  for compatibility and `qualification_scope(path)` for registered inputs.
- **Solids.** Experimental paired HEX8-L1 and condensed HEX8-EAS6 have
  separate static contracts. J7 covers one archived signed tip displacement.
  HEX20 adds QUAD8 nodal traction and distinct regular-L2 and two-word R4
  evidence. The internal HEX8-SRI kernel has no general JSON selector.
- **Shells.** The historical MITC3 and MITC4 routes gain specific static
  and dynamic records. The MITC4 Scordelis–Lo record covers two signed
  displacements on one mesh. Its refinement check failed.
- **Dynamics and recovery.** The J23 TET10 Newmark transfer, reduced
  harmonic correction and TET10 Gauss-point location fix have separate
  checks. The C24 and F36 continuation work retains its original limits.
  Offline J10, F36 and J34C readers require separate authenticated inputs.

**Inspection only.** QF-HCT3 is `EXPERIMENTAL`. QF-MITC4D-N and
QF-MITC4D-D are `RESEARCH`. All three refuse public solves before assembly,
with no fallback to MITC3 or MITC4. The AC80 and DAM80 HCT3 states failed
numerical checks. The `1e-8` limit remains in force. Recovery from authenticated HCT3 archives has separate
guards. Validated MITC4D recovery and export remain closed.

## Judge the evidence

A working interface tells you how to request a calculation. Verification
compares specified quantities with a reference. A bounded qualification
applies only to its recorded inputs, settings, observables and tolerances.
Changing a mesh, load, solver or even the bytes of a frozen input can change
the applicable scope. A successful software check cannot establish physical
validation, certification or general equivalence to another solver.
The historical 0.2.8 decisions remain in
`qualification/0_2_8/consolidated_registry.json`; `NOT_VALIDATED` boundaries
remain in effect. There is no general HPC or nonlinear distributed claim.

The installed TET4 mesh check and J7 scope lookup use the supplied
inputs. Historical solver output, third-party figures, checkpoint
archives and execution records are not all redistributable. Where
these are unavailable, the documentation identifies what can still be
checked. An independent example cannot reproduce a missing archive. The wheel includes `qf_solver/docs/candidate_examples.md`
and `qf_solver/docs/experimental_shells.md`. Use the specified wheel or
sdist for package reproducibility. The historical repository review remains `G03=FAIL`,
with `WP14=HOLD_NOT_PROMOTED`. Neither the entire Git history nor an
automatically generated source archive has distribution clearance.

## Cite and contribute

Use the [project DOI](https://doi.org/10.5281/zenodo.22697897) across
versions and record the precise revision and package hash used. The
[0.2.12](https://doi.org/10.5281/zenodo.24053923) and
[0.2.11](https://doi.org/10.5281/zenodo.23214487) and
[0.2.10](https://doi.org/10.5281/zenodo.23106744) DOIs identify earlier
versions. The separate, non-peer-reviewed [beam verification report](https://doi.org/10.5281/zenodo.24218291)
retains an inconclusive overall result despite favorable frequency comparisons.

[Project site](https://qfsolver.org/) ·
[Issue tracker](https://github.com/emptiesvoid-cloud/QF_solver/issues) ·
[Contributing](https://github.com/emptiesvoid-cloud/QF_solver/blob/main/CONTRIBUTING.md)

Software is licensed under Apache-2.0. Original documentation and examples
are under CC BY 4.0. See `LICENSE`, `LICENSE-DOCS`, `NOTICE` and
`THIRD_PARTY_LICENSES.md` for the applicable terms.
