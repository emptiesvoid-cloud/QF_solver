# WEDGE15 in the native static solver

**Development branch only.** The input and output interfaces are experimental.
The kernel and research assembly results below have since been supplemented
by native development checks. Official qualification is pending.

## Inspect an input without running a physical analysis

The examples use N, mm and N/mm². Start in the repository root with this
checkout's package on the Python path. This example reads the model and
checks the compatibility route without assembling a stiffness matrix.

```python
from pathlib import Path

from qf_solver import load_model, preflight_model

folder = Path("docs/research/prisms033/examples")
path = folder / "axial-tension.json"
model = load_model(path)
assert len(model.nodes) == 35 and len(model.elements) == 4
assert preflight_model(model).status == "EXPERIMENTAL_ROUTE"
```

The research checks make two additional observations for this input.
The internal import inspector classifies the original JSON bytes as class A
when the decimal literals specify the design coordinates in millimetres.
The internal assembly plan maps the four elements to 105 degrees of freedom.
The public compatibility report alone establishes neither result.

[Axial tension](examples/axial-tension.json) uses transverse contraction and
an axial end traction. [Pure bending](examples/pure-bending.json) uses a linear
end traction. Both have 35 nodes, 27 prescribed translations and 78 unknowns,
including three interior translations. The [negative input](examples/invalid-midpoint.json)
moves a midpoint by 2⁻⁴⁰ mm and must raise WEDGE15_MIDPOINT. Do not invoke
the full mesh validator as a substitute for this example. Its small-system
rank check evaluates a stiffness matrix.

## Connectivity and interpolation

![Reference geometry with 1-based drawing labels](wedge15.svg)

The reference sketch uses labels 1 through 15. Subtract one for all file
indices. The lower vertices 0, 1, 2 have (r,s) equal to (0,0), (1,0), (0,1)
at t = −1. Vertices 3, 4, 5 repeat this order at t = 1. Nodes 6 through 14
bisect 01, 12, 20, 34, 45, 53, 03, 14 and 25. Each node contributes UX, UY,
UZ. In a prism-only model the local-to-global indices of global node n are
3n, 3n+1, 3n+2. There are 45 element degrees of freedom.

Let L = (1−r−s,r,s), e = −1 or +1 for an end, and a = 1+et. The vertex
functions are Lᵢa(2Lᵢ−2+et)/2, the end-edge functions are 2LᵢLⱼa and
the three axial functions are Lᵢ(1−t²). The scalar space is
P₂(T) ⊗ P₁(t) ⊕ t²P₁(T). Terms r²t², rst² and s²t² from the 18-node
space are absent. The [derivatives and unisolvence argument](wedge15.md)
use the same conventions.

A constant Jacobian transforms the natural gradients by J⁻¹ in the
row-natural convention. B uses engineering shears in xy, yz, xz order.
With μ = E/[2(1+ν)] and λ = Eν/[(1+ν)(1−2ν)], the stress is
λ tr(ε) I + 2με. The volume integral of BᵀDB gives the stiffness.
Products of the gradients have degree at most four on the triangle and
four in t. A positive six-point degree-four triangle rule and three
Gauss points in t integrate the affine operator exactly in real arithmetic.
The same 18 points integrate a constant body force. TRI6 and QUAD8 face
loads use respectively that triangle rule and a 3 × 3 Gauss rule on the
face, sufficient for products of trace functions on flat affine faces.

## Faces and loads

![Input order of all five outward loops, zero based](wedge15-faces.svg)

| Face | Corners in outward order | Midpoints in corresponding order |
|---|---|---|
| 0 | 0 2 1 | 8 7 6 |
| 1 | 3 4 5 | 9 10 11 |
| 2 | 0 1 4 3 | 6 13 9 12 |
| 3 | 1 2 5 4 | 7 14 10 13 |
| 4 | 2 0 3 5 | 8 12 11 14 |

Adjacent prisms must share the entire face with reversed corner loops and
identical midpoint IDs. A TRI6 or QUAD8 trace matches the corresponding
interpolation under a complete face permutation. Mixed element meshes,
hanging nodes, partial interfaces, QUAD9 and Gmsh import are outside this
route. The incidence checks do not certify the absence of arbitrary overlaps.
The user must select exterior faces explicitly. No boundary-pressure
inference is performed.

| Input | Meaning in the examples |
|---|---|
| loads | A named translational DOF, global nodal force in N |
| body_force | Constant global vector in N/mm³ on all elements or distinct selected IDs |
| pressure | Scalar in N/mm², positive inward, fixed reference normal |
| surface_traction | Constant global vector in N/mm² |
| surface_traction_nodal | Six or eight global vectors in N/mm², corners first, then midpoints |

Use integer IDs, never booleans, decimal numbers or strings. A Python
object already converted by an external parser cannot reveal its earlier
IDs. Use FiniteElementModel.from_raw or JsonModelReader directly. The
prism-specific typed nodal traction is Wedge15NodalTraction. Edge loads,
gravity shortcuts, follower loads and local components are refused.

