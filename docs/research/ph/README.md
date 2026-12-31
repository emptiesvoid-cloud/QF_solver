# Experimental compressible neo-Hookean solids

Six exploratory native checks on development revision 30cae1c3 covered selected TET4 and HEX8 responses and expected refusals. They do not qualify this release or establish general convergence. The two examples are proposed inputs. Numerical convergence is distinct from qualification. A successful numerical status carries a warning, and the qualification profile is unavailable.

## Input and scope

Use schema 1 and the engineering profile. Omitted units default to SI. If supplied, use exactly `{"system":"SI"}`. Use metres, newtons and pascals. The single homogeneous material has exactly three fields, `type="compressible_neo_hookean"`, `mu` (shear modulus) and `bulk_modulus` (K). Both moduli must be finite and positive, with K/μ between 0.5 and 5 inclusive. Only one family per mesh is supported. Supply positively oriented TET4 or affine HEX8 cells, up to 64 connected-to-element nodes in total. HEX8 parallelepiped relations are checked exactly in the received coordinates. Decimal rounding can turn a nominally affine cell into an unsupported input. The reference basis must be resolved (condition number at most 10⁵), and existing mesh-quality checks still apply.

Use `nonlinear_static`, `newton_raphson`, zero fixed translations and nodal dead forces. The only options are `load_increments` (1–100, default 10) and `max_iterations` (1–32, default 12). No follower or distributed loads, prescribed motion, springs, concentrated masses, contact, RBE, MPC, mixed meshes, restart, plasticity or dynamics. Operator inspection is explicitly unavailable. Mesh checks defer the free-tangent test to Newton.

* [TET4 input](TET4.json) loads the only vertex off the fixed face.
* [HEX8 input](HEX8.json) applies a point force on the opposite face. It is a routing example and has no uniform-stress interpretation.

```python
from solveur.api.public import load_model, solve_model, save_result
model = load_model("TET4.json")
result = solve_model(model)
save_result(result, "response.json")
```

The proposed CLI equivalent is `qf-solver solve --input HEX8.json --output response.json --vtu response.vtu --csv-dir tables`. Use a fresh output directory. Neither example has been physically validated through this facade.

## Mechanics and output

For F = I + grad_X u, J = det F and C = FᵀF, the reference energy density is μ (J^(−2/3) tr C − 3)/2 + K (ln J)²/2. Internal forces use P = ∂W/∂F. The derivative dP/dF already accounts for the complete linearization. TET4 uses a constant gradient and HEX8 uses eight integration points. Each trial requires positive J and principal stretches in [0.8, 1.2] at those points. This check gives no continuum bound between Gauss points. The dense free tangent must pass the kernel conditioning and Cholesky checks. This provides no guarantee of stability on arbitrary paths, freedom from volumetric locking, near-incompressibility, or universal Newton convergence.

The driver sums repeated nodal actions with compensated precision, keeps support loads in reactions, and checks equilibrium against the free force scale at relative tolerance 10⁻¹¹ without an absolute floor. A failed trial ends the ramp. The exception records the last accepted displacement, factor and available traces. No failed trial becomes a result. The work integral uses trapezoids over the accepted increments. Its difference from stored energy includes quadrature error and must be studied by refinement.

JSON preserves pointwise F, P and second Piola stress S, Green–Lagrange strain E and Cauchy stress PFᵀ/J, with reference weights in m³. Stress is in Pa, energy in J and strain is dimensionless. Tensors use global Cartesian axes on their respective configurations. Element vectors are reference-volume means in xx, yy, zz, xy, yz, zx order with doubled engineering shear strain. Node values are unweighted averages of cell tensors for display. Invariants are computed after averaging. Use pointwise tensors for comparisons. VTU cell vectors are named CauchyStressPa and GreenLagrangeEngineering. CSV results are flattened tables. Solver diagnostics retain reactions, the final free residual and the increment history.
