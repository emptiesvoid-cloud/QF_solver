# WEDGE15 · Affine prism for linear statics

> This note records the isolated kernel at d8d773a6. For the later
> experimental interface and the evidence boundary, see the
> [native development guide](wedge15-native.md).

Private development candidate. No registry entry, public input, global assembly,
mixed mesh, time integration, modal analysis or nonlinear response is enabled.
The local operators await separate physical verification. No qualification is claimed.

![Reference prism with 15 numbered nodes, 9 edges, 5 outward faces and natural coordinates](wedge15.svg)

## Reference basis

Indices below are one-based. Subtract one in Python. Use the unit triangle
r ≥ 0, s ≥ 0, r+s ≤ 1 and −1 ≤ t ≤ 1. Put L=(1−r−s,r,s),
g=((-1,-1),(1,0),(0,1)), e=±1 and A=1+et. The table gives a shape,
its first two derivatives as a row, and its line derivative.

| Node | N | ∂(r,s) N | ∂t N |
|---|---|---|---|
| corner i on e | Lᵢ A(2Lᵢ−2+et)/2 | A(4Lᵢ−2+et)gᵢ/2 | e Lᵢ(2Lᵢ−1+2et)/2 |
| edge ij on e | 2 LᵢLⱼ A | 2 A(Lᵢgⱼ+Lⱼgᵢ) | 2 e LᵢLⱼ |
| axial edge i | Lᵢ(1−t²) | (1−t²)gᵢ | −2tLᵢ |

Vertices 1–3 are at t=−1 in L order and 4–6 at t=1. Midpoints
7–15 follow 12, 23, 31, 45, 56, 64, 14, 25, 36. Each node has
translations x,y,z in that order. There are 45 local degrees of freedom.

The scalar space S=P₂(triangle)⊗P₁(t) ⊕ t²P₁(triangle) has dimension
12+3. If all nodal data vanish, both end traces vanish by triangle P₂
unisolvence. The remainder is (1−t²) times a triangle linear function,
zero at its three vertices. Hence interpolation is unique. Equivalently,
blend the two TRI6 traces linearly through thickness. Add (1−t²) times
the vertex-linear interpolant of the three middle residuals. This gives
the table. The space reproduces all physical quadratics on an affine map.

WEDGE6 has P₁⊗P₁. WEDGE18 has P₂⊗P₂. WEDGE15 omits three independent
terms r²t², rst² and s²t². For example rs(1−t²) vanishes at all 15
nodes but equals 1/4 at the centre of one lateral face. End traces are
TRI6. A lateral trace spans 1,u,t,u²,ut,t²,u²t,ut² in an affine edge
parameter u, the QUAD8 space. A quadratic edge is determined by its three
samples. Shared face interpolation and tangential derivatives agree under
consistent affine parameter changes and a complete node permutation.
No automatic compatibility follows for QUAD9, hanging nodes or mismatched
linear neighbours. Test outward normals and opposite tractions separately.

## Mapping, admissibility and work

With X the 15×3 coordinate array, x=NᵀX, J=DᵀX (natural rows) and
G=D J⁻ᵀ. The three top vertices must equal the corresponding lower
vertices plus a common c. Every edge node must be its exact midpoint.
Then x=X₁+r(X₂−X₁)+s(X₃−X₁)+(1+t)c/2 by reproduction. The constant
rows of J are X₂−X₁, X₃−X₁, c/2. Positive determinant is necessary
and sufficient for a positive affine embedding. The reference volume is
one, hence the physical volume is det J.

Check the represented binary64 geometry by integer-ratio arithmetic.
There is no silent snapping. A rounded decimal midpoint may be rejected.
Reject a determinant outside the positive normal range. The numerical
guard rejects a ratio of smallest to largest singular value ≤√ε for the
matrix of all 15 pair differences of the six corners. This conservative
development choice is scale and permutation invariant in exact arithmetic.
It is separate from the sign proof and is not a calibrated accuracy limit.

Use consistent units and positive tension. For row Gᵢ=(a,b,c), Bᵢ is

    [ a 0 0 ]   [ xx ]
    [ 0 b 0 ]   [ yy ]
    [ 0 0 c ]   [ zz ]
    [ b a 0 ]   [ xy ]  engineering shear
    [ 0 c b ]   [ yz ]
    [ c 0 a ]   [ xz ]