## Domain and diagnostics

Use canonical WEDGE15 cells exclusively, engineering profile, linear_static,
direct method, default controls, small strain, constant isotropic_3d per cell,
finite E > 0 and −1 < ν < 1/2. Keep a consistent unit system. Metadata does
not convert units. The optional density carries no mass capability. Use
fixed_dofs for zero translations. A nonzero value is represented by one
multipoint_constraints equation uᵢ − uₐ = c with a zero-fixed anchor a,
dependent term first. Never prescribe the dependent DOF twice. No contact,
RBE, spring, mixed formulation, nonlinear material, finite deformation,
buckling, modal, harmonic or time response is admitted. No accuracy claim
covers near incompressibility or extreme aspect ratios.

The binary64 coordinates must give exact end translations and nine exact
midpoints, a positive signed triple product, a normal finite determinant
and a resolved shape. The ratio of smallest to largest singular value of
the 15 corner differences must exceed √ε for binary64. No absolute length
threshold is used. Converting units or shifting the origin can change
floating-point representability. Keep original input files.

The separate import inspection returns A for strict binary geometry, B for
a refused representation consistent with a supplied exact affine design
and declared export process, or C for a conflict, invalid geometry or
insufficient evidence. B needs a new, explicit export and review. C is
refused. The inspector never moves a node. Without a design, A describes
the received values only. To treat JSON decimals as exact design values,
set literals_are_design=True. Otherwise an exact source table of rational
strings and an optional quantum can be supplied separately. A conflicting
source can invalidate seemingly perfect binary coordinates. Record protected
node IDs for supports and loads. This diagnostic is outside solver admission.

Use full results. JSON retains integration points, volume averages, local
nodal evaluations and the native audit. Distinguish the engineering strain
vector from tensor shear components. Shared-node averages are visualization
values. Use element-side values for jumps. The fixed-only reactions in the
audit omit dependent DOFs. For a prescribed base compare Ku−f on every
prescribed DOF and include constraint work. The native dual uses the opposite
sign. The VTU writer preserves all 15 IDs in
[VTK quadratic wedge order](https://vtk.org/doc/nightly/html/classvtkQuadraticWedge.html),
[cell type 26](https://vtk.org/doc/nightly/html/vtkCellType_8h_source.html).
It emits displacements and six-component cell averages. An input-only
round trip or a successful serialization provides no mechanical verdict.

## Evidence boundary

The five element pilot cases on d8d773a6 passed within their registered
scope. On the oblique free prism, six rigid modes and rank 39 agreed with
2,025 independently integrated coefficients, maximum difference 8.53 × 10⁻¹⁴
N/mm. The research pair had rank 60. M1 comprised nine positive assemblies
and three rejection cases. The first mixed case had boundary nodes only.
The next two solved 3 and 33 geometric interior DOFs. The pure-bending
witness at ν = 0 had energy 0.01 N·mm.

| M2 family | Last-pair L² slope | Last-pair gradient slope | Last-pair energy-norm slope |
|---|---:|---:|---:|
| A, harmonic cubic | 2.981 | 1.972 | 1.971 |
| B, torsion and warping | 3.924 | 2.093 | 1.997 |
| C, variable-moment bending | 2.988 | 1.984 | 1.980 |

Four grids supported orders three in L² and two in the gradient for A and
C. All three energy-norm series were compatible with order two. The B
displacement and gradient sequences remain transient. An independent
lower bound on the L² error excludes asymptotic order above three on
that sequence. Work in C increased between the first two levels. In A1
the native 18-point rule underestimated the **squared** L² error by 12.19%.
Use independently integrated errors on the actual meshes, such as the
Duffy rules with four and five Gauss points per parameter used in M2.

N1 covered six native cases. N2 verified six of eight cases. Its original
P6 and P8 evidence capture failures remain recorded. The separate N2b
checks on 2ca3dbba verified the prescribed interface work and the oblique
face loads and exports. These results apply to the tested affine meshes
and direct linear isotropic statics only. The route remains experimental.
The diagnostic WEDGE15_NATIVE_PENDING refers to the pending admission.
No result here establishes mass, dynamics, nonlinear response or support
for curved elements.

## Coordinates in recovered results

Read global positions from x, y and z on each row of nodal_results.
A WEDGE15 contribution supplies no natural_coordinates to this aggregate,
even at a node with only one incidence. Joining two elements can change
both the local numbering and the reference chart. An arithmetic average
of their local coordinates does not locate the physical node.

For an element-side trace, select the element in element_results and
then its nodal_results entry by node and local_node. The entry retains
natural_coordinates and the associated global coordinates. Keep the
element identity when exporting that trace. Python and JSON consumers
that previously read the optional aggregate key must switch to this
lookup. Integration-point coordinates and stress averaging are unchanged.
No new VTU array is introduced. On a solid-only result, shell scalars
filled with zero are unavailable quantities and must not be interpreted
as measured stresses.