For a homogeneous linear SolidMaterial with E>0 and −1<ν<1/2, use
μ=E/[2(1+ν)], λ=2μν/(1−2ν). C has the normal block λ11ᵀ+2μI₃ and
shear block μI₃. Then ε=Bu, σ=Cε and K=Σ w det J BᵀCB. For exact
integration and strictly stable material the quadratic form is
nonnegative. Zero strain implies a rigid field by the identity
uᵢ,ⱼₖ=εᵢⱼ,ₖ+εᵢₖ,ⱼ−εⱼₖ,ᵢ for tensor strains. All six rigid fields
are present, so the exact free rank is 39. This is a theorem for the
ideal formulation, not an observed numerical spectrum. The implementation
checks asymmetry before the shared symmetric projection.

Body weights integrate Nᵢb with constant global force density. Face forces
integrate Nᵢ times a global constant or face-interpolated traction. A
positive pressure acts inward, −p(xᵤ×xᵥ), using outward face order and
unit triangle or unit square parameters. No follower loading. Integrals
of virtual work, total force and moment must agree by reproduction.
For constant loading the volume weights divided by volume are −1/9 at
each corner, 1/6 on each end edge and 2/9 on each axial edge. The analogous
TRI6 fractions are 0 and 1/3, QUAD8 fractions −1/12 and 1/3. Negative
corner weights preclude a positive diagonal mass by simple row summation.

## Quadrature and field recovery

Let (d,k) bound total degree on the triangle and degree in t. Triangle
derivatives lie in P₁⊗P₁ + t²P₀. Line derivatives lie in P₂ + tP₁.
Thus products of derivatives require up to (4,4) as a rectangular envelope.
The two extremes occur separately, for instance the square of a line
derivative of rs(1+t) and the square of a triangle derivative of r(1−t²).
A rule limited to degree three in either variable cannot be relied on.

| Quantity | Requirement | Selected rule |
|---|---|---|
| stiffness | (4,4), constant J and C | positive symmetric 6-point degree-4 triangle × Gauss 3 |
| constant body force | (2,2) | same 18 points for simplicity |
| face traction | TRI6 degree 2 constant, 4 nodal. QUAD8 ≤(2,2) constant, ≤(4,4) nodal | 6 on triangle, 3×3 on quadrangle |
| consistent mass, theory only | (4,4) for constant density | no implemented mass |
| linear strain and stress | evaluation uses no integration. Mean ≤(2,2), energy ≤(4,4) | 18 raw locations with physical weights. Centroid methods are point samples |

The triangle weights sum to 1/2 and the line weights sum to 2. Verify
the product against i!j!/(i+j+2)! times [1+(−1)^k]/(k+1).
Three triangle samples times two line samples can give at most 36 independent
strain components, hence at least three extra zero modes. Nine samples may
avoid this dimension obstruction but do not prove degree-four exactness.
A Duffy construction with Gauss 3×3×3 would also suffice on this geometry.
No general polynomial argument applies to a curved Jacobian or varying C.

## Evidence and comparisons

The numerical reference tests build an independent rational monomial
interpolant. They use 2×10⁻¹³ absolute and relative tolerances on regular
dimensionless samples, 3×10⁻¹⁵ absolute on moments, exact nodal identities
and explicit refusals. Each test is a separate software selector in
`tests/unit/test_wedge15_reference.py`. Physical pilot selectors are dormant
in `tests/integration/test_wedge15_pilot.py`. They require a separate
registered launcher, budget, source inventory, independent review and decision.

- D. A. Dunavant, [triangle rules](https://doi.org/10.1002/nme.1620210612),
  1985. Numerical constants are checked against the analytic moment formula.
- [VTK 9.4.2 parametric coordinates](https://github.com/Kitware/VTK/blob/v9.4.2/Common/DataModel/vtkQuadraticWedge.cxx#L677-L693)
  have the same indices after subtracting one and mapping the line to
  ζ=(1+t)/2. A VTK line derivative must be halved for the t derivative.
  No exporter has been added or exercised.
- [CalculiX 2.7 C3D15](https://web.mit.edu/calculix_v2.7/CalculiX/ccx_2.7/doc/ccx/node35.html)
  describes nine points. Verify the actual comparison version and its
  connectivity before using physical fields. Never pair Gauss indices blindly.
- Trinh, Abed-Meraim and Combescure, [SHB6](https://doi.org/10.15625/0866-7136/31/3-4/5654),
  2009, discuss an assumed-strain solid-shell. That different formulation
  supports investigating locking mechanisms, not adopting its results here.
